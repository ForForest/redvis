import os
import asyncio
import httpx
from dotenv import load_dotenv

load_dotenv(dotenv_path=os.path.join(os.path.dirname(__file__), "../.env"))

PROXY = os.getenv("PROXY", "")
BASE_URL = "https://api.tikhub.dev"


def get_headers():
    return {"Authorization": f"Bearer {os.getenv('TIKHUB_API_KEY')}"}


def get_client(timeout=60):
    kwargs = {"timeout": timeout, "verify": False}
    if PROXY:
        kwargs["proxy"] = PROXY
    return httpx.AsyncClient(**kwargs)


async def _get_with_retry(client, url, headers, params, retries=3):
    for i in range(retries):
        try:
            resp = await client.get(url, headers=headers, params=params)
        except (httpx.ReadTimeout, httpx.ConnectTimeout):
            if i == retries - 1:
                raise
            await asyncio.sleep(2)
            continue
        if resp.status_code != 400 or i == retries - 1:
            return resp
        await asyncio.sleep(1)
    return resp


async def _try_get(url, headers, params, timeout=30):
    """单次请求，超时或 4xx 参数错误都返回 None，交给上层继续降级"""
    try:
        async with get_client(timeout=timeout) as c:
            resp = await c.get(url, headers=headers, params=params)
            if resp.status_code in (400, 401, 402, 404, 422):
                return None
            return resp
    except (httpx.ReadTimeout, httpx.ConnectTimeout, httpx.RemoteProtocolError,
            httpx.ConnectError, httpx.NetworkError):
        return None


def _extract_user_id(user: dict) -> str:
    return user.get("user_id") or user.get("userid") or user.get("id") or ""


def _is_verified_user(user: dict) -> bool:
    return bool(
        user.get("red_official_verified") or
        user.get("show_red_official_verify_icon") or
        user.get("official_verified") or
        user.get("verified") or
        (user.get("red_official_verify_type") or 0) > 0
    )


def _normalize_search_user(item: dict) -> dict:
    user = item.get("user") or item.get("user_info") or item.get("author") or item
    return {
        "user_id": _extract_user_id(user),
        "nickname": user.get("nickname") or user.get("name") or "",
        "desc": user.get("desc") or user.get("description") or user.get("signature") or "",
        "verified": _is_verified_user(user),
        "raw": item,
    }


async def search_notes(keyword: str, page: int = 1, search_id: str = None, session_id: str = None,
                       sort_type: str = "time_descending") -> tuple[list[dict], str, str]:
    headers = get_headers()

    attempts = [
        (
            f"{BASE_URL}/api/v1/xiaohongshu/app_v2/search_notes",
            {
                "keyword": keyword,
                "page": page,
                "sort_type": sort_type,
                **({"search_id": search_id} if search_id else {}),
                **({"search_session_id": session_id} if session_id else {}),
            },
        ),
        (
            f"{BASE_URL}/api/v1/xiaohongshu/app/search_notes",
            {
                "keyword": keyword,
                "page": page,
                "sort_type": sort_type,
                **({"search_id": search_id} if search_id else {}),
                **({"session_id": session_id} if session_id else {}),
            },
        ),
        (
            f"{BASE_URL}/api/v1/xiaohongshu/web_v2/fetch_search_notes",
            {"keywords": keyword, "page": page, "sort_type": sort_type},
        ),
        (
            f"{BASE_URL}/api/v1/xiaohongshu/web/search_notes",
            {"keyword": keyword, "page": page, "sort": sort_type},
        ),
        (
            f"{BASE_URL}/api/v1/xiaohongshu/web/search_notes_v3",
            {"keyword": keyword, "page": page, "sort": sort_type},
        ),
    ]

    attempt_timeouts = [8, 8, 6, 6, 6]
    resp = None
    for (endpoint, params), timeout in zip(attempts, attempt_timeouts):
        resp = await _try_get(endpoint, headers, params, timeout=timeout)
        if resp is not None:
            break

    if resp is None:
        raise RuntimeError("search_notes: all endpoints failed")

    resp.raise_for_status()
    data = resp.json()
    outer = data.get("data", {})

    # App V1: search_id/search_session_id 在 outer 层，items 在 outer.items
    # App V2: searchId/sessionId 在 outer.data 层
    inner = outer.get("data", {}) if isinstance(outer, dict) else {}
    items = inner.get("items", []) or outer.get("items", []) or outer.get("notes", []) or inner.get("notes", [])
    notes = [item["note"] for item in items if isinstance(item, dict) and item.get("model_type") == "note" and "note" in item]
    if not notes:
        notes = [item for item in items if isinstance(item, dict) and (item.get("note_id") or item.get("id"))]

    search_id_out = inner.get("searchId") or outer.get("search_id") or outer.get("searchId") or ""
    session_id_out = inner.get("sessionId") or outer.get("search_session_id") or outer.get("sessionId") or ""
    return notes, search_id_out, session_id_out


