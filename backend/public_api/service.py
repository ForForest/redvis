"""
public_api/service.py
把 tikhub + gemini_analyzer 组合成三个对外可售能力：
  keyword_insight / account_insight / comment_insight
免费层：低样本、低评论、强缓存
"""
import asyncio
import os
import re
import sys
from datetime import datetime, timezone
from typing import Any

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from tikhub import search_notes, get_note_detail, get_note_comments, get_user_posted_notes
from collect import (
    parse_note, parse_comment, classify_author,
    DEFAULT_NEGATIVE_SIGNALS, NEGATIVE_NOTE_SIGNALS,
    _matches_keyword,
)
from gemini_analyzer import (
    compute_note_stats, compute_comment_stats,
    ai_matrix_keywords, ai_comment_insights, ai_note_insights,
    ai_surprise_findings, ai_cluster_comment_keywords,
)

CONCURRENCY = 4
FREE_SAMPLE_SIZE = 10
FREE_COMMENT_NOTE_LIMIT = 3
FREE_COMMENT_PAGES = 1
PAID_MAX_SAMPLE = 100
PAID_MAX_COMMENT_NOTES = 30
CACHE_TTL_SECONDS = 48 * 3600


def _clamp(value: int, lo: int, hi: int) -> int:
    return max(lo, min(hi, value))


def _cutoff_ts(days: int = 180) -> float:
    return datetime.now(tz=timezone.utc).timestamp() - days * 86400


async def _fetch_notes_for_keyword(keyword: str, sample_size: int) -> list[dict]:
    results: list[dict] = []
    page = 1
    search_id = None
    session_id = None
    cutoff = _cutoff_ts(180)
    while len(results) < sample_size:
        batch: list[dict] = []
        for _retry in range(3):
            try:
                batch, search_id, session_id = await search_notes(
                    keyword, page=page, search_id=search_id, session_id=session_id,
                    sort_type="general",
                )
                break
            except Exception:
                await asyncio.sleep(2)
        if not batch:
            break
        batch = [n for n in batch if int(n.get("timestamp") or n.get("time") or 0) >= cutoff]
        batch = [n for n in batch if _matches_keyword(
            " ".join(filter(None, [n.get("title", ""), n.get("desc", ""),
                                   " ".join(t.get("name", "") for t in (n.get("tag_list") or []))])),
            keyword,
        )]
        results.extend(batch)
        if len(batch) < 10:
            break
        page += 1
        await asyncio.sleep(0.5)
    return results[:sample_size]


async def _enrich_note(raw: dict, brand_keywords: list[str], semaphore: asyncio.Semaphore) -> dict:
    async with semaphore:
        note_id = raw.get("note_id") or raw.get("id")
        saved_interact = raw.get("interact_info", {})
        for _retry in range(2):
            try:
                detail = await get_note_detail(note_id, note_type=raw.get("type", ""))
                if detail:
                    raw.update(detail)
                    if not raw.get("interact_info") and saved_interact:
                        raw["interact_info"] = saved_interact
                break
            except Exception:
                if _retry < 1:
                    await asyncio.sleep(1)
        note = parse_note(raw)
        author_type = classify_author(raw.get("user", {}), brand_keywords, [])
        note["_author_type"] = author_type
        return note


async def _fetch_comments_for_notes(note_ids: list[str], max_notes: int, max_pages: int,
                                    negative_signals: list[str]) -> list[dict]:
    all_comments: list[dict] = []
    semaphore = asyncio.Semaphore(CONCURRENCY)

    async def _one(note_id: str) -> list[dict]:
        async with semaphore:
            try:
                raw_comments = await get_note_comments(note_id, max_pages=max_pages)
                return [parse_comment(c, note_id, negative_signals) for c in raw_comments if c.get("id")]
            except Exception:
                return []

    tasks = [_one(nid) for nid in note_ids[:max_notes]]
    results = await asyncio.gather(*tasks)
    for batch in results:
        all_comments.extend(batch)
    return all_comments


def _build_meta(notes: list[dict], keyword: str, keyword_type: str, brand: str) -> list[dict]:
    return [
        {
            "note_id": n["id"],
            "keyword": keyword,
            "keyword_type": keyword_type,
            "author_type": n.get("_author_type", "ugc"),
            "brand": brand,
        }
        for n in notes
        if n.get("id")
    ]


def _inject_brand(notes: list[dict], comments: list[dict], meta: list[dict], brand: str) -> None:
    meta_by_note = {m["note_id"]: m for m in meta}
    for n in notes:
        n["brand"] = brand
    for c in comments:
        c["brand"] = meta_by_note.get(c.get("note_id", ""), {}).get("brand", brand)


def _inject_negative_signals(meta: list[dict], comments: list[dict]) -> None:
    note_signals: dict[str, set] = {}
    for c in comments:
        sigs = [s for s in (c.get("inquiry_signals") or []) if s in NEGATIVE_NOTE_SIGNALS]
        if sigs:
            nid = c.get("note_id", "")
            note_signals.setdefault(nid, set()).update(sigs)
    for m in meta:
        sigs = note_signals.get(m["note_id"])
        if sigs:
            m["negative_signals"] = list(sigs)


