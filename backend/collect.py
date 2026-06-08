import asyncio
import os
import sys
sys.path.append(os.path.dirname(__file__))

from tikhub import search_notes, search_users, get_note_detail, get_note_comments, get_user_posted_notes
from db import (upsert_note, upsert_comments, link_note_to_task,
                append_task_step, update_task_counts, supabase)
from media_analyzer import analyze_video

DEFAULT_NEGATIVE_SIGNALS = [
    # 询价/咨询（用于评论统计，不用于负面笔记判断）
    "多少钱", "怎么收费", "价格", "费用", "优惠",
    "怎么报名", "链接", "怎么买", "怎么联系", "微信",
    "靠谱吗", "有没有效果", "适合我吗", "值得吗",
    # 负面评价
    "差评", "退款", "骗", "坑", "后悔", "不推荐",
    "避雷", "踩雷", "投诉", "过敏", "烂脸", "变质",
]

# 只有这些词才触发「负面笔记」标记
NEGATIVE_NOTE_SIGNALS = [
    "差评", "退款", "骗", "坑", "后悔", "不推荐",
    "避雷", "踩雷", "投诉", "过敏", "烂脸", "变质",
]


def classify_author(user: dict, brand_keywords: list, competitor_keywords: list) -> str:
    nickname = user.get("nickname", "") or user.get("name", "")
    nickname_lower = nickname.lower()
    all_keywords = brand_keywords + competitor_keywords
    # 昵称包含品牌/竞品关键词 → 官号
    for kw in all_keywords:
        if kw.lower() in nickname_lower:
            return "official"
    # 平台认证官号标志
    if user.get("red_official_verified") or user.get("show_red_official_verify_icon"):
        return "official"
    return "ugc"


def parse_note(raw: dict) -> dict:
    """从搜索结果或详情中提取标准字段"""
    user = raw.get("user", {})
    interact = raw.get("interact_info", {})

    # 发布时间：timestamp 是 Unix 秒，转为 ISO 格式存入 published_at
    ts = raw.get("timestamp") or raw.get("time")
    published_at = None
    if ts:
        from datetime import datetime, timezone
        published_at = datetime.fromtimestamp(int(ts), tz=timezone.utc).isoformat()

    return {
        "id": raw.get("note_id") or raw.get("id"),
        "title": raw.get("title", ""),
        "description": raw.get("desc", ""),
        "note_type": raw.get("type") or ("video" if _extract_video_url(raw) else "normal"),
        "author_id": user.get("user_id") or user.get("userid") or user.get("id"),
        "author_nickname": user.get("nickname") or user.get("name", ""),
        "author_verified": user.get("red_official_verified", False),
        "liked_count": interact.get("liked_count") or raw.get("liked_count") or 0,
        "collected_count": interact.get("collected_count") or raw.get("collected_count") or 0,
        "comment_count": interact.get("comment_count") or raw.get("comments_count") or 0,
        "share_count": interact.get("share_count") or raw.get("shared_count") or 0,
        "cover_url": _extract_cover_url(raw),
        "video_url": _extract_video_url(raw),
        "tags": [t.get("name", "") for t in raw.get("tag_list") or raw.get("tag_info", {}).get("tags", [])],
        "ip_location": raw.get("ip_location", ""),
        "published_at": published_at,
    }


def _extract_cover_url(raw: dict) -> str:
    # 搜索接口返回的 cover 字段
    cover = raw.get("cover", {})
    if cover:
        return cover.get("url_size_large") or cover.get("url", "")
    # 详情接口返回的 image_list
    image_list = raw.get("image_list") or raw.get("images_list", [])
    if image_list:
        return image_list[0].get("url_size_large") or image_list[0].get("url", "")
    # 视频笔记封面
    video_info = raw.get("video_info") or raw.get("video_info_v2", {})
    if video_info:
        thumb = video_info.get("image", {}).get("thumbnail", "")
        if thumb:
            return thumb
    return ""