async def search_users(keywords: str, page: int = 1, search_id: str = None) -> tuple[list[dict], str]:
    headers = get_headers()

    attempts = [
        (
            f"{BASE_URL}/api/v1/xiaohongshu/app_v2/search_users",
            {"keyword": keywords, "page": page, **({"search_id": search_id} if search_id else {})},
        ),
        (
            f"{BASE_URL}/api/v1/xiaohongshu/web_v2/fetch_search_users",
            {"keywords": keywords, "page": page},
        ),
        (
            f"{BASE_URL}/api/v1/xiaohongshu/web/search_users",
            {"keyword": keywords, "page": page},
        ),
    ]

    resp = None
    for endpoint, params in attempts:
        resp = await _try_get(endpoint, headers, params)
        if resp is not None:
            break

    if resp is None:
        raise RuntimeError(f"search_users: all endpoints failed for {keywords}")

    resp.raise_for_status()
    data = resp.json()
    outer = data.get("data", {})
    inner = outer.get("data", {}) if isinstance(outer, dict) else {}
    items = (
        inner.get("users") or inner.get("user_list") or inner.get("items") or
        outer.get("users") or outer.get("user_list") or outer.get("items") or []
    )
    users = [_normalize_search_user(item) for item in items if isinstance(item, dict)]
    users = [u for u in users if u.get("user_id")]
    next_search_id = inner.get("searchId") or outer.get("search_id") or outer.get("searchId") or ""
    return users, next_search_id


async def get_note_detail(note_id: str = None, share_text: str = None, note_type: str = None) -> dict:
    """获取笔记详情，优先使用 note_id，否则使用 share_text"""
    headers = get_headers()
    params = {}
    if note_id:
        params["note_id"] = note_id
    elif share_text:
        params["share_text"] = share_text
    else:
        raise ValueError("note_id or share_text is required")

    # App V1 优先（detail 接口 v1 稳定）
    resp = await _try_get(f"{BASE_URL}/api/v1/xiaohongshu/app/get_note_info", headers, params)

    # App V2 降级
    if resp is None:
        v2_url = f"{BASE_URL}/api/v1/xiaohongshu/app_v2/get_video_note_detail" if note_type == "video" \
            else f"{BASE_URL}/api/v1/xiaohongshu/app_v2/get_image_note_detail"
        resp = await _try_get(v2_url, headers, params)

    # Web V2 降级（fetch_feed_notes_v2，只需 note_id）
    if resp is None and note_id:
        resp = await _try_get(f"{BASE_URL}/api/v1/xiaohongshu/web_v2/fetch_feed_notes_v2",
                              headers, {"note_id": note_id})
        if resp is not None:
            # web_v2 返回结构：data.note_list[0]，字段在顶层（liked_count 等直接可用）
            d = resp.json().get("data", {})
            note_list = d.get("note_list", [])
            return note_list[0] if note_list else {}

    if resp is None:
        raise RuntimeError(f"get_note_detail: all endpoints failed for {note_id or share_text}")

    resp.raise_for_status()
    data = resp.json()
    d = data.get("data", {})

    # App V1: data.data is list → data.data[0].note_list[0]
    # App V2: data.data is dict → data.data.note_list[0]
    inner = d.get("data") if isinstance(d, dict) else None
    if isinstance(inner, list):
        obj = inner[0] if inner else {}
        note_list = obj.get("note_list", []) if isinstance(obj, dict) else []
        return note_list[0] if note_list else obj
    if isinstance(inner, dict):
        note_list = inner.get("note_list", [])
        return note_list[0] if note_list else inner
    if isinstance(d, list):
        obj = d[0] if d else {}
        note_list = obj.get("note_list", []) if isinstance(obj, dict) else []
        return note_list[0] if note_list else obj
    return d or {}


