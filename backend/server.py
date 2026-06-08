"""
Redvis backend server - HTTP + task poller
"""
import asyncio
import json
import sys
import os
import signal
import threading
import time
from http.server import HTTPServer, BaseHTTPRequestHandler

sys.path.append(os.path.dirname(__file__))
from dotenv import load_dotenv
load_dotenv(os.path.join(os.path.dirname(__file__), "../.env"))

from task_runner import run_task
from db import supabase, log_event
try:
    from public_api.routes import handle_public_request, PUBLIC_ROUTES
except Exception:
    def handle_public_request(*args, **kwargs):
        return False
    PUBLIC_ROUTES = set()
from collect import discover_official_accounts

# ── 优雅退出 ──────────────────────────────────────────────────────────────────
shutdown_event = threading.Event()
active_tasks = set()


def handle_signal(signum, frame):
    print("\n[server] 收到停止信号，等待当前任务完成...")
    shutdown_event.set()


signal.signal(signal.SIGTERM, handle_signal)
signal.signal(signal.SIGINT, handle_signal)


# ── 任务执行 ──────────────────────────────────────────────────────────────────
def run_task_in_thread(task_id: str):
    active_tasks.add(task_id)
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    try:
        loop.run_until_complete(run_task(task_id))
    except Exception as e:
        print(f"[server] Task {task_id} failed: {e}")
    finally:
        loop.close()
        active_tasks.discard(task_id)


# ── 启动时恢复卡死任务 ────────────────────────────────────────────────────────
def recover_stuck_tasks():
    """启动时把卡在 running 超过2小时的任务标记为 failed"""
    from datetime import datetime, timezone, timedelta
    cutoff = (datetime.now(timezone.utc) - timedelta(hours=2)).isoformat()
    stuck = supabase.table("analysis_tasks") \
        .select("id") \
        .eq("status", "running") \
        .lt("created_at", cutoff) \
        .execute()
    for t in stuck.data:
        supabase.table("analysis_tasks") \
            .update({"status": "failed"}) \
            .eq("id", t["id"]).execute()
        print(f"[server] 恢复卡死任务: {t['id']}")


# ── 主动轮询 pending 任务 ─────────────────────────────────────────────────────
def poll_pending_tasks():
    """每5秒扫描一次 pending 任务并执行"""
    while not shutdown_event.is_set():
        try:
            pending = supabase.table("analysis_tasks") \
                .select("id") \
                .eq("status", "pending") \
                .execute()
            for t in pending.data:
                tid = t["id"]
                if tid not in active_tasks:
                    print(f"[poller] 捡起任务: {tid}")
                    thread = threading.Thread(target=run_task_in_thread, args=(tid,), daemon=True)
                    thread.start()
        except Exception as e:
            print(f"[poller] 轮询出错: {e}")
        shutdown_event.wait(5)