def _extract_video_url(raw: dict) -> str:
    note_list = raw.get("note_list", [])
    if note_list:
        url_info_list = note_list[0].get("video", {}).get("url_info_list", [])
        if url_info_list:
            return url_info_list[-1].get("url", "")
    return ""


def parse_comment(raw: dict, note_id: str, negative_signals: list = None) -> dict:
    user = raw.get("user_info") or raw.get("user", {})
    interact = raw.get("interact_info", {})
    content = raw.get("content", "")
    signals_list = negative_signals if negative_signals is not None else DEFAULT_NEGATIVE_SIGNALS
    signals = [s for s in signals_list if s in content]

    return {
        "id": raw.get("id"),
        "note_id": note_id,
        "content": content,
        "author_id": user.get("user_id") or user.get("userid", ""),
        "author_nickname": user.get("nickname", ""),
        "liked_count": interact.get("liked_count", 0),
        "inquiry_signals": signals,
    }


def _is_multiword_english(keyword: str) -> bool:
    parts = keyword.strip().split()
    return len(parts) >= 2 and all(p.isascii() for p in parts)


def _matches_keyword(text: str, keyword: str) -> bool:
    """宽松匹配：英文多词关键词允许拆词全部命中；其余仍严格子串"""
    text_lower = text.lower()
    kw_lower = keyword.lower().strip()
    if kw_lower in text_lower:          # 精确子串命中（覆盖大小写变体）
        return True
    if _is_multiword_english(keyword):  # 英文多词宽松：所有 token 都要出现
        return all(p in text_lower for p in kw_lower.split())
    return False


def _normalize_brand_tokens(keyword: str) -> list[str]:
    keyword = (keyword or "").strip()
    if not keyword:
        return []
    variants = [keyword]
    removable_suffixes = ["官方", "旗舰店", "服务号", "品牌馆", "福利社", "家长号"]
    for suffix in removable_suffixes:
        if keyword.endswith(suffix) and len(keyword) > len(suffix):
            variants.append(keyword[:-len(suffix)].strip())
    weak_suffixes = ["新数学", "数学", "英语", "语文", "思维", "启蒙", "教育", "学习", "课堂", "课程", "app", "APP"]
    for suffix in weak_suffixes:
        if keyword.endswith(suffix) and len(keyword) > len(suffix):
            variants.append(keyword[:-len(suffix)].strip())
    if len(keyword) >= 3:
        variants.append(keyword[:2])
    return [v for v in dict.fromkeys(v for v in variants if v)]


def _build_official_queries(brand_name: str, brand_keywords: list) -> list[str]:
    queries = []
    for kw in [brand_name, *(brand_keywords or [])]:
        queries.extend(_normalize_brand_tokens(kw))
    return list(dict.fromkeys(q for q in queries if q))[:6]


def _candidate_looks_official(candidate: dict) -> bool:
    text = f"{candidate.get('nickname', '')} {candidate.get('desc', '')}".lower()
    if candidate.get("verified"):
        return True
    return any(term in text for term in ["官方", "旗舰店", "服务号", "品牌馆", "福利社", "家长号"])


def _official_score(brand_name: str, brand_keywords: list, candidate: dict) -> int:
    nickname = (candidate.get("nickname") or "").strip()
    desc = (candidate.get("desc") or "").strip()
    text = f"{nickname} {desc}".lower()
    score = 0

    all_keywords = [brand_name, *(brand_keywords or [])]
    expanded_keywords = []
    for kw in all_keywords:
        expanded_keywords.extend(_normalize_brand_tokens(kw))
    all_keywords = [kw.strip() for kw in expanded_keywords if kw and kw.strip()]
    all_keywords = list(dict.fromkeys(all_keywords))

    nickname_lower = nickname.lower()
    for kw in all_keywords:
        kw_lower = kw.lower()
        if kw_lower and kw_lower in nickname_lower:
            score += 40
            if nickname_lower.startswith(kw_lower):
                score += 10
        if kw_lower and kw_lower in text:
            score += 15

    if candidate.get("verified"):
        score += 25

    official_terms = ["官方", "旗舰店", "服务号", "福利社", "家长号", "品牌馆"]
    score += sum(20 if term == "官方" else 10 for term in official_terms if term in text)

    penalty_terms = ["测评", "分享", "好物", "代理", "招商", "加盟", "代购"]
    score -= sum(25 for term in penalty_terms if term in text)
    return score