async def get_note_comments(note_id: str, max_pages: int = 5) -> list[dict]:
    """获取笔记评论，自动翻页，最多 max_pages 页"""
    headers = get_headers()
    all_comments = []

    # App V2 优先，V1 降级（v1 comments 超时）
    cursor = ""
    index = 0
    for _ in range(max_pages):
        params = {"note_id": note_id, "cursor": cursor, "index": index, "sort_strategy": "default"}
        resp = await _try_get(f"{BASE_URL}/api/v1/xiaohongshu/app_v2/get_note_comments", headers, params)
        if resp is None:
            break
        resp.raise_for_status()
        outer = resp.json().get("data", {})
        inner = outer.get("data", {}) if isinstance(outer, dict) else {}
        comments = inner.get("comments", [])
        all_comments.extend(comments)
        if not inner.get("has_more") or not comments:
            return all_comments
        cursor = inner.get("cursor", "")
        index = inner.get("index", index + 1)
        await asyncio.sleep(0.3)

    # App V1 降级
    if not all_comments:
        start = None
        for _ in range(max_pages):
            params = {"note_id": note_id, "sort_strategy": 1}
            if start:
                params["start"] = start
            resp = await _try_get(f"{BASE_URL}/api/v1/xiaohongshu/app/get_note_comments", headers, params)
            if resp is None:
                break
            resp.raise_for_status()
            d = resp.json().get("data", {})
            comments = d.get("comments", [])
            all_comments.extend(comments)
            if not d.get("has_more") or not comments:
                return all_comments
            start = d.get("cursor", "")
            await asyncio.sleep(0.3)

    return all_comments


async def get_note_sub_comments(note_id: str, comment_id: str) -> list[dict]:
    url = f"{BASE_URL}/api/v1/xiaohongshu/app_v2/get_note_sub_comments"
    params = {"note_id": note_id, "comment_id": comment_id, "index": 1}
    all_sub = []
    async with get_client() as client:
        while True:
            resp = await client.get(url, headers=get_headers(), params=params)
            resp.raise_for_status()
            data = resp.json()
            d = data.get("data", {}).get("data", {})
            sub_comments = d.get("comments", [])
            all_sub.extend(sub_comments)
            cursor_obj = d.get("cursor")
            if not cursor_obj or not sub_comments:
                break
            params["cursor"] = cursor_obj.get("cursor", "")
            params["index"] = cursor_obj.get("index", 1)
    return all_sub


async def get_user_posted_notes(user_id: str = None, share_text: str = None, cursor: str = None) -> tuple[list[dict], str]:
    """获取用户笔记列表，优先使用 user_id，否则使用 share_text"""
    headers = get_headers()
    params = {}
    if user_id:
        params["user_id"] = user_id
    elif share_text:
        params["share_text"] = share_text
    else:
        raise ValueError("user_id or share_text is required")

    if cursor:
        params["cursor"] = cursor

    # App V2，接口偶发400，最多重试5次
    resp = None
    for _ in range(5):
        resp = await _try_get(f"{BASE_URL}/api/v1/xiaohongshu/app_v2/get_user_posted_notes", headers, params)
        if resp is not None:
            break
        await asyncio.sleep(1)

    # App V1 降级
    if resp is None:
        resp = await _try_get(f"{BASE_URL}/api/v1/xiaohongshu/app/get_user_notes", headers, params)

    if resp is None:
        raise RuntimeError(f"get_user_posted_notes: all endpoints failed for {user_id or share_text}")

    resp.raise_for_status()
    data = resp.json()
    d = data.get("data", {})

    # App V2: data.data.notes
    # App V1: data.notes
    if isinstance(d, dict):
        if "data" in d and isinstance(d["data"], dict):
            notes = d["data"].get("notes", [])
            next_cursor = notes[-1].get("cursor", "") if notes else ""
        else:
            notes = d.get("notes", [])
            next_cursor = d.get("cursor", "")
        return notes, next_cursor

    return [], ""


async def get_topic_feed(page_id: str, sort: str = "trend", cursor_score: str = None,
                         last_note_id: str = None, last_note_ct: str = None,
                         session_id: str = None, first_load_time: str = None) -> tuple[list[dict], dict]:
    url = f"{BASE_URL}/api/v1/xiaohongshu/app_v2/get_topic_feed"
    params = {"page_id": page_id, "sort": sort, "source": "normal"}
    if cursor_score:
        params["cursor_score"] = cursor_score
    if last_note_id:
        params["last_note_id"] = last_note_id
    if last_note_ct:
        params["last_note_ct"] = last_note_ct
    if session_id:
        params["session_id"] = session_id
    if first_load_time:
        params["first_load_time"] = first_load_time
    async with get_client() as client:
        resp = await client.get(url, headers=get_headers(), params=params)
        resp.raise_for_status()
        data = resp.json()
        items = data.get("data", {}).get("data", {}).get("items", [])
        pagination = {}
        if items:
            last = items[-1]
            pagination = {
                "cursor_score": last.get("cursor_score", ""),
                "last_note_id": last.get("id", ""),
                "last_note_ct": last.get("create_time", ""),
            }
        return items, pagination
