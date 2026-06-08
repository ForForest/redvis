import os, time, functools
from supabase import create_client
from dotenv import load_dotenv
from datetime import datetime
import httpx

load_dotenv(dotenv_path=os.path.join(os.path.dirname(__file__), "../.env"))

SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_SERVICE_KEY = os.getenv("SUPABASE_SERVICE_KEY")

supabase = create_client(SUPABASE_URL, SUPABASE_SERVICE_KEY)


# Patch postgrest httpx session to retry on RemoteProtocolError / disconnect
_TRANSIENT = (httpx.RemoteProtocolError, httpx.ReadTimeout, httpx.ConnectError,
              httpx.WriteError, httpx.PoolTimeout)

def _wrap_retry(bound_send):
    @functools.wraps(bound_send)
    def wrapper(*args, **kwargs):
        last = None
        for attempt in range(4):
            try:
                return bound_send(*args, **kwargs)
            except _TRANSIENT as e:
                last = e
                time.sleep(0.5 * (attempt + 1))
        raise last
    return wrapper

try:
    sess = supabase.postgrest.session
    sess.send = _wrap_retry(sess.send)
    print("[db] supabase session patched with retry")
except Exception as e:
    print(f"[db] patch failed: {e}")


def create_task(email: str, brand_keywords: list, competitor_keywords: list,
                exclude_keywords: list = None, date_range_days: int = 60,
                sample_size: int = 5) -> dict:
    """创建分析任务"""
    result = supabase.table("analysis_tasks").insert({
        "email": email,
        "brand_keywords": brand_keywords,
        "competitor_keywords": competitor_keywords,
        "exclude_keywords": exclude_keywords or [],
        "date_range_days": date_range_days,
        "sample_size": sample_size,
        "status": "pending",
    }).execute()
    return result.data[0]


def update_task_status(task_id: str, status: str, progress: dict = None):
    """更新任务状态"""
    update = {"status": status}
    if progress:
        update["progress"] = progress
    if status == "completed":
        update["completed_at"] = datetime.utcnow().isoformat()
    supabase.table("analysis_tasks").update(update).eq("id", task_id).execute()


def append_task_step(task_id: str, message: str, step_type: str = "info", pct: int = None):
    """追加进度日志，可选更新进度百分比"""
    try:
        task = supabase.table("analysis_tasks").select("progress").eq("id", task_id).execute()
        progress = (task.data[0].get("progress") if task.data else None) or {}
        if not isinstance(progress, dict):
            progress = {}
        progress.setdefault("steps", [])
        progress.setdefault("counts", {})
        progress.setdefault("pct", 0)
        progress.setdefault("current_step", "")
        progress["steps"].append({
            "time": datetime.utcnow().strftime("%H:%M"),
            "message": message,
            "type": step_type
        })
        if pct is not None:
            progress["pct"] = pct
            progress["current_step"] = message
        supabase.table("analysis_tasks").update({"progress": progress}).eq("id", task_id).execute()
    except Exception as e:
        print(f"[progress] append_task_step failed: {e}")


def update_task_counts(task_id: str, **counts):
    """更新采集计数"""
    try:
        task = supabase.table("analysis_tasks").select("progress").eq("id", task_id).execute()
        progress = (task.data[0].get("progress") if task.data else None) or {}
        if not isinstance(progress, dict):
            progress = {}
        progress.setdefault("steps", [])
        progress.setdefault("counts", {})
        progress["counts"].update(counts)
        supabase.table("analysis_tasks").update({"progress": progress}).eq("id", task_id).execute()
    except Exception as e:
        print(f"[progress] update_task_counts failed: {e}")


def upsert_note(note_data: dict) -> str:
    """存储笔记，返回note_id"""
    supabase.table("notes").upsert(note_data).execute()
    return note_data["id"]


def upsert_comments(comments: list):
    """批量存储评论"""
    if comments:
        supabase.table("comments").upsert(comments).execute()


def link_note_to_task(task_id: str, note_id: str, keyword: str,
                      keyword_type: str, author_type: str):
    """关联笔记到任务"""
    supabase.table("task_notes").upsert({
        "task_id": task_id,
        "note_id": note_id,
        "keyword": keyword,
        "keyword_type": keyword_type,
        "author_type": author_type,
    }).execute()


def save_report(task_id: str, content: dict) -> str:
    """保存报告，生成分享 token"""
    import uuid
    share_token = uuid.uuid4().hex
    result = supabase.table("reports").insert({
        "task_id": task_id,
        "content": content,
        "share_token": share_token,
    }).execute()
    return result.data[0]["id"]


def get_report_by_token(token: str) -> dict:
    result = supabase.table("reports").select("*").eq("share_token", token).execute()
    return result.data[0] if result.data else None


def get_task(task_id: str) -> dict:
    result = supabase.table("analysis_tasks").select("*").eq("id", task_id).execute()
    return result.data[0] if result.data else None


def get_report(task_id: str) -> dict:
    result = supabase.table("reports").select("*").eq("task_id", task_id).execute()
    return result.data[0] if result.data else None


def ensure_api_key(key_id: str, user_id: str, plan: str = "free", label: str = ""):
    """确保 public API 的 key 元数据存在"""
    supabase.table("api_keys").upsert({
        "key_id": key_id,
        "user_id": user_id,
        "plan": plan,
        "label": label,
    }, on_conflict="key_id").execute()


def ensure_api_balance(key_id: str, credits_remaining: int = 0, free_remaining: int = 0):
    """确保 public API 的余额行存在"""
    supabase.table("api_key_balances").upsert({
        "key_id": key_id,
        "credits_remaining": credits_remaining,
        "free_remaining": free_remaining,
    }, on_conflict="key_id").execute()


def log_event(event: str, level: str = "info", email: str = None,
              task_id: str = None, message: str = None, meta: dict = None,
              source: str = "backend"):
    """写一条日志到 logs 表，失败静默处理不影响主流程"""
    try:
        supabase.table("logs").insert({
            "source": source,
            "event": event,
            "level": level,
            "email": email,
            "task_id": task_id,
            "message": message,
            "meta": meta or {},
        }).execute()
    except Exception as e:
        print(f"[log] 写日志失败: {e}")