def _normalize_official_accounts(raw_accounts: list, source: str = "auto") -> list:
    normalized = []
    seen = set()
    for item in raw_accounts or []:
        uid = item.get("user_id") if isinstance(item, dict) else None
        if not uid or uid in seen:
            continue
        seen.add(uid)
        normalized.append({
            "user_id": uid,
            "nickname": item.get("nickname", "") if isinstance(item, dict) else "",
            "verified": bool(item.get("verified")) if isinstance(item, dict) else False,
            "score": int(item.get("score", 0)) if isinstance(item, dict) else 0,
            "source": item.get("source", source) if isinstance(item, dict) else source,
            "selected": item.get("selected", True) if isinstance(item, dict) else True,
        })
    return normalized


async def discover_official_accounts(brand_name: str, brand_keywords: list, limit: int = 5) -> list:
    candidates = []
    seen = set()
    queries = _build_official_queries(brand_name, brand_keywords)

    for query in queries:
        search_id = None
        for page in range(1, 3):
            try:
                users, search_id = await search_users(query, page=page, search_id=search_id)
            except Exception:
                break
            if not users:
                break
            for user in users:
                uid = user.get("user_id")
                if not uid or uid in seen:
                    continue
                seen.add(uid)
                candidate = {
                    **user,
                    "score": _official_score(brand_name, brand_keywords, user),
                    "source": "auto",
                    "selected": True,
                }
                candidates.append(candidate)
            if len(users) < 20:
                break

    # fallback：若用户搜索结果为空/太差，则从品牌笔记作者里反推疑似官号
    if not any(c.get("score", 0) >= 50 for c in candidates):
        for query in queries[:3]:
            search_id = None
            session_id = None
            try:
                raw_notes, search_id, session_id = await search_notes(query, page=1, sort_type="general")
            except Exception:
                continue
            for raw_note in raw_notes[:20]:
                user = raw_note.get("user") or {}
                uid = user.get("user_id") or user.get("userid") or user.get("id")
                if not uid or uid in seen:
                    continue
                candidate = {
                    "user_id": uid,
                    "nickname": user.get("nickname") or user.get("name") or "",
                    "desc": user.get("desc") or user.get("description") or user.get("signature") or "",
                    "verified": bool(user.get("red_official_verified") or user.get("show_red_official_verify_icon") or user.get("official_verified") or user.get("verified") or (user.get("red_official_verify_type") or 0) > 0),
                    "score": _official_score(brand_name, brand_keywords, user),
                    "source": "note_author",
                    "selected": True,
                }
                if _candidate_looks_official(candidate) or candidate.get("score", 0) >= 50:
                    seen.add(uid)
                    candidates.append(candidate)
            if candidates:
                break

    candidates.sort(key=lambda x: (-(x.get("score") or 0), not x.get("verified", False), x.get("nickname", "")))
    shortlisted = [c for c in candidates if c.get("score", 0) >= 50]
    if not shortlisted:
        shortlisted = [c for c in candidates if _candidate_looks_official(c) and c.get("score", 0) >= 35]

    # 最终兜底：从历史 notes 表里找昵称含品牌词的作者
    if not shortlisted:
        all_kws = list(dict.fromkeys([brand_name, *(brand_keywords or [])]))
        db_candidates = []
        for kw in all_kws[:3]:
            try:
                rows = supabase.table("notes").select(
                    "author_id,author_nickname,author_verified"
                ).ilike("author_nickname", f"%{kw}%").limit(20).execute().data or []
                for row in rows:
                    uid = row.get("author_id")
                    if not uid or uid in seen:
                        continue
                    seen.add(uid)
                    cand = {
                        "user_id": uid,
                        "nickname": row.get("author_nickname", ""),
                        "desc": "",
                        "verified": bool(row.get("author_verified")),
                        "source": "db_history",
                        "selected": True,
                    }
                    cand["score"] = _official_score(brand_name, brand_keywords, cand)
                    db_candidates.append(cand)
            except Exception:
                pass
        db_candidates.sort(key=lambda x: (-(x.get("score") or 0), not x.get("verified", False), x.get("nickname", "")))
        shortlisted = db_candidates[:limit]

    return _normalize_official_accounts(shortlisted[:limit])