def _compute_publish_patterns(notes: list[dict]) -> dict:
    hour_dist: dict[int, int] = {}
    for n in notes:
        pa = n.get("published_at")
        if not pa:
            continue
        try:
            dt = datetime.fromisoformat(pa)
            hour_dist[dt.hour] = hour_dist.get(dt.hour, 0) + 1
        except Exception:
            pass
    if not hour_dist:
        return {}
    peak_hour = max(hour_dist, key=lambda h: hour_dist[h])
    return {"hour_distribution": hour_dist, "peak_hour": peak_hour}


def _coverage_info(notes: list[dict], comments: list[dict], comment_note_limit: int) -> dict:
    note_ids_with_comments = len({c.get("note_id") for c in comments if c.get("note_id")})
    return {
        "notes_analyzed": len(notes),
        "comments_analyzed": len(comments),
        "comment_coverage_notes": note_ids_with_comments,
        "comment_coverage_limit": comment_note_limit,
        "note": "评论覆盖率受 TikHub 配额限制，实际覆盖笔记数可能低于请求数",
    }


async def run_keyword_insight(
    keyword: str,
    sample_size: int = FREE_SAMPLE_SIZE,
    analyze_comments: bool = False,
    comment_note_limit: int = FREE_COMMENT_NOTE_LIMIT,
    comment_pages: int = FREE_COMMENT_PAGES,
    plan: str = "free",
) -> dict[str, Any]:
    if plan == "free":
        sample_size = _clamp(sample_size, 1, FREE_SAMPLE_SIZE)
        comment_note_limit = _clamp(comment_note_limit, 1, FREE_COMMENT_NOTE_LIMIT)
        comment_pages = FREE_COMMENT_PAGES
    else:
        sample_size = _clamp(sample_size, 1, PAID_MAX_SAMPLE)
        comment_note_limit = _clamp(comment_note_limit, 1, PAID_MAX_COMMENT_NOTES)
        comment_pages = _clamp(comment_pages, 1, 5)

    raw_notes = await _fetch_notes_for_keyword(keyword, sample_size)
    semaphore = asyncio.Semaphore(CONCURRENCY)
    notes = await asyncio.gather(*[_enrich_note(r, [keyword], semaphore) for r in raw_notes])
    notes = [n for n in notes if n.get("id")]

    meta = _build_meta(notes, keyword, "brand", keyword)
    comments: list[dict] = []
    if analyze_comments and notes:
        note_ids = [n["id"] for n in notes]
        comments = await _fetch_comments_for_notes(note_ids, comment_note_limit, comment_pages, DEFAULT_NEGATIVE_SIGNALS)

    _inject_brand(notes, comments, meta, keyword)
    _inject_negative_signals(meta, comments)

    note_stats = compute_note_stats(notes, meta, keyword, [keyword], [])
    notes_map = note_stats.pop("_notes_map", {})
    ai_matrix_keywords(note_stats["matrix"], notes_map, [keyword])

    comment_stats = compute_comment_stats(comments, keyword, [keyword], [], [keyword])
    if comments:
        bcs = comment_stats["by_brand"].get(keyword, {})
        if bcs.get("total", 0) >= 3:
            clusters = ai_cluster_comment_keywords(
                keyword,
                bcs.get("positive_voices", []),
                bcs.get("negative_voices", []),
            )
            comment_stats["by_brand"][keyword]["keyword_clusters"] = clusters

    comment_insights = ai_comment_insights(comment_stats, keyword, [keyword], task_type="benchmark") if analyze_comments else {}
    note_insights = ai_note_insights(note_stats, keyword, [keyword], [], task_type="benchmark")
    surprise_findings = ai_surprise_findings(note_stats, comment_stats, keyword)

    return {
        "subject": keyword,
        "input": {
            "keyword": keyword,
            "sample_size": sample_size,
            "analyze_comments": analyze_comments,
            "comment_note_limit": comment_note_limit,
            "plan": plan,
        },
        "coverage": _coverage_info(notes, comments, comment_note_limit),
        "summary": {
            "executive_summary": "",
            "competitive_positioning": "",
        },
        "note_stats": note_stats,
        "comment_stats": comment_stats,
        "note_insights": note_insights,
        "comment_insights": comment_insights,
        "surprise_findings": surprise_findings,
    }


