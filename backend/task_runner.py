import asyncio
import sys, os
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
sys.path.append(os.path.dirname(__file__))

from db import (get_task, update_task_status, append_task_step,
                save_report, supabase, log_event)
from collect import collect_for_task, collect_official_for_task, discover_official_accounts, DEFAULT_NEGATIVE_SIGNALS, NEGATIVE_NOTE_SIGNALS
from gemini_analyzer import (
    compute_comment_stats, compute_note_stats,
    ai_matrix_keywords, ai_comment_insights, ai_note_insights, ai_executive_summary, ai_surprise_findings,
    ai_topic_stats, ai_industry_insights, ai_growth_recommendations,
    ai_industry_deep_insights, ai_brand_overview_summary, ai_insight_recommendations,
    ai_opportunity_mining, ai_insight_hook,
)
from dotenv import load_dotenv

load_dotenv(dotenv_path=os.path.join(os.path.dirname(__file__), "../.env"))

MAIL_USER = os.getenv("MAIL_USER", "")
MAIL_PASS = os.getenv("MAIL_PASS", "")
APP_URL   = os.getenv("NEXT_PUBLIC_APP_URL", "http://localhost:3000")


def segmented_sample_notes(notes_all: list, time_range_days_list: list, sample_size: int) -> list:
    """
    分段采样：按 time_range_days_list 切分时间桶，在每个桶内分配采样配额。
    - selected_ranges 已排序（升序），如 [30, 90, 180]
    - 每个桶对应前一截止到当前截止，如 0-30d / 31-90d / 91-180d
    - 额度分配：最近桶 60%，其余均分剩余 40%（若只有一个桶则直接按时间 + 互动排序）
    - 某个桶笔记不足时，额度回流给更近的桶
    """
    from datetime import datetime, timezone, timedelta

    if not time_range_days_list:
        time_range_days_list = [30]
    sorted_ranges = sorted(set(time_range_days_list))
    max_days = sorted_ranges[-1]

    now = datetime.now(tz=timezone.utc)

    # 过滤：只保留最长范围内的笔记
    def parse_dt(n):
        pa = n.get("published_at")
        if not pa:
            return None
        try:
            return datetime.fromisoformat(pa)
        except Exception:
            return None

    cutoff_max = now - timedelta(days=max_days)
    in_range = [n for n in notes_all if (lambda dt: dt is not None and dt >= cutoff_max)(parse_dt(n))]

    if len(sorted_ranges) == 1:
        # 单选：最近优先 + 按互动排序
        in_range.sort(key=lambda n: (
            -(int((parse_dt(n) or now).timestamp())),
            -(int(n.get("liked_count") or 0))
        ))
        return in_range[:sample_size]

    # 构建时间桶 bucket_ends: [(lower_cutoff, upper_cutoff), ...]，lower 最旧，upper 最新
    bucket_defs = []
    prev_days = 0
    for d in sorted_ranges:
        lower = now - timedelta(days=d)
        upper = now - timedelta(days=prev_days)
        bucket_defs.append((lower, upper))
        prev_days = d

    # 按桶分组
    buckets: list[list] = [[] for _ in bucket_defs]
    for n in in_range:
        dt = parse_dt(n)
        if dt is None:
            continue
        for i, (lower, upper) in enumerate(bucket_defs):
            if lower <= dt <= upper:
                buckets[i].append(n)
                break

    # 在每个桶内按互动 + 时间倒序排
    for b in buckets:
        b.sort(key=lambda n: (-(int(n.get("liked_count") or 0)), -(int((parse_dt(n) or now).timestamp()))))

    # 额度分配：最近桶（index 0）60%，其余均分剩余 40%
    n_buckets = len(bucket_defs)
    allocs = [0] * n_buckets
    base_recent = max(1, int(sample_size * 0.6))
    allocs[0] = base_recent
    remaining_quota = sample_size - base_recent
    if n_buckets > 1:
        per_bucket = max(1, remaining_quota // (n_buckets - 1))
        for i in range(1, n_buckets):
            allocs[i] = per_bucket
        # 最后一个桶用掉剩余
        allocs[-1] += remaining_quota - per_bucket * (n_buckets - 1)

    # 取样（不足则回流给 index 0）
    result = []
    leftover = 0
    for i, (bucket, alloc) in enumerate(zip(buckets, allocs)):
        take = min(alloc + leftover if i == 0 else alloc, len(bucket))
        result.extend(bucket[:take])
        if len(bucket) < alloc:
            leftover += alloc - len(bucket)
        else:
            leftover = 0
    # 还有额度且还有剩余，再从 index 0 补
    if leftover > 0 and len(result) < sample_size:
        already_ids = {n["id"] for n in result}
        for n in buckets[0]:
            if n["id"] not in already_ids:
                result.append(n)
                if len(result) >= sample_size:
                    break

    return result[:sample_size]


def segment_comments(comments: list, comment_limit: int) -> list:
    """对评论按时间倒序截取，保证最终不超过 comment_limit 条"""
    if not comment_limit or len(comments) <= comment_limit:
        return comments
    comments_sorted = sorted(
        comments,
        key=lambda c: c.get("published_at") or "",
        reverse=True,
    )
    return comments_sorted[:comment_limit]


def send_report_email(to_email: str, task_id: str, brand: str, task_type: str = "benchmark"):
    if not MAIL_USER or not MAIL_PASS:
        print("[email] 未配置 MAIL_USER/MAIL_PASS，跳过发信")
        return
    if task_type == "monitor":
        report_url = f"{APP_URL}/reports/{task_id}/monitor"
        subject = f"【Redvis】「{brand}」口碑监控报告已生成"
        desc = f"「{brand}」小红书口碑监控报告已准备好，点击下方按钮查看："
    elif task_type == "growth":
        report_url = f"{APP_URL}/reports/{task_id}/growth"
        subject = f"【Redvis】「{brand}」增长建议报告已生成"
        desc = f"「{brand}」小红书增长建议报告已准备好，点击下方按钮查看："
    elif task_type == "insight":
        report_url = f"{APP_URL}/reports/{task_id}/insight"
        subject = f"【Redvis】「{brand}」品牌洞察报告已生成"
        desc = f"「{brand}」小红书品牌洞察报告已准备好，点击下方按钮查看："
    else:
        report_url = f"{APP_URL}/reports/{task_id}"
        subject = f"【Redvis】「{brand}」竞品分析报告已生成"
        desc = f"「{brand}」小红书竞品分析报告已准备好，点击下方按钮查看："
    msg = MIMEMultipart("alternative")
    msg["Subject"] = subject
    msg["From"]    = f"Redvis <{MAIL_USER}>"
    msg["To"]      = to_email
    html = f"""
<div style="font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif;max-width:560px;margin:0 auto;padding:40px 24px;color:#111;">
  <div style="margin-bottom:24px;">
    <span style="font-weight:800;font-size:18px;">Redvis</span>
    <span style="color:#999;font-size:12px;margin-left:8px;">小红书竞品洞察</span>
  </div>
  <h1 style="font-size:20px;font-weight:700;margin-bottom:8px;">报告已生成</h1>
  <p style="color:#555;margin-bottom:28px;">{desc}</p>
  <a href="{report_url}" style="display:inline-block;background:#111;color:#fff;text-decoration:none;padding:13px 28px;border-radius:8px;font-weight:600;font-size:15px;">查看报告 →</a>
  <p style="margin-top:28px;font-size:12px;color:#bbb;">链接：{report_url}</p>
  <hr style="border:none;border-top:1px solid #eee;margin:32px 0;">
  <p style="font-size:12px;color:#bbb;">由 Redvis 自动发送 · 小红书竞品洞察工具</p>
</div>"""
    msg.attach(MIMEText(html, "html", "utf-8"))
    try:
        with smtplib.SMTP_SSL("smtp.163.com", 465) as server:
            server.login(MAIL_USER, MAIL_PASS)
            server.sendmail(MAIL_USER, to_email, msg.as_string())
        print(f"[email] 报告通知已发送至 {to_email}")
    except Exception as e:
        print(f"[email] 发送失败: {e}")


def _build_flat_marketing_points(matrix: dict, brand: str, competitor_keywords: list) -> list:
    """从三维矩阵提取平铺营销点列表（纯 Python，不调 AI）"""
    DIMS = ["official_image", "official_video", "ugc_image", "ugc_video"]
    all_brands = [brand] + list(competitor_keywords)

    # keyword → {sources, note_ids, brands}
    kw_map: dict = {}
    for b in all_brands:
        for dim in DIMS:
            cell = matrix.get(b, {}).get(dim, {})
            for kw in cell.get("top_keywords", []):
                if kw not in kw_map:
                    kw_map[kw] = {"sources": set(), "note_ids": [], "brands": set()}
                kw_map[kw]["sources"].add(dim)
                kw_map[kw]["note_ids"].extend(cell.get("note_ids", []))
                kw_map[kw]["brands"].add(b)

    result = []
    for kw, data in kw_map.items():
        # 去重 note_ids，保留顺序
        seen = set()
        deduped = [nid for nid in data["note_ids"] if not (nid in seen or seen.add(nid))]
        result.append({
            "keyword": kw,
            "sources": list(data["sources"]),
            "note_count": len(deduped),
            "note_ids": deduped[:20],
            "brands": list(data["brands"]),
        })

    result.sort(key=lambda x: x["note_count"], reverse=True)
    return result


def _build_note_cards(notes: list[dict], meta_by_note: dict) -> list:
    cards = []
    for n in sorted(notes, key=lambda item: item.get("published_at") or "", reverse=True):
        meta = meta_by_note.get(n["id"], {})
        cards.append({
            "id": n["id"],
            "title": n.get("title", ""),
            "author_nickname": n.get("author_nickname", ""),
            "author_type": meta.get("author_type", "ugc"),
            "keyword_type": meta.get("keyword_type", "brand"),
            "brand": meta.get("brand", ""),
            "note_type": n.get("note_type", "normal"),
            "liked_count": n.get("liked_count", 0),
            "collected_count": n.get("collected_count", 0),
            "comment_count": n.get("comment_count", 0),
            "share_count": n.get("share_count", 0),
            "description": (n.get("description") or "")[:200],
            "tags": n.get("tags", []),
            "cover_url": n.get("cover_url", ""),
            "published_at": n.get("published_at", ""),
        })
    return cards


async def run_task(task_id: str):
    task = get_task(task_id)
    if not task:
        return

    brand_keywords    = task["brand_keywords"]
    competitor_keywords = task["competitor_keywords"]
    industry_keywords = task.get("industry_keywords") or []
    task_type         = task.get("task_type", "benchmark")
    sample_size       = task.get("sample_size", 5)
    # monitor 类型固定 sample_size=100
    if task_type == "monitor":
        sample_size = 100
    official_sample_size = task.get("official_sample_size", 30)
    time_range_days   = task.get("time_range_days", 30)
    time_range_days_list = task.get("time_range_days_list") or [time_range_days]
    comment_limit     = task.get("comment_limit", 500)
    brand             = brand_keywords[0] if brand_keywords else "品牌"
    # 负面信号词：任务自定义词表 + 默认词表合并
    custom_neg = task.get("negative_keywords") or []
    negative_signals = list(dict.fromkeys(custom_neg + DEFAULT_NEGATIVE_SIGNALS))
    # 官号配置：优先新结构 official_accounts，其次兼容旧 official_account_urls
    official_account_urls = task.get("official_account_urls") or {}
    official_accounts = task.get("official_accounts") or {}

    def resolve_official_accounts(brand_name: str, keywords: list) -> list:
        accounts = official_accounts.get(brand_name) or []
        if accounts:
            return accounts
        legacy_uid = official_account_urls.get(brand_name)
        if legacy_uid:
            return [{
                "user_id": legacy_uid,
                "nickname": brand_name,
                "verified": True,
                "score": 100,
                "source": "legacy",
                "selected": True,
            }]
        return []

    try:
        update_task_status(task_id, "running")
        append_task_step(task_id, "任务开始", pct=2)
        log_event("task_start", email=task.get("email"), task_id=task_id,
                  message=f"任务开始 brand={brand} type={task_type} sample={sample_size}",
                  meta={"task_type": task_type, "brand": brand, "sample_size": sample_size})

        brand_note_ids = set()
        industry_note_ids = set()
        brand_task_notes_meta_snapshot = []

        if task_type in ("growth", "insight"):
            append_task_step(task_id, "开始品牌官号笔记采集（并发）", pct=3)
            official_tasks = []
            for kw in brand_keywords:
                accounts = resolve_official_accounts(brand, brand_keywords)
                official_tasks.append(collect_official_for_task(
                    task_id=task_id,
                    brand_name=brand,
                    brand_keywords=brand_keywords,
                    keyword=kw,
                    keyword_type="brand",
                    accounts=accounts,
                    sample_size=official_sample_size,
                    negative_signals=negative_signals,
                ))
            official_results = await asyncio.gather(*official_tasks)
            discovered_accounts = [acc for _, _, accs in official_results for acc in (accs or [])]
            if discovered_accounts and brand not in official_accounts:
                official_accounts[brand] = discovered_accounts

            append_task_step(task_id, "正在抓取品牌相关笔记（并发）", pct=5)
            brand_ugc_tasks = []
            for kw in brand_keywords:
                brand_ugc_tasks.append(collect_for_task(
                    task_id=task_id,
                    keywords=[kw],
                    keyword_type="brand",
                    brand_keywords=brand_keywords,
                    competitor_keywords=[],
                    sample_size=sample_size,
                    negative_signals=negative_signals,
                ))
            await asyncio.gather(*brand_ugc_tasks)

            brand_task_notes_meta_snapshot = supabase.table("task_notes").select("*").eq("task_id", task_id).execute().data
            brand_note_ids = {r["note_id"] for r in brand_task_notes_meta_snapshot}

            if industry_keywords:
                append_task_step(task_id, "正在抓取行业趋势笔记（并发）", pct=12)
                industry_ugc_tasks = []
                industry_sample = sample_size * 2 if task_type == "insight" else sample_size
                for kw in industry_keywords:
                    industry_ugc_tasks.append(collect_for_task(
                        task_id=task_id,
                        keywords=[kw],
                        keyword_type="industry",
                        brand_keywords=[],
                        competitor_keywords=[],
                        sample_size=industry_sample,
                        negative_signals=negative_signals,
                    ))
                await asyncio.gather(*industry_ugc_tasks)
                industry_meta_rows = supabase.table("task_notes").select("*").eq("task_id", task_id).eq("keyword_type", "industry").execute().data
                industry_note_ids = {r["note_id"] for r in industry_meta_rows} - brand_note_ids
                if brand_task_notes_meta_snapshot:
                    for i in range(0, len(brand_task_notes_meta_snapshot), 200):
                        supabase.table("task_notes").upsert(brand_task_notes_meta_snapshot[i:i+200]).execute()
        else:
            # 1. 官号采集（所有品牌+竞品都跑，支持多账号；没有则自动找）
            all_brand_kw_map = {}
            for kw in brand_keywords:
                all_brand_kw_map[kw] = ("brand", kw)
            for kw in competitor_keywords:
                all_brand_kw_map[kw] = ("competitor", kw)

            append_task_step(task_id, "开始官号笔记采集（并发）", pct=3)
            official_tasks = []
            brand_names = []
            for brand_name, (kw_type, kw) in all_brand_kw_map.items():
                brand_names.append(brand_name)
                bkws = brand_keywords if kw_type == "brand" else [brand_name]
                accounts = resolve_official_accounts(brand_name, bkws)
                official_tasks.append(collect_official_for_task(
                    task_id=task_id,
                    brand_name=brand_name,
                    brand_keywords=bkws,
                    keyword=kw,
                    keyword_type=kw_type,
                    accounts=accounts,
                    sample_size=official_sample_size,
                    negative_signals=negative_signals,
                ))
            official_results = await asyncio.gather(*official_tasks)
            for brand_name, result in zip(brand_names, official_results):
                _, _, accs = result
                if accs and brand_name not in official_accounts:
                    official_accounts[brand_name] = accs

            # 2. 品牌 + 竞品 UGC 搜索，所有关键词并发
            ugc_tasks = []
            if brand_keywords:
                append_task_step(task_id, f"正在抓取品牌+竞品笔记（并发）", pct=5)
                for kw in brand_keywords:
                    ugc_tasks.append(collect_for_task(
                        task_id=task_id,
                        keywords=[kw],
                        keyword_type="brand",
                        brand_keywords=brand_keywords,
                        competitor_keywords=competitor_keywords,
                        sample_size=sample_size,
                        negative_signals=negative_signals,
                    ))
            if competitor_keywords:
                for kw in competitor_keywords:
                    ugc_tasks.append(collect_for_task(
                        task_id=task_id,
                        keywords=[kw],
                        keyword_type="competitor",
                        brand_keywords=brand_keywords,
                        competitor_keywords=competitor_keywords,
                        sample_size=sample_size,
                        negative_signals=negative_signals,
                    ))
            await asyncio.gather(*ugc_tasks)

        # 回写自动发现的多官号结果，方便排查与复用
        if official_accounts:
            try:
                supabase.table("analysis_tasks").update({"official_accounts": official_accounts}).eq("id", task_id).execute()
            except Exception:
                pass

        # 3. 取采集到的笔记 + meta
        append_task_step(task_id, "采集完成，正在整理数据", pct=55)
        task_notes_meta = supabase.table("task_notes").select("*").eq("task_id", task_id).execute().data
        note_ids = [r["note_id"] for r in task_notes_meta]
        # 分批查询避免 Supabase IN 超限（每批200）
        notes_all = []
        for i in range(0, len(note_ids), 200):
            batch = supabase.table("notes").select("*").in_("id", note_ids[i:i+200]).execute().data
            notes_all.extend(batch)

        # 分段采样：按 time_range_days_list 各时间段分别取样
        from datetime import datetime, timezone, timedelta
        notes = segmented_sample_notes(notes_all, time_range_days_list, len(notes_all))

        # meta 同步过滤
        valid_note_ids = {n["id"] for n in notes}
        task_notes_meta = [m for m in task_notes_meta if m["note_id"] in valid_note_ids]
        note_ids = list(valid_note_ids)

        comments = []
        for i in range(0, len(note_ids), 200):
            batch = supabase.table("comments").select("*").in_("note_id", note_ids[i:i+200]).execute().data
            comments.extend(batch)

        # 评论总量上限（按深度档位限制）
        comments = segment_comments(comments, comment_limit)

        ranges_desc = "、".join(f"{d}天" for d in sorted(time_range_days_list))
        append_task_step(task_id, f"共采集 {len(notes)} 篇笔记（{ranges_desc}分段），{len(comments)} 条评论", pct=60)

        # 构建 all_brand_names（自己 + 竞品）
        all_brand_names = [brand] + list(competitor_keywords)

        # 注入 brand 字段到 task_notes_meta
        # growth：品牌词统一映射主品牌，行业词保留 keyword；其余逻辑保持原样
        kw_to_brand = {kw: brand for kw in brand_keywords}
        if task_type != "growth":
            kw_to_brand.update({kw: kw for kw in competitor_keywords})
        for m in task_notes_meta:
            keyword = m.get("keyword", "")
            m["brand"] = kw_to_brand.get(keyword, keyword)
            m["is_industry"] = keyword in industry_keywords or m.get("keyword_type") == "industry"

        # 注入 brand 字段到 comments（通过 note_id → meta 映射）
        meta_by_note = {m["note_id"]: m for m in task_notes_meta}
        for c in comments:
            c["brand"] = meta_by_note.get(c.get("note_id", ""), {}).get("brand", "")

        # 注入 brand 字段到 notes（供 monitor ai_topic_stats 用）
        for n in notes:
            n["brand"] = meta_by_note.get(n["id"], {}).get("brand", brand)

        # 注入 negative_signals 到 task_notes_meta（只用真正差评词，不含询价词）
        note_signals: dict = {}
        for c in comments:
            sigs = [s for s in (c.get("inquiry_signals") or []) if s in NEGATIVE_NOTE_SIGNALS]
            if sigs:
                nid = c.get("note_id", "")
                note_signals.setdefault(nid, set()).update(sigs)
        for m in task_notes_meta:
            sigs = note_signals.get(m["note_id"])
            if sigs:
                m["negative_signals"] = list(sigs)

        # 4. 硬统计（Python，可信）
        append_task_step(task_id, "正在统计笔记数据", pct=65)
        if task_type in ("growth", "insight"):
            brand_task_notes_meta = [m for m in task_notes_meta if m["note_id"] in brand_note_ids and not m.get("is_industry")]
            industry_task_notes_meta = [m for m in task_notes_meta if m["note_id"] in industry_note_ids and m.get("is_industry")]
            brand_notes = [n for n in notes if n["id"] in brand_note_ids]
            industry_notes = [n for n in notes if n["id"] in industry_note_ids]
            brand_comments = [c for c in comments if c.get("note_id") in brand_note_ids]
            for c in brand_comments:
                c["brand"] = brand
            note_stats = compute_note_stats(brand_notes, brand_task_notes_meta, brand, brand_keywords, [])
            notes_map = note_stats.pop("_notes_map", {})
            industry_notes_sorted = sorted(industry_notes, key=lambda n: n.get("published_at") or "", reverse=True)
            industry_all_notes = _build_note_cards(industry_notes_sorted, meta_by_note)
            note_stats["industry_notes"] = industry_all_notes
            note_stats["industry_topic_stats"] = ai_topic_stats(industry_notes, brand, []) if industry_notes else {}
            brand_topic_stats = ai_topic_stats(brand_notes, brand, []) if brand_notes else {}
            # insight 模式：industry_notes 为空时用 brand_notes 作为行业分析数据
            if task_type == "insight" and not industry_notes:
                industry_notes = brand_notes
                note_stats["industry_notes"] = _build_note_cards(
                    sorted(brand_notes, key=lambda n: n.get("published_at") or "", reverse=True), meta_by_note
                )
                note_stats["industry_topic_stats"] = brand_topic_stats
        else:
            note_stats = compute_note_stats(notes, task_notes_meta, brand, brand_keywords, competitor_keywords)
            notes_map = note_stats.pop("_notes_map", {})

        if task_type == "monitor":
            # monitor 模式：话题聚类，跳过三维矩阵分析
            append_task_step(task_id, "AI 正在对笔记做话题聚类", pct=68)
            # monitor 用原始 notes（已注入 brand），不用 all_notes（有相关性过滤）
            notes_with_brand = notes
            note_stats["topic_stats"] = ai_topic_stats(notes_with_brand, brand, list(competitor_keywords))
        elif task_type == "growth":
            append_task_step(task_id, "AI 正在分析行业机会", pct=68)
        else:
            # benchmark 模式：三维矩阵分析
            append_task_step(task_id, "AI 正在分析各维度营销方向", pct=68)
            all_brand_names_for_matrix = [brand] + list(competitor_keywords)
            ai_matrix_keywords(note_stats["matrix"], notes_map, all_brand_names_for_matrix)

        append_task_step(task_id, "正在统计评论数据", pct=72)
        if task_type == "growth":
            comment_stats = compute_comment_stats(brand_comments, brand, brand_keywords, [], [brand])
        else:
            comment_stats = compute_comment_stats(comments, brand, brand_keywords, competitor_keywords, all_brand_names)

        # 评论关键词语义聚类（每个品牌独立调用）
        append_task_step(task_id, "AI 正在聚类评论关键词", pct=74)
        from gemini_analyzer import ai_cluster_comment_keywords
        cluster_brand_names = [brand] if task_type == "growth" else all_brand_names
        for b_name in cluster_brand_names:
            bcs = comment_stats["by_brand"].get(b_name, {})
            if bcs.get("total", 0) < 3:
                continue
            clusters = ai_cluster_comment_keywords(
                b_name,
                bcs.get("positive_voices", []),
                bcs.get("negative_voices", []),
            )
            comment_stats["by_brand"][b_name]["keyword_clusters"] = clusters

        # 5. AI 洞察
        if task_type == "insight":
            append_task_step(task_id, "AI 正在分析行业深度洞察", pct=74)
            industry_deep = ai_industry_deep_insights(
                industry_notes, brand, note_stats.get("industry_topic_stats", {})
            )

            append_task_step(task_id, "AI 正在分析评论洞察", pct=78)
            comment_insights = ai_comment_insights(comment_stats, brand, [brand], task_type="growth")

            append_task_step(task_id, "AI 正在分析品牌概览", pct=81)
            brand_overview = ai_brand_overview_summary(note_stats, comment_stats, brand)

            append_task_step(task_id, "AI 正在挖掘内容机会", pct=84)
            all_notes_for_mining = brand_notes + industry_notes
            opportunities = ai_opportunity_mining(all_notes_for_mining, brand, industry_deep, brand_overview)

            append_task_step(task_id, "AI 正在生成洞察建议", pct=87)
            insight_recommendations = ai_insight_recommendations(
                industry_deep,
                brand_overview,
                note_stats,
                comment_stats,
                note_stats.get("negative_notes", []),
            )

            append_task_step(task_id, "AI 正在生成报告钩子", pct=90)
            hook = ai_insight_hook(opportunities, brand_overview, industry_deep, brand)

            append_task_step(task_id, "AI 正在生成执行摘要", pct=93)
            summary = ai_executive_summary(
                note_stats, comment_stats, industry_deep, comment_insights,
                brand, [], task_type="insight",
            )

        elif task_type == "growth":
            append_task_step(task_id, "AI 正在分析行业洞察", pct=78)
            industry_insights = ai_industry_insights(industry_notes, brand, brand_topic_stats)

            append_task_step(task_id, "AI 正在分析评论洞察", pct=83)
            comment_insights = ai_comment_insights(comment_stats, brand, [brand], task_type=task_type)

            append_task_step(task_id, "AI 正在生成增长建议", pct=88)
            growth_recommendations = ai_growth_recommendations(
                note_stats.get("brand_summary", {}).get(brand, {}),
                comment_stats.get("by_brand", {}).get(brand, {}),
                industry_insights,
                note_stats.get("negative_notes", []),
            )

            append_task_step(task_id, "AI 正在生成执行摘要", pct=92)
            summary = ai_executive_summary(
                note_stats, comment_stats, growth_recommendations, comment_insights,
                brand, [], task_type=task_type,
                industry_insights=industry_insights,
            )
        else:
            append_task_step(task_id, f"AI 正在分析评论洞察（{len(all_brand_names)} 个品牌）", pct=78)
            comment_insights = ai_comment_insights(comment_stats, brand, all_brand_names, task_type=task_type)

            append_task_step(task_id, "AI 正在分析笔记洞察", pct=85)
            note_insights = ai_note_insights(
                note_stats, brand, brand_keywords, competitor_keywords,
                attack_angles=comment_insights.get("attack_angles", []),
                task_type=task_type,
            )

            append_task_step(task_id, "AI 正在生成执行摘要", pct=92)
            summary = ai_executive_summary(
                note_stats, comment_stats, note_insights, comment_insights,
                brand, competitor_keywords, task_type=task_type,
            )

        append_task_step(task_id, "AI 正在发现异常信号", pct=95)
        surprise_findings = ai_surprise_findings(note_stats, comment_stats, brand)

        # 6. 保存报告
        append_task_step(task_id, "正在保存报告", pct=97)
        flat_marketing_points = _build_flat_marketing_points(note_stats["matrix"], brand, competitor_keywords) if task_type not in ("growth", "insight") else []
        report_content = {
            "brand": brand,
            "brand_keywords": brand_keywords,
            "competitor_keywords": competitor_keywords,
            "industry_keywords": industry_keywords,
            "time_range_days": time_range_days,
            "task_type": task_type,
            # 硬统计
            "note_stats": note_stats,
            "comment_stats": comment_stats,
            "flat_marketing_points": flat_marketing_points,
            # AI 洞察
            "comment_insights": comment_insights,
            "summary": summary,
            "surprise_findings": surprise_findings,
            # 笔记索引
            "notes_index": {n["id"]: n for n in (note_stats.get("all_notes", []) + note_stats.get("industry_notes", []))},
        }
        if task_type == "insight":
            report_content["industry_deep"] = industry_deep
            report_content["brand_overview"] = brand_overview
            report_content["insight_recommendations"] = insight_recommendations
            report_content["opportunities"] = opportunities
            report_content["hook"] = hook
        elif task_type == "growth":
            report_content["industry_insights"] = industry_insights
            report_content["growth_recommendations"] = growth_recommendations
        else:
            report_content["note_insights"] = note_insights

        report_id = save_report(task_id, report_content)
        append_task_step(task_id, "报告已生成，正在跳转", pct=100)
        update_task_status(task_id, "completed", {"report_id": report_id})

        # 7. 发邮件通知
        send_report_email(task["email"], task_id, brand, task_type=task_type)
        append_task_step(task_id, f"报告通知已发送至 {task['email']}")
        log_event("task_complete", email=task.get("email"), task_id=task_id,
                  message=f"任务完成 brand={brand} type={task_type}",
                  meta={"task_type": task_type, "brand": brand})

    except Exception as e:
        import traceback
        append_task_step(task_id, f"任务失败: {str(e)}", "error")
        update_task_status(task_id, "failed")
        log_event("task_failed", level="error", email=task.get("email"), task_id=task_id,
                  message=str(e), meta={"traceback": traceback.format_exc()[-2000:]})
        raise