CONCURRENCY = 5  # 并发处理笔记数


async def _process_one_note(raw_note: dict, task_id: str, keyword: str, keyword_type: str,
                             brand_keywords: list, competitor_keywords: list,
                             negative_signals: list, semaphore: asyncio.Semaphore) -> tuple[int, int]:
    """并发处理单篇笔记：获取详情 + 存储 + 获取评论，返回 (notes_delta, comments_delta)"""
    async with semaphore:
        note_id = raw_note.get("note_id") or raw_note.get("id")
        if not note_id:
            return 0, 0

        # 获取详情（最多重试3次）
        # 先保存搜索结果的互动数，详情接口可能不返回 interact_info 导致归0
        _saved_interact = raw_note.get("interact_info", {})
        note_type = raw_note.get("type", "")
        for _retry in range(3):
            try:
                detail = await get_note_detail(note_id, note_type=note_type)
                if detail:
                    raw_note.update(detail)
                    # 若详情没带互动数，恢复搜索结果的值
                    if not raw_note.get("interact_info") and _saved_interact:
                        raw_note["interact_info"] = _saved_interact
                break
            except Exception:
                if _retry < 2:
                    await asyncio.sleep(1)

        # 解析并存储笔记
        note = parse_note(raw_note)
        author_type = classify_author(raw_note.get("user", {}), brand_keywords, competitor_keywords)
        upsert_note(note)
        link_note_to_task(task_id, note["id"], keyword, keyword_type, author_type)

        # 视频内容分析
        if note.get("note_type") == "video":
            try:
                video_analysis = await analyze_video(
                    note.get("video_url", ""), note.get("title", ""), note.get("description", "")
                )
                if video_analysis and "error" not in video_analysis:
                    note["video_analysis"] = video_analysis
                    upsert_note(note)
            except Exception:
                pass

        # 获取评论（最多重试2次）
        comments_delta = 0
        for _retry in range(2):
            try:
                raw_comments = await get_note_comments(note_id)
                comments = [parse_comment(c, note_id, negative_signals) for c in raw_comments if c.get("id")]
                upsert_comments(comments)
                comments_delta = len(comments)
                break
            except Exception:
                if _retry < 1:
                    await asyncio.sleep(1)

        return 1, comments_delta