async def run_account_insight(
    user_id: str,
    sample_size: int = FREE_SAMPLE_SIZE,
    pages_limit: int = 1,
    plan: str = "free",
) -> dict[str, Any]:
    if plan == "free":
        sample_size = _clamp(sample_size, 1, FREE_SAMPLE_SIZE)
        pages_limit = 1
    else:
        sample_size = _clamp(sample_size, 1, PAID_MAX_SAMPLE)
        pages_limit = _clamp(pages_limit, 1, 5)

    raw_notes: list[dict] = []
    cursor = None
    for _ in range(pages_limit):
        try:
            batch, cursor = await get_user_posted_notes(user_id=user_id, cursor=cursor)
        except Exception:
            break
        if not batch:
            break
        raw_notes.extend(batch)
        if len(raw_notes) >= sample_size or not cursor:
            break
        await asyncio.sleep(0.5)
    raw_notes = raw_notes[:sample_size]

    semaphore = asyncio.Semaphore(CONCURRENCY)

    async def _enrich_official(raw: dict) -> dict:
        async with semaphore:
            from collect import _parse_official_note
            note = _parse_official_note(raw)
            if not note.get("id"):
                return {}
            for _retry in range(2):
                try:
                    detail = await get_note_detail(note["id"], note_type=raw.get("type", ""))
                    if detail:
                        interact = detail.get("interact_info", {})
                        if interact:
                            note["liked_count"] = interact.get("liked_count") or note["liked_count"]
                            note["collected_count"] = interact.get("collected_count") or note["collected_count"]
                            note["comment_count"] = interact.get("comment_count") or note["comment_count"]
                            note["share_count"] = interact.get("share_count") or note["share_count"]
                    break
                except Exception:
                    if _retry < 1:
                        await asyncio.sleep(1)
            note["_author_type"] = "official"
            return note

    notes = await asyncio.gather(*[_enrich_official(r) for r in raw_notes])
    notes = [n for n in notes if n.get("id")]

    label = user_id
    meta = _build_meta(notes, label, "brand", label)
    _inject_brand(notes, [], meta, label)

    note_stats = compute_note_stats(notes, meta, label, [label], [])
    notes_map = note_stats.pop("_notes_map", {})
    ai_matrix_keywords(note_stats["matrix"], notes_map, [label])

    note_insights = ai_note_insights(note_stats, label, [label], [], task_type="benchmark")
    publish_patterns = _compute_publish_patterns(notes)

    return {
        "subject": user_id,
        "input": {
            "user_id": user_id,
            "sample_size": sample_size,
            "pages_limit": pages_limit,
            "plan": plan,
        },
        "coverage": _coverage_info(notes, [], 0),
        "summary": {},
        "note_stats": note_stats,
        "note_insights": note_insights,
        "publish_patterns": publish_patterns,
    }


async def run_comment_insight(
    keyword: str,
    sample_size: int = FREE_SAMPLE_SIZE,
    comment_note_limit: int = FREE_COMMENT_NOTE_LIMIT,
    comment_pages: int = FREE_COMMENT_PAGES,
    plan: str = "free",
) -> dict[str, Any]:
    if plan == "free":
        sample_size = _clamp(sample_size, 1, FREE_SAMPLE_SIZE)
        comment_note_limit = _clamp(comment_note_limit, 1, FREE_COMMENT_NOTE_LIMIT)
        comment_pages = FREE_COMMENT_PAGES
    else:
        sample_size = _clamp(sample_size, 1, PAID_MAX_SAMPLE)
        comment_note_limit = _clamp(comment_note_limit, 1, PAID_MAX_COMMENT_NOTES)
        comment_pages = _clamp(comment_pages, 1, 5)

    raw_notes = await _fetch_notes_for_keyword(keyword, sample_size)
    semaphore = asyncio.Semaphore(CONCURRENCY)
    notes = await asyncio.gather(*[_enrich_note(r, [keyword], semaphore) for r in raw_notes])
    notes = [n for n in notes if n.get("id")]

    meta = _build_meta(notes, keyword, "brand", keyword)
    note_ids = [n["id"] for n in notes]
    comments = await _fetch_comments_for_notes(note_ids, comment_note_limit, comment_pages, DEFAULT_NEGATIVE_SIGNALS)

    _inject_brand(notes, comments, meta, keyword)
    _inject_negative_signals(meta, comments)

    comment_stats = compute_comment_stats(comments, keyword, [keyword], [], [keyword])
    if comments:
        bcs = comment_stats["by_brand"].get(keyword, {})
        if bcs.get("total", 0) >= 3:
            clusters = ai_cluster_comment_keywords(
                keyword,
                bcs.get("positive_voices", []),
                bcs.get("negative_voices", []),
            )
            comment_stats["by_brand"][keyword]["keyword_clusters"] = clusters

    comment_insights = ai_comment_insights(comment_stats, keyword, [keyword], task_type="benchmark")

    source_notes = [
        {
            "id": n["id"],
            "title": n.get("title", ""),
            "liked_count": n.get("liked_count", 0),
            "published_at": n.get("published_at", ""),
        }
        for n in notes[:comment_note_limit]
    ]

    return {
        "subject": keyword,
        "input": {
            "keyword": keyword,
            "sample_size": sample_size,
            "comment_note_limit": comment_note_limit,
            "plan": plan,
        },
        "coverage": _coverage_info(notes, comments, comment_note_limit),
        "comment_stats": comment_stats,
        "comment_insights": comment_insights,
        "source_notes": source_notes,
    }