# ── HTTP Handler ──────────────────────────────────────────────────────────────
class TaskHandler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        if not shutdown_event.is_set():
            print(f"[http] {format % args}")

    def do_OPTIONS(self):
        from public_api.routes import send_options, PUBLIC_ROUTES
        if self.path in PUBLIC_ROUTES:
            send_options(self)
        else:
            self.send_response(204)
            self.end_headers()

    def do_POST(self):
        length = int(self.headers.get("Content-Length", 0))
        body = json.loads(self.rfile.read(length)) if length else {}

        if handle_public_request(self, "POST", self.path, body):
            return

        if self.path == "/suggest":
            self._handle_suggest(body)
        elif self.path == "/official-accounts":
            self._handle_official_accounts(body)
        elif self.path == "/run":
            log_event("task_trigger", email=body.get("email"), task_id=body.get("task_id"),
                      message="backend received /run", meta={"task_id": body.get("task_id")})
            self._handle_run(body)
        elif self.path == "/send-email":
            self._handle_send_email(body)
        else:
            self.send_response(404)
            self.end_headers()

    def _handle_suggest(self, body):
        brand = body.get("brand", "")
        suggest_type = body.get("type", "competitors")
        competitors = body.get("competitors", [])
        depth = body.get("depth", "standard")

        try:
            import urllib.request as urlreq
            import re
            gemini_proxy = os.getenv("GEMINI_PROXY_URL", "")

            if suggest_type == "competitors":
                prompt = f'你是小红书营销专家。用户品牌是「{brand}」，请推测5个最相关的竞品品牌名。只返回JSON数组，格式：["品牌A","品牌B","品牌C","品牌D","品牌E"]，不要任何解释。'
            else:
                comp_str = "、".join(competitors) if competitors else "未指定"
                depth_label = {"quick": "快速", "standard": "标准", "deep": "深度", "test": "测试"}.get(depth, "标准")
                prompt = f'你是小红书竞品分析专家。品牌「{brand}」，竞品：{comp_str}，分析深度：{depth_label}。请生成6个有针对性的分析关注点，帮助用户聚焦最有价值的洞察。只返回JSON数组，格式：["关注点1","关注点2","关注点3","关注点4","关注点5","关注点6"]，每条不超过20字，不要任何解释。'

            payload = json.dumps({"model": "gemini-3.1-flash-lite-preview", "prompt": prompt}).encode()
            req = urlreq.Request(gemini_proxy, data=payload, headers={"Content-Type": "application/json"}, method="POST")
            with urlreq.urlopen(req, timeout=30) as resp:
                data = json.loads(resp.read())
            text = data.get("text", "").strip()
            match = re.search(r'\[[\s\S]*?\]', text)
            result = json.loads(match.group()) if match else []
        except Exception as e:
            print(f"[suggest] 生成失败: {e}")
            result = []

        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        self.wfile.write(json.dumps({"result": result}).encode())

    def _handle_official_accounts(self, body):
        brands = body.get("brands", [])
        brand_keywords_map = body.get("brand_keywords_map", {})
        result = {}
        loop = None
        try:
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            for brand_name in brands:
                kws = brand_keywords_map.get(brand_name) or [brand_name]
                result[brand_name] = loop.run_until_complete(discover_official_accounts(brand_name, kws))
        except Exception as e:
            print(f"[official-accounts] 生成失败: {e}")
        finally:
            try:
                loop.close()
            except Exception:
                pass

        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        self.wfile.write(json.dumps({"result": result}).encode())

    def _handle_run(self, body):
        task_id = body.get("task_id")

        if not task_id:
            self.send_response(400)
            self.end_headers()
            self.wfile.write(b'{"error":"task_id required"}')
            return

        self.send_response(202)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(json.dumps({"status": "accepted", "task_id": task_id}).encode())

        if task_id not in active_tasks:
            thread = threading.Thread(target=run_task_in_thread, args=(task_id,), daemon=True)
            thread.start()

    def _handle_send_email(self, body):
        import smtplib
        from email.mime.text import MIMEText
        from email.mime.multipart import MIMEMultipart
        to_email = body.get("to")
        subject = body.get("subject", "")
        html = body.get("html", "")
        mail_user = os.getenv("MAIL_USER", "")
        mail_pass = os.getenv("MAIL_PASS", "")
        try:
            msg = MIMEMultipart("alternative")
            msg["Subject"] = subject
            msg["From"] = f"Redvis <{mail_user}>"
            msg["To"] = to_email
            msg.attach(MIMEText(html, "html", "utf-8"))
            with smtplib.SMTP_SSL("smtp.163.com", 465) as server:
                server.login(mail_user, mail_pass)
                server.sendmail(mail_user, to_email, msg.as_string())
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Access-Control-Allow-Origin", "*")
            self.end_headers()
            self.wfile.write(b'{"ok":true}')
        except Exception as e:
            self.send_response(500)
            self.send_header("Content-Type", "application/json")
            self.send_header("Access-Control-Allow-Origin", "*")
            self.end_headers()
            self.wfile.write(json.dumps({"error": str(e)}).encode())

    def do_GET(self):
        if self.path in PUBLIC_ROUTES:
            handle_public_request(self, "GET", self.path, {})
            return
        if self.path == "/health":
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({
                "status": "ok",
                "active_tasks": list(active_tasks),
            }).encode())
        else:
            self.send_response(404)
            self.end_headers()


# ── Main ──────────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    port = int(os.getenv("PORT", 8787))

    recover_stuck_tasks()

    # 启动轮询线程
    poller = threading.Thread(target=poll_pending_tasks, daemon=True)
    poller.start()
    print(f"[server] 任务轮询已启动（每5秒）")

    server = HTTPServer(("0.0.0.0", port), TaskHandler)
    server.timeout = 1
    print(f"[server] Redvis backend 运行在端口 {port}")

    while not shutdown_event.is_set():
        server.handle_request()

    print(f"[server] 等待 {len(active_tasks)} 个任务完成...")
    while active_tasks:
        time.sleep(1)
    print("[server] 已安全退出")