async def collect_for_task(task_id: str, keywords: list, keyword_type: str,
                           brand_keywords: list, competitor_keywords: list,
                           sample_size: int = 5, negative_signals: list = None,
                           existing_note_ids: set | None = None):
    """采集一组关键词的笔记和评论"""
    notes_found = 0
    notes_fetched = 0
    comments_fetched = 0
    semaphore = asyncio.Semaphore(CONCURRENCY)

    for keyword in keywords:
        append_task_step(task_id, f"开始搜索「{keyword}」相关笔记")

        # 英文多词关键词（如 "Africa Celebrity"）：直接信任 TikHub 搜索结果，不做二次过滤
        # 中文/单词关键词：仍做标题+描述+标签的预过滤
        has_multiword_en = any(_is_multiword_english(kw) for kw in keywords)

        # 补采已有任务时，前几页往往全是已采过的旧笔记，需要拿更多原始结果再去重
        if existing_note_ids:
            raw_limit = max(sample_size * 5, sample_size + 100)
        else:
            raw_limit = sample_size * 5 if has_multiword_en else sample_size
        search_results = []
        page = 1
        search_id = None
        session_id = None
        from datetime import datetime, timezone
        cutoff = datetime.now(tz=timezone.utc).timestamp() - 180 * 86400
        empty_pages = 0
        while len(search_results) < raw_limit:
            # 补采时某些页会长时间失败，快速跳过坏页继续往后翻
            batch = []
            max_retries = 2 if existing_note_ids else 5
            for _retry in range(max_retries):
                try:
                    batch, search_id, session_id = await search_notes(
                        keyword, page=page, search_id=search_id, session_id=session_id,
                        sort_type="general")
                    if batch:
                        break
                    await asyncio.sleep(2)
                except Exception:
                    await asyncio.sleep(2)
            if not batch:
                empty_pages += 1
                if empty_pages >= 3:
                    break
                page += 1
                continue
            empty_pages = 0
            search_results.extend(batch)
            page += 1
            await asyncio.sleep(0.5)

        # 过滤 180 天以外的笔记
        search_results = [n for n in search_results if int(n.get("timestamp") or n.get("time") or 0) >= cutoff]

        # 过滤与品牌无关的笔记（标题+描述+标签必须包含至少一个关键词）
        # 英文多词关键词直接信任搜索结果，跳过二次过滤
        if not has_multiword_en:
            def is_relevant(n):
                text = " ".join(filter(None, [
                    n.get("title", ""),
                    n.get("desc", ""),
                    " ".join(t.get("name", "") for t in (n.get("tag_list") or [])),
                ]))
                return any(_matches_keyword(text, kw) for kw in keywords)
            search_results = [n for n in search_results if is_relevant(n)]

        if existing_note_ids:
            deduped_results = []
            seen_ids = set()
            for raw in search_results:
                note_id = raw.get("note_id") or raw.get("id")
                if not note_id or note_id in existing_note_ids or note_id in seen_ids:
                    continue
                seen_ids.add(note_id)
                deduped_results.append(raw)
            search_results = deduped_results
        search_results = search_results[:sample_size]
        notes_found += len(search_results)
        update_task_counts(task_id, notes_found=notes_found)

        append_task_step(task_id, f"正在并发处理「{keyword}」{len(search_results)}篇笔记")

        # 并发处理所有笔记
        tasks = [
            _process_one_note(raw_note, task_id, keyword, keyword_type,
                              brand_keywords, competitor_keywords, negative_signals, semaphore)
            for raw_note in search_results
        ]
        results = await asyncio.gather(*tasks)

        for nd, cd in results:
            notes_fetched += nd
            comments_fetched += cd
        update_task_counts(task_id, notes_fetched=notes_fetched, comments_fetched=comments_fetched)

        append_task_step(task_id, f"「{keyword}」采集完成，共{notes_fetched}篇笔记")

    return notes_fetched, comments_fetched


def _parse_official_note(raw: dict) -> dict:
    """从 get_user_posted_notes 返回的笔记解析标准字段（字段名与搜索接口不同）"""
    from datetime import datetime, timezone
    ct = raw.get("create_time")
    published_at = datetime.fromtimestamp(int(ct), tz=timezone.utc).isoformat() if ct else None

    return {
        "id": raw.get("id"),
        "title": raw.get("display_title") or raw.get("title", ""),
        "description": raw.get("desc", ""),
        "note_type": "video" if raw.get("type") == "video" else "normal",
        "author_id": raw.get("user", {}).get("user_id") or raw.get("user", {}).get("userid", ""),
        "author_nickname": raw.get("user", {}).get("nickname") or raw.get("user", {}).get("name", ""),
        "author_verified": True,  # 官号
        "liked_count": raw.get("nice_count") or raw.get("liked_count") or 0,
        "collected_count": raw.get("collected_count") or 0,
        "comment_count": raw.get("comments_count") or raw.get("comment_count") or 0,
        "share_count": raw.get("share_count") or 0,
        "cover_url": _extract_cover_url(raw),
        "video_url": _extract_video_url(raw),
        "tags": [t.get("name", "") for t in raw.get("tag_list") or []],
        "ip_location": raw.get("ip_location", ""),
        "published_at": published_at,
    }


