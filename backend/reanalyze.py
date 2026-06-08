"""
重新跑分析（跳过采集，用已有 task_notes）
用法: python reanalyze.py <task_id>
"""
import sys
import asyncio
sys.path.insert(0, "/Users/xinjiesui/redvis/backend")

from db import get_task, update_task_status, append_task_step, save_report, supabase
from task_runner import (
    NEGATIVE_NOTE_SIGNALS, DEFAULT_NEGATIVE_SIGNALS,
    _build_flat_marketing_points,
    send_report_email,
    segmented_sample_notes,
    segment_comments,
)
from gemini_analyzer import (
    compute_note_stats, compute_comment_stats,
    ai_topic_stats, ai_matrix_keywords,
    ai_cluster_comment_keywords,
    ai_comment_insights, ai_note_insights,
    ai_executive_summary, ai_surprise_findings,
    ai_industry_deep_insights, ai_brand_overview_summary, ai_insight_recommendations,
    ai_industry_insights, ai_growth_recommendations,
    ai_opportunity_mining, ai_insight_hook,
)
from datetime import datetime, timezone, timedelta


async def reanalyze(task_id: str, override_task_type: str = None, override_industry_keywords: list = None):
    task = get_task(task_id)
    if not task:
        print(f"Task {task_id} not found")
        return

    brand_keywords      = task["brand_keywords"]
    competitor_keywords = task["competitor_keywords"]
    task_type           = override_task_type or task.get("task_type", "benchmark")
    industry_keywords   = override_industry_keywords or task.get("industry_keywords") or []
    time_range_days     = task.get("time_range_days", 30)
    time_range_days_list = task.get("time_range_days_list") or [time_range_days]
    comment_limit       = task.get("comment_limit", 500)
    brand               = brand_keywords[0] if brand_keywords else "品牌"
    custom_neg          = task.get("negative_keywords") or []
    negative_signals    = list(dict.fromkeys(custom_neg + DEFAULT_NEGATIVE_SIGNALS))

    # 重置 progress（避免 completed 状态的 progress 格式不对）
    supabase.table("analysis_tasks").update({
        "status": "running",
        "progress": {"steps": [], "pct": 0, "current_step": "", "counts": {}},
    }).eq("id", task_id).execute()
    append_task_step(task_id, "重新分析开始（使用已有笔记）", pct=55)

    # 1. 取已有 task_notes + notes
    task_notes_meta = supabase.table("task_notes").select("*").eq("task_id", task_id).execute().data
    note_ids = [r["note_id"] for r in task_notes_meta]
    print(f"Found {len(note_ids)} task_notes")

    notes_all = []
    for i in range(0, len(note_ids), 200):
        batch = supabase.table("notes").select("*").in_("id", note_ids[i:i+200]).execute().data
        notes_all.extend(batch)
    print(f"Found {len(notes_all)} notes")

    # 时间过滤：分段采样
    notes_all.sort(key=lambda n: (-(int(n.get("liked_count") or 0))))
    notes = segmented_sample_notes(notes_all, time_range_days_list, len(notes_all))
    print(f"After segmented time filter: {len(notes)} notes")

    # 同步过滤 meta
    valid_note_ids = {n["id"] for n in notes}
    task_notes_meta = [m for m in task_notes_meta if m["note_id"] in valid_note_ids]
    note_ids = list(valid_note_ids)

    # 取评论
    comments = []
    for i in range(0, len(note_ids), 200):
        batch = supabase.table("comments").select("*").in_("note_id", note_ids[i:i+200]).execute().data
        comments.extend(batch)
    # 评论总量上限（按深度档位限制）
    comments = segment_comments(comments, comment_limit)
    print(f"Found {len(comments)} comments (limit={comment_limit})")

    append_task_step(task_id, f"共 {len(notes)} 篇笔记，{len(comments)} 条评论", pct=58)

    # 构建 all_brand_names
    all_brand_names = [brand] + list(competitor_keywords)

    # brand 字段映射（多 brand_keywords → 主品牌名）
    kw_to_brand = {kw: brand for kw in brand_keywords}
    kw_to_brand.update({kw: kw for kw in competitor_keywords})
    for m in task_notes_meta:
        m["brand"] = kw_to_brand.get(m.get("keyword", ""), m.get("keyword", ""))

    # 注入 brand 到 notes（供 ai_topic_stats 用）
    meta_by_note = {m["note_id"]: m for m in task_notes_meta}
    for n in notes:
        n["brand"] = meta_by_note.get(n["id"], {}).get("brand", brand)

    # 注入 brand 到 comments
    for c in comments:
        c["brand"] = meta_by_note.get(c.get("note_id", ""), {}).get("brand", "")

    # 注入 negative_signals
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

    # 2. 硬统计
    append_task_step(task_id, "正在统计笔记数据", pct=62)

    if task_type in ("growth", "insight"):
        # 按 keyword_type 拆分品牌/行业笔记
        brand_note_ids = {m["note_id"] for m in task_notes_meta if not m.get("is_industry") and m.get("keyword_type") != "industry"}
        industry_note_ids = {m["note_id"] for m in task_notes_meta if m.get("is_industry") or m.get("keyword_type") == "industry"}
        brand_notes = [n for n in notes if n["id"] in brand_note_ids]
        industry_notes = [n for n in notes if n["id"] in industry_note_ids]
        brand_task_notes_meta = [m for m in task_notes_meta if m["note_id"] in brand_note_ids]
        industry_task_notes_meta = [m for m in task_notes_meta if m["note_id"] in industry_note_ids]
        note_stats = compute_note_stats(brand_notes, brand_task_notes_meta, brand, brand_keywords, [])
        note_stats["industry_notes"] = industry_notes
        note_stats["industry_topic_stats"] = {}
        notes_map = note_stats.pop("_notes_map", {})
        append_task_step(task_id, "AI 正在分析行业话题", pct=65)
        industry_topic_stats = ai_topic_stats(industry_notes, brand, []) if industry_notes else {}
        note_stats["industry_topic_stats"] = industry_topic_stats
        # insight 模式：industry_notes 为空时用 brand_notes 作为行业分析数据
        if task_type == "insight" and not industry_notes:
            industry_notes = brand_notes
            note_stats["industry_notes"] = industry_notes
            note_stats["industry_topic_stats"] = ai_topic_stats(brand_notes, brand, []) if brand_notes else {}
    else:
        note_stats = compute_note_stats(notes, task_notes_meta, brand, brand_keywords, competitor_keywords)
        notes_map = note_stats.pop("_notes_map", {})

        if task_type == "monitor":
            append_task_step(task_id, "AI 正在对笔记做话题聚类", pct=65)
            note_stats["topic_stats"] = ai_topic_stats(notes, brand, list(competitor_keywords))
        else:
            append_task_step(task_id, "AI 正在分析各维度营销方向", pct=65)
            all_brand_names_for_matrix = [brand] + list(competitor_keywords)
            ai_matrix_keywords(note_stats["matrix"], notes_map, all_brand_names_for_matrix)

    append_task_step(task_id, "正在统计评论数据", pct=70)
    comment_stats = compute_comment_stats(comments, brand, brand_keywords, competitor_keywords, all_brand_names)

    append_task_step(task_id, "AI 正在聚类评论关键词", pct=73)
    for b_name in all_brand_names:
        bcs = comment_stats["by_brand"].get(b_name, {})
        if bcs.get("total", 0) < 3:
            continue
        clusters = ai_cluster_comment_keywords(
            b_name,
            bcs.get("positive_voices", []),
            bcs.get("negative_voices", []),
        )
        comment_stats["by_brand"][b_name]["keyword_clusters"] = clusters

    # 3. AI 洞察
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
        all_notes_for_mining = list(brand_notes) + [n for n in industry_notes if n not in brand_notes]
        opportunities = ai_opportunity_mining(all_notes_for_mining, brand, industry_deep, brand_overview)
        append_task_step(task_id, "AI 正在生成洞察建议", pct=87)
        insight_recommendations = ai_insight_recommendations(
            industry_deep, brand_overview, note_stats, comment_stats,
            note_stats.get("negative_notes", []),
        )
        append_task_step(task_id, "AI 正在生成报告钩子", pct=90)
        hook = ai_insight_hook(opportunities, brand_overview, industry_deep, brand)
        append_task_step(task_id, "AI 正在生成执行摘要", pct=93)
        summary = ai_executive_summary(
            note_stats, comment_stats, industry_deep, comment_insights,
            brand, [], task_type="insight",
        )
        surprise_findings = []
    elif task_type == "growth":
        append_task_step(task_id, "AI 正在分析行业洞察", pct=78)
        industry_insights_data = ai_industry_insights(
            note_stats.get("industry_notes", []), brand, {}
        )
        append_task_step(task_id, "AI 正在分析评论洞察", pct=83)
        comment_insights = ai_comment_insights(comment_stats, brand, [brand], task_type=task_type)
        append_task_step(task_id, "AI 正在生成增长建议", pct=88)
        growth_recommendations = ai_growth_recommendations(
            note_stats.get("brand_summary", {}).get(brand, {}),
            comment_stats.get("by_brand", {}).get(brand, {}),
            industry_insights_data,
            note_stats.get("negative_notes", []),
        )
        append_task_step(task_id, "AI 正在生成执行摘要", pct=92)
        summary = ai_executive_summary(
            note_stats, comment_stats, growth_recommendations, comment_insights,
            brand, [], task_type=task_type, industry_insights=industry_insights_data,
        )
        append_task_step(task_id, "AI 正在发现异常信号", pct=95)
        surprise_findings = ai_surprise_findings(note_stats, comment_stats, brand)
    else:
        append_task_step(task_id, "AI 正在分析评论洞察", pct=78)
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

    # 4. 保存报告
    append_task_step(task_id, "正在保存报告", pct=97)
    flat_marketing_points = _build_flat_marketing_points(note_stats["matrix"], brand, competitor_keywords) if task_type not in ("growth", "insight") else []
    report_content = {
        "brand": brand,
        "brand_keywords": brand_keywords,
        "competitor_keywords": competitor_keywords,
        "industry_keywords": industry_keywords,
        "time_range_days": time_range_days,
        "task_type": task_type,
        "note_stats": note_stats,
        "comment_stats": comment_stats,
        "flat_marketing_points": flat_marketing_points,
        "comment_insights": comment_insights,
        "summary": summary,
        "surprise_findings": surprise_findings,
        "notes_index": {n["id"]: n for n in (note_stats.get("all_notes", []) + note_stats.get("industry_notes", []))},
    }
    if task_type == "insight":
        report_content["industry_deep"] = industry_deep
        report_content["brand_overview"] = brand_overview
        report_content["insight_recommendations"] = insight_recommendations
        report_content["opportunities"] = opportunities
        report_content["hook"] = hook
    elif task_type == "growth":
        report_content["industry_insights"] = industry_insights_data
        report_content["growth_recommendations"] = growth_recommendations
    else:
        report_content["note_insights"] = note_insights

    report_id = save_report(task_id, report_content)
    append_task_step(task_id, "报告已生成", pct=100)
    update_task_status(task_id, "completed", {"report_id": report_id})
    print(f"Done! report_id={report_id}")


if __name__ == "__main__":
    task_id = sys.argv[1] if len(sys.argv) > 1 else "6beb664e-1334-4f73-a0f8-7309041b7522"
    override_type = sys.argv[2] if len(sys.argv) > 2 else None
    override_industry = sys.argv[3].split(",") if len(sys.argv) > 3 else None
    asyncio.run(reanalyze(task_id, override_task_type=override_type, override_industry_keywords=override_industry))
