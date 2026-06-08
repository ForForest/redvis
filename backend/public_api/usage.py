import json
import os
import threading
import time
from datetime import datetime, timezone
from hashlib import sha256
from typing import Any

import sys
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from db import supabase

# ── 本地文件降级（Supabase 不可用时兜底） ─────────────────────────────────────
DATA_DIR = os.path.join(os.path.dirname(__file__), "_data")
CACHE_FILE = os.path.join(DATA_DIR, "cache.json")
USAGE_FILE = os.path.join(DATA_DIR, "usage.jsonl")
LOCK = threading.Lock()


def _ensure_data_dir() -> None:
    os.makedirs(DATA_DIR, exist_ok=True)


def _load_local_cache() -> dict[str, Any]:
    _ensure_data_dir()
    if not os.path.exists(CACHE_FILE):
        return {}
    try:
        with open(CACHE_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def _save_local_cache(cache: dict[str, Any]) -> None:
    _ensure_data_dir()
    with open(CACHE_FILE, "w", encoding="utf-8") as f:
        json.dump(cache, f, ensure_ascii=False, indent=2)


def build_cache_key(tool_name: str, payload: dict[str, Any], plan: str) -> str:
    canonical = json.dumps({"tool": tool_name, "plan": plan, "payload": payload}, sort_keys=True, ensure_ascii=False)
    return sha256(canonical.encode("utf-8")).hexdigest()


# ── 缓存 ──────────────────────────────────────────────────────────────────────

def get_cached_response(cache_key: str, ttl_seconds: int) -> dict[str, Any] | None:
    now = int(time.time())

    # 1. Supabase
    try:
        row = supabase.table("api_cache").select("payload,created_at") \
            .eq("cache_key", cache_key).limit(1).execute()
        if row.data:
            item = row.data[0]
            created_at = datetime.fromisoformat(item["created_at"].replace("Z", "+00:00"))
            age = now - int(created_at.timestamp())
            if age <= ttl_seconds:
                return item["payload"]
            supabase.table("api_cache").delete().eq("cache_key", cache_key).execute()
            return None
    except Exception:
        pass

    # 2. 本地降级
    with LOCK:
        cache = _load_local_cache()
        item = cache.get(cache_key)
        if not item:
            return None
        if now - int(item.get("created_at", 0) or 0) > ttl_seconds:
            cache.pop(cache_key, None)
            _save_local_cache(cache)
            return None
        return item.get("payload")


def set_cached_response(cache_key: str, payload: dict[str, Any]) -> None:
    # 1. Supabase
    try:
        supabase.table("api_cache").upsert({
            "cache_key": cache_key,
            "payload": payload,
        }, on_conflict="cache_key").execute()
        return
    except Exception:
        pass

    # 2. 本地降级
    now = int(time.time())
    with LOCK:
        cache = _load_local_cache()
        cache[cache_key] = {"created_at": now, "payload": payload}
        _save_local_cache(cache)


# ── Usage Log ────────────────────────────────────────────────────────────────

def log_usage(entry: dict[str, Any]) -> None:
    normalized = {
        "user_id": entry.get("user_id", ""),
        "key_id": entry.get("key_id", ""),
        "tool": entry.get("tool", ""),
        "request_id": entry.get("request_id", ""),
        "plan": entry.get("plan", ""),
        "sample_size": int(entry.get("sample_size", 0) or 0),
        "comment_note_limit": int(entry.get("comment_note_limit", 0) or 0),
        "pages_limit": int(entry.get("pages_limit", 0) or 0),
        "charged_points": int(entry.get("charged_points", 0) or 0),
        "used_free": bool(entry.get("used_free", False)),
        "cache_hit": bool(entry.get("cache_hit", False)),
        "status": entry.get("status", "ok"),
        "error": entry.get("error", ""),
    }

    # 1. Supabase
    try:
        supabase.table("api_usage").insert(normalized).execute()
        return
    except Exception:
        pass

    # 2. 本地降级
    _ensure_data_dir()
    with LOCK:
        with open(USAGE_FILE, "a", encoding="utf-8") as f:
            f.write(json.dumps(normalized, ensure_ascii=False) + "\n")