async def collect_official_by_user_id(task_id: str, brand_name: str, keyword: str, keyword_type: str,
                                      user_id: str, sample_size: int = 10,
                                      negative_signals: list = None, account_label: str = "",
                                      existing_note_ids: set | None = None):
    notes_fetched = 0
    comments_fetched = 0
    cursor = None

    while notes_fetched < sample_size:
        try:
            raw_notes, cursor = await get_user_posted_notes(user_id=user_id, cursor=cursor)
        except Exception as e:
            append_task_step(task_id, f"官号采集失败: {e}", "error")
            break

        if not raw_notes:
            break

        for raw in raw_notes:
            if notes_fetched >= sample_size:
                break

            note = _parse_official_note(raw)
            if not note["id"]:
                continue
            if existing_note_ids and note["id"] in existing_note_ids:
                continue

            for _retry in range(3):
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
                    if _retry < 2:
                        await asyncio.sleep(1)

            upsert_note(note)
            link_note_to_task(task_id, note["id"], keyword, keyword_type, "official")
            notes_fetched += 1
            update_task_counts(task_id, notes_fetched=notes_fetched)

            try:
                raw_comments = await get_note_comments(note["id"])
                comments = [parse_comment(c, note["id"], negative_signals) for c in raw_comments if c.get("id")]
                upsert_comments(comments)
                comments_fetched += len(comments)
                update_task_counts(task_id, comments_fetched=comments_fetched)
            except Exception:
                pass

            await asyncio.sleep(0.5)

        if not cursor:
            break

    append_task_step(task_id, f"「{brand_name}」官号 {account_label or user_id} 采集完成，共{notes_fetched}篇")
    return notes_fetched, comments_fetched


async def collect_official_for_task(task_id: str, brand_name: str, brand_keywords: list,
                                     keyword: str, keyword_type: str,
                                     user_id: str = None, accounts: list = None,
                                     sample_size: int = 10, negative_signals: list = None,
                                     existing_note_ids: set | None = None):
    """采集官号最新笔记。优先 accounts，多账号合并；否则兼容单 user_id；都没有则自动发现。"""
    normalized_accounts = _normalize_official_accounts(accounts)

    if not normalized_accounts and user_id:
        normalized_accounts = _normalize_official_accounts([{
            "user_id": user_id,
            "nickname": brand_name,
            "verified": True,
            "score": 100,
            "source": "legacy",
            "selected": True,
        }], source="legacy")

    if not normalized_accounts:
        append_task_step(task_id, f"自动查找「{brand_name}」官号...")
        normalized_accounts = await discover_official_accounts(brand_name, brand_keywords)
        if not normalized_accounts:
            append_task_step(task_id, f"未找到「{brand_name}」官号，跳过官号采集")
            return 0, 0, []
        append_task_step(task_id, f"找到「{brand_name}」{len(normalized_accounts)}个官号候选，开始采集")
    else:
        append_task_step(task_id, f"开始采集「{brand_name}」官号笔记（{len(normalized_accounts)}个账号）")

    selected_accounts = [a for a in normalized_accounts if a.get("selected", True)] or normalized_accounts[:1]
    selected_accounts = selected_accounts[:5]
    total_notes = 0
    total_comments = 0

    weights = [0.3, 0.25, 0.2, 0.15, 0.1]
    allocations = []
    remaining = sample_size
    for i, account in enumerate(selected_accounts):
        if i == len(selected_accounts) - 1:
            alloc = max(1, remaining)
        else:
            alloc = max(1, int(sample_size * weights[i])) if i < len(weights) else max(1, sample_size // len(selected_accounts))
            remaining -= alloc
        allocations.append((account, alloc))

    for account, alloc in allocations:
        n, c = await collect_official_by_user_id(
            task_id=task_id,
            brand_name=brand_name,
            keyword=keyword,
            keyword_type=keyword_type,
            user_id=account["user_id"],
            sample_size=alloc,
            negative_signals=negative_signals,
            account_label=account.get("nickname", ""),
            existing_note_ids=existing_note_ids,
        )
        total_notes += n
        total_comments += c

    append_task_step(task_id, f"「{brand_name}」官号采集完成，共{total_notes}篇")
    return total_notes, total_comments, selected_accounts
