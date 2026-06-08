import re
from typing import Any

NOTE_BASE_URL = "https://www.xiaohongshu.com/explore"


ALLOWED_DIM_FIELDS = ("count", "viral_rate", "viral_count", "top_keywords")
ALLOWED_BRAND_SUMMARY_FIELDS = ("count", "viral_rate", "viral_count")
ALLOWED_TOPIC_FIELDS = ("count", "avg_liked", "max_liked", "viral_count", "viral_rate")


def _clean_text(text: str, max_len: int = 120) -> str:
    value = (text or "").strip()
    if not value:
        return ""
    value = re.sub(r"@[\w\-\u4e00-\u9fff]+", "@用户", value)
    value = re.sub(r"\s+", " ", value)
    value = re.sub(r"\b\d{11}\b", "[手机号]", value)
    value = re.sub(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", "[邮箱]", value)
    return value[:max_len]



def _note_ref(note_id: str | None, include_note_id: bool, include_note_link: bool) -> dict[str, Any]:
    ref: dict[str, Any] = {}
    if note_id and include_note_id:
        ref["note_id"] = note_id
    if note_id and include_note_link:
        ref["note_url"] = f"{NOTE_BASE_URL}/{note_id}"
    return ref



def serialize_note_evidence(notes: list[dict], *, limit: int = 5, include_note_id: bool = False,
                            include_note_link: bool = False) -> list[dict]:
    result = []
    for note in notes[:limit]:
        item = {
            "title": _clean_text(note.get("title", ""), max_len=60),
            "note_type": note.get("note_type", "normal"),
            "liked_count": int(note.get("liked_count", 0) or 0),
            "collected_count": int(note.get("collected_count", 0) or 0),
            "comment_count": int(note.get("comment_count", 0) or 0),
            "published_at": note.get("published_at", ""),
        }
        item.update(_note_ref(note.get("id"), include_note_id, include_note_link))
        result.append(item)
    return result



def serialize_quotes(quotes: list[Any], *, limit: int = 3) -> list[dict]:
    result = []
    for quote in quotes[:limit]:
        if isinstance(quote, dict):
            text = quote.get("snippet") or quote.get("content") or ""
            liked = int(quote.get("liked_count", 0) or 0)
        else:
            text = str(quote)
            liked = 0
        cleaned = _clean_text(text, max_len=100)
        if cleaned:
            result.append({"snippet": cleaned, "liked_count": liked})
    return result



def serialize_matrix(matrix: dict) -> dict:
    safe: dict[str, Any] = {}
    for brand, dims in (matrix or {}).items():
        safe[brand] = {}
        for dim, stats in (dims or {}).items():
            safe[brand][dim] = {field: stats.get(field, [] if field == "top_keywords" else 0) for field in ALLOWED_DIM_FIELDS}
    return safe



def serialize_brand_summary(brand_summary: dict) -> dict:
    return {
        brand: {field: stats.get(field, 0) for field in ALLOWED_BRAND_SUMMARY_FIELDS}
        for brand, stats in (brand_summary or {}).items()
    }



def serialize_topic_stats(topic_stats: dict) -> list[dict]:
    items = []
    for topic, stats in (topic_stats or {}).items():
        item = {"topic": topic}
        for field in ALLOWED_TOPIC_FIELDS:
            item[field] = stats.get(field, 0)
        items.append(item)
    items.sort(key=lambda item: (item.get("viral_rate", 0), item.get("count", 0)), reverse=True)
    return items[:10]



def serialize_findings(findings: list[dict], *, include_note_id: bool = False,
                       include_note_link: bool = False) -> list[dict]:
    safe = []
    for finding in (findings or [])[:6]:
        item = {
            "angle": finding.get("angle", ""),
            "finding": _clean_text(finding.get("finding", ""), max_len=220),
            "impact": finding.get("impact", "medium"),
            "evidence": _clean_text(finding.get("evidence", ""), max_len=180),
        }
        note_ids = [nid for nid in (finding.get("note_ids") or []) if nid][:3]
        if note_ids and (include_note_id or include_note_link):
            item["evidence_notes"] = [_note_ref(nid, include_note_id, include_note_link) for nid in note_ids]
        safe.append(item)
    return safe



def serialize_recommendations(recommendations: list[dict], *, include_note_id: bool = False,
                              include_note_link: bool = False) -> list[dict]:
    safe = []
    for rec in (recommendations or [])[:6]:
        item = {
            "priority": rec.get("priority", "medium"),
            "action": _clean_text(rec.get("action", ""), max_len=180),
            "rationale": _clean_text(rec.get("rationale", ""), max_len=220),
        }
        note_ids = [nid for nid in (rec.get("note_ids") or []) if nid][:3]
        if note_ids and (include_note_id or include_note_link):
            item["reference_notes"] = [_note_ref(nid, include_note_id, include_note_link) for nid in note_ids]
        safe.append(item)
    return safe



def serialize_comment_brand_stats(stats: dict) -> dict:
    return {
        "total": int(stats.get("total", 0) or 0),
        "sentiment_ratio": float(stats.get("sentiment_ratio", 0) or 0),
        "keyword_freq": list(stats.get("keyword_freq", []))[:10],
        "positive_keyword_freq": list(stats.get("positive_keyword_freq", []))[:10],
        "negative_keyword_freq": list(stats.get("negative_keyword_freq", []))[:10],
        "competitor_mentions": dict(stats.get("competitor_mentions", {})),
        "keyword_clusters": stats.get("keyword_clusters", {"positive_themes": [], "negative_themes": []}),
        "positive_quotes": serialize_quotes(stats.get("positive_voices", []), limit=3),
        "negative_quotes": serialize_quotes(stats.get("negative_voices", []), limit=3),
    }



def serialize_comment_insights(comment_insights: dict) -> dict:
    by_brand = {}
    for brand, item in (comment_insights.get("by_brand") or {}).items():
        by_brand[brand] = {
            "positive_summary": _clean_text(item.get("positive_summary", ""), max_len=180),
            "negative_summary": _clean_text(item.get("negative_summary", ""), max_len=180),
            "top_positive_quotes": serialize_quotes(item.get("top_positive_quotes", []), limit=2),
            "top_negative_quotes": serialize_quotes(item.get("top_negative_quotes", []), limit=2),
            "insight": _clean_text(item.get("insight", ""), max_len=180),
        }
    return {
        "by_brand": by_brand,
        "reputation_summary": _clean_text(comment_insights.get("reputation_summary", ""), max_len=180),
        "cross_brand_insight": _clean_text(comment_insights.get("cross_brand_insight", ""), max_len=180),
        "attack_angles": [
            {
                "target": item.get("target", ""),
                "weakness": _clean_text(item.get("weakness", ""), max_len=160),
                "counter": _clean_text(item.get("counter", ""), max_len=180),
            }
            for item in (comment_insights.get("attack_angles") or [])[:5]
        ],
    }



def serialize_keyword_insight(data: dict, *, include_note_id: bool = False,
                              include_note_link: bool = False) -> dict:
    note_stats = data.get("note_stats", {})
    comment_stats = data.get("comment_stats", {})
    primary_brand = data.get("subject", "")
    return {
        "type": "keyword_insight",
        "subject": primary_brand,
        "input": data.get("input", {}),
        "coverage": data.get("coverage", {}),
        "summary": data.get("summary", {}),
        "content_overview": {
            "total_notes": note_stats.get("total_notes", 0),
            "matrix": serialize_matrix(note_stats.get("matrix", {})),
            "brand_summary": serialize_brand_summary(note_stats.get("brand_summary", {})),
            "topic_clusters": serialize_topic_stats(note_stats.get("topic_stats", {})),
            "top_kols": [
                {
                    "note_title": _clean_text(item.get("note_title", ""), max_len=60),
                    "liked_count": int(item.get("liked_count", 0) or 0),
                    "brand": item.get("brand", primary_brand),
                    **_note_ref(item.get("note_id"), include_note_id, include_note_link),
                }
                for item in (note_stats.get("kol_list_by_brand", {}).get(primary_brand, []) or [])[:5]
            ],
            "sample_notes": serialize_note_evidence(note_stats.get("all_notes", []), limit=5,
                                                     include_note_id=include_note_id,
                                                     include_note_link=include_note_link),
        },
        "insights": {
            "brand_strengths": note_stats.get("brand_summary", {}).get(primary_brand, {}),
            "key_findings": serialize_findings(data.get("note_insights", {}).get("key_findings", []),
                                                include_note_id=include_note_id,
                                                include_note_link=include_note_link),
            "recommendations": serialize_recommendations(data.get("note_insights", {}).get("recommendations", []),
                                                          include_note_id=include_note_id,
                                                          include_note_link=include_note_link),
            "surprise_findings": data.get("surprise_findings", [])[:3],
        },
        "comment_overview": {
            "enabled": bool(data.get("input", {}).get("analyze_comments")),
            "total_comments": int(comment_stats.get("total_comments", 0) or 0),
            "by_brand": {
                brand: serialize_comment_brand_stats(stats)
                for brand, stats in (comment_stats.get("by_brand") or {}).items()
            },
            "insights": serialize_comment_insights(data.get("comment_insights", {})),
        },
    }



def serialize_account_insight(data: dict, *, include_note_id: bool = False,
                              include_note_link: bool = False) -> dict:
    note_stats = data.get("note_stats", {})
    subject = data.get("subject", "")
    return {
        "type": "account_insight",
        "subject": subject,
        "input": data.get("input", {}),
        "coverage": data.get("coverage", {}),
        "summary": data.get("summary", {}),
        "account_overview": {
            "total_notes": note_stats.get("total_notes", 0),
            "matrix": serialize_matrix(note_stats.get("matrix", {})),
            "brand_summary": serialize_brand_summary(note_stats.get("brand_summary", {})),
            "topic_clusters": serialize_topic_stats(note_stats.get("topic_stats", {})),
            "publish_patterns": data.get("publish_patterns", {}),
            "sample_notes": serialize_note_evidence(note_stats.get("all_notes", []), limit=6,
                                                     include_note_id=include_note_id,
                                                     include_note_link=include_note_link),
        },
        "insights": {
            "key_findings": serialize_findings(data.get("note_insights", {}).get("key_findings", []),
                                                include_note_id=include_note_id,
                                                include_note_link=include_note_link),
            "recommendations": serialize_recommendations(data.get("note_insights", {}).get("recommendations", []),
                                                          include_note_id=include_note_id,
                                                          include_note_link=include_note_link),
        },
    }



def serialize_comment_insight(data: dict, *, include_note_id: bool = False,
                              include_note_link: bool = False) -> dict:
    comment_stats = data.get("comment_stats", {})
    subject = data.get("subject", "")
    return {
        "type": "comment_insight",
        "subject": subject,
        "input": data.get("input", {}),
        "coverage": data.get("coverage", {}),
        "summary": {
            "reputation_summary": _clean_text(data.get("comment_insights", {}).get("reputation_summary", ""), max_len=180),
            "total_comments": int(comment_stats.get("total_comments", 0) or 0),
        },
        "comment_overview": {
            "by_brand": {
                brand: serialize_comment_brand_stats(stats)
                for brand, stats in (comment_stats.get("by_brand") or {}).items()
            },
            "insights": serialize_comment_insights(data.get("comment_insights", {})),
            "source_notes": serialize_note_evidence(data.get("source_notes", []), limit=5,
                                                     include_note_id=include_note_id,
                                                     include_note_link=include_note_link),
        },
    }



def serialize_note_preview(data: dict, *, include_note_id: bool = True,
                           include_note_link: bool = True) -> dict:
    return {
        "type": "note_preview",
        "notes": serialize_note_evidence(data.get("notes", []), limit=10,
                                          include_note_id=include_note_id,
                                          include_note_link=include_note_link),
    }



def serialize_public_result(tool_name: str, data: dict, *, include_note_id: bool = False,
                            include_note_link: bool = False) -> dict:
    if tool_name == "keyword_insight":
        return serialize_keyword_insight(data, include_note_id=include_note_id, include_note_link=include_note_link)
    if tool_name == "account_insight":
        return serialize_account_insight(data, include_note_id=include_note_id, include_note_link=include_note_link)
    if tool_name == "comment_insight":
        return serialize_comment_insight(data, include_note_id=include_note_id, include_note_link=include_note_link)
    if tool_name == "note_preview":
        return serialize_note_preview(data, include_note_id=include_note_id, include_note_link=include_note_link)
    raise ValueError(f"Unsupported tool_name: {tool_name}")
