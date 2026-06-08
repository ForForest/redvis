import json
import math
import os
import threading
from copy import deepcopy
from datetime import datetime, timezone
from hashlib import sha256
from typing import Any

import sys
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from db import supabase

# ── 本地文件降级（Supabase 不可用时兜底） ─────────────────────────────────────
DATA_DIR = os.path.join(os.path.dirname(__file__), "_data")
STATE_FILE = os.path.join(DATA_DIR, "billing_state.json")
LOCK = threading.Lock()

DEFAULT_KEY_CONFIGS = [
    {
        "key": "test-free-key",
        "user_id": "free-test-user",
        "plan": "free",
        "credits": 10,
        "free_analyses": 1,
        "label": "Free test key",
    },
    {
        "key": "test-paid-key",
        "user_id": "paid-test-user",
        "plan": "paid",
        "credits": 30,
        "free_analyses": 0,
        "label": "Paid test key",
    },
]


def _ensure_data_dir() -> None:
    os.makedirs(DATA_DIR, exist_ok=True)


def _load_local_state() -> dict[str, Any]:
    _ensure_data_dir()
    if not os.path.exists(STATE_FILE):
        return {"keys": {}, "charges": {}}
    try:
        with open(STATE_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {"keys": {}, "charges": {}}


def _save_local_state(state: dict[str, Any]) -> None:
    _ensure_data_dir()
    with open(STATE_FILE, "w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False, indent=2)


# ── 工具函数 ──────────────────────────────────────────────────────────────────

def _key_configs() -> list[dict[str, Any]]:
    raw = os.getenv("PUBLIC_API_KEYS_JSON", "").strip()
    if not raw:
        return deepcopy(DEFAULT_KEY_CONFIGS)
    try:
        parsed = json.loads(raw)
        if isinstance(parsed, list) and parsed:
            return parsed
    except Exception:
        pass
    return deepcopy(DEFAULT_KEY_CONFIGS)


def _key_id(api_key: str) -> str:
    return sha256(api_key.encode("utf-8")).hexdigest()[:16]


# ── 鉴权 ──────────────────────────────────────────────────────────────────────

def authenticate_api_key(api_key: str) -> dict[str, Any]:
    """
    先查 Supabase api_keys 表；找不到则降级到环境变量 / 默认配置。
    返回 actor dict，包含 key_id / user_id / plan / credits / free_analyses。
    """
    kid = _key_id(api_key)

    # 1. 查 Supabase
    try:
        row = supabase.table("api_keys").select("*").eq("key_id", kid).limit(1).execute()
        if row.data:
            actor = dict(row.data[0])
            actor["key_id"] = kid
            actor["api_key"] = api_key
            bal_row = supabase.table("api_key_balances").select("credits_remaining,free_remaining") \
                .eq("key_id", kid).limit(1).execute()
            if bal_row.data:
                actor["credits"] = bal_row.data[0]["credits_remaining"]
                actor["free_analyses"] = bal_row.data[0]["free_remaining"]
            else:
                actor.setdefault("credits", 0)
                actor.setdefault("free_analyses", 0)
            return actor
    except Exception:
        pass

    # 2. 降级：环境变量 / 默认配置
    for config in _key_configs():
        if config.get("key") != api_key:
            continue
        actor = deepcopy(config)
        actor["key_id"] = kid
        actor["api_key"] = api_key
        # 尝试把 key 写入 Supabase（首次使用自动注册）
        _ensure_key_in_supabase(actor)
        return actor

    raise ValueError("Invalid API key")


def _ensure_key_in_supabase(actor: dict[str, Any]) -> None:
    """首次使用时把 key 写入 api_keys + api_key_balances（幂等）。"""
    kid = actor["key_id"]
    try:
        supabase.table("api_keys").upsert({
            "key_id": kid,
            "user_id": actor.get("user_id", ""),
            "plan": actor.get("plan", "free"),
            "label": actor.get("label", ""),
        }, on_conflict="key_id").execute()
        supabase.table("api_key_balances").upsert({
            "key_id": kid,
            "credits_remaining": int(actor.get("credits", 0) or 0),
            "free_remaining": int(actor.get("free_analyses", 0) or 0),
        }, on_conflict="key_id").execute()
    except Exception:
        pass


# ── 余额查询 ──────────────────────────────────────────────────────────────────

def get_balance(actor: dict[str, Any]) -> dict[str, Any]:
    kid = actor["key_id"]

    # 1. Supabase
    try:
        row = supabase.table("api_key_balances").select("credits_remaining,free_remaining") \
            .eq("key_id", kid).limit(1).execute()
        if row.data:
            return {"credits_remaining": row.data[0]["credits_remaining"],
                    "free_remaining": row.data[0]["free_remaining"]}
        # 行不存在 → 初始化
        initial = {
            "key_id": kid,
            "credits_remaining": int(actor.get("credits", 0) or 0),
            "free_remaining": int(actor.get("free_analyses", 0) or 0),
        }
        supabase.table("api_key_balances").insert(initial).execute()
        return {"credits_remaining": initial["credits_remaining"],
                "free_remaining": initial["free_remaining"]}
    except Exception:
        pass

    # 2. 本地降级
    with LOCK:
        state = _load_local_state()
        slot = state["keys"].get(kid)
        if slot is None:
            slot = {
                "credits_remaining": int(actor.get("credits", 0) or 0),
                "free_remaining": int(actor.get("free_analyses", 0) or 0),
            }
            state["keys"][kid] = slot
            _save_local_state(state)
        return deepcopy(slot)


# ── 计费报价 ──────────────────────────────────────────────────────────────────

def quote_cost(tool_name: str, payload: dict[str, Any]) -> dict[str, Any]:
    sample_size = int(payload.get("sample_size", 0) or 0)
    comment_note_limit = int(payload.get("comment_note_limit", 0) or 0)
    pages_limit = int(payload.get("pages_limit", 0) or 0)
    base_points = {
        "keyword_insight": 3,
        "account_insight": 3,
        "comment_insight": 2,
        "note_preview": 0,
    }.get(tool_name, 0)
    surcharge = 0
    reasons = []

    if tool_name == "keyword_insight":
        if sample_size > 20:
            extra = math.ceil((sample_size - 20) / 10)
            surcharge += extra
            reasons.append(f"large_sample:+{extra}")
        if payload.get("analyze_comments") and comment_note_limit > 5:
            extra = math.ceil((comment_note_limit - 5) / 5)
            surcharge += extra
            reasons.append(f"deep_comments:+{extra}")
    elif tool_name == "account_insight":
        if sample_size > 10:
            extra = math.ceil((sample_size - 10) / 10)
            surcharge += extra
            reasons.append(f"more_posts:+{extra}")
        if pages_limit > 1:
            extra = pages_limit - 1
            surcharge += extra
            reasons.append(f"extra_pages:+{extra}")
    elif tool_name == "comment_insight":
        if comment_note_limit > 5:
            extra = math.ceil((comment_note_limit - 5) / 5)
            surcharge += extra
            reasons.append(f"more_comment_sources:+{extra}")

    return {
        "tool": tool_name,
        "base_points": base_points,
        "surcharge_points": surcharge,
        "total_points": base_points + surcharge,
        "reasons": reasons,
    }


def ensure_sufficient_balance(actor: dict[str, Any], quote: dict[str, Any]) -> dict[str, Any]:
    balance = get_balance(actor)
    if balance.get("free_remaining", 0) > 0:
        return balance
    if balance.get("credits_remaining", 0) < quote.get("total_points", 0):
        raise ValueError(
            f"Insufficient credits: need {quote.get('total_points', 0)}, "
            f"have {balance.get('credits_remaining', 0)}"
        )
    return balance


# ── 扣费（幂等） ──────────────────────────────────────────────────────────────

def charge_request(actor: dict[str, Any], request_id: str, quote: dict[str, Any],
                   *, cache_hit: bool = False) -> dict[str, Any]:
    kid = actor["key_id"]

    # 1. 尝试 Supabase 原子扣费
    try:
        return _charge_supabase(kid, request_id, quote, cache_hit=cache_hit, actor=actor)
    except _IdempotentReturn as e:
        return e.result
    except Exception as e:
        if "Insufficient" in str(e):
            raise
        # Supabase 故障 → 降级本地
        pass

    # 2. 本地降级
    return _charge_local(kid, request_id, quote, cache_hit=cache_hit, actor=actor)


class _IdempotentReturn(Exception):
    def __init__(self, result: dict[str, Any]):
        self.result = result


def _charge_supabase(kid: str, request_id: str, quote: dict[str, Any],
                     *, cache_hit: bool, actor: dict[str, Any]) -> dict[str, Any]:
    # 幂等检查
    existing = supabase.table("api_charges").select("*") \
        .eq("key_id", kid).eq("request_id", request_id).limit(1).execute()
    if existing.data:
        row = existing.data[0]
        bal = get_balance(actor)
        raise _IdempotentReturn({
            "charged_points": row["charged_points"],
            "used_free": row["used_free"],
            "cached": row["cache_hit"],
            "credits_remaining": bal.get("credits_remaining", 0),
            "free_remaining": bal.get("free_remaining", 0),
            "idempotent": True,
        })

    # 缓存命中 → 0 点，只记流水
    if cache_hit:
        supabase.table("api_charges").insert({
            "key_id": kid,
            "request_id": request_id,
            "tool": quote.get("tool", ""),
            "charged_points": 0,
            "used_free": False,
            "cache_hit": True,
            "quote": quote,
        }).execute()
        bal = get_balance(actor)
        return {
            "charged_points": 0,
            "used_free": False,
            "cached": True,
            "credits_remaining": bal.get("credits_remaining", 0),
            "free_remaining": bal.get("free_remaining", 0),
            "idempotent": False,
        }

    # 读余额 → 判断 → 扣减（非原子，但有幂等保护）
    bal_row = supabase.table("api_key_balances").select("credits_remaining,free_remaining") \
        .eq("key_id", kid).limit(1).execute()
    if not bal_row.data:
        raise RuntimeError("Balance row not found")

    row = bal_row.data[0]
    credits_remaining = row["credits_remaining"]
    free_remaining = row["free_remaining"]
    charged_points = int(quote.get("total_points", 0) or 0)
    used_free = False

    if free_remaining > 0:
        new_free = free_remaining - 1
        charged_points = 0
        used_free = True
        supabase.table("api_key_balances").update({
            "free_remaining": new_free,
            "updated_at": datetime.now(timezone.utc).isoformat(),
        }).eq("key_id", kid).execute()
        free_remaining = new_free
    else:
        if credits_remaining < charged_points:
            raise ValueError(
                f"Insufficient credits: need {charged_points}, have {credits_remaining}"
            )
        new_credits = credits_remaining - charged_points
        supabase.table("api_key_balances").update({
            "credits_remaining": new_credits,
            "updated_at": datetime.now(timezone.utc).isoformat(),
        }).eq("key_id", kid).execute()
        credits_remaining = new_credits

    supabase.table("api_charges").insert({
        "key_id": kid,
        "request_id": request_id,
        "tool": quote.get("tool", ""),
        "charged_points": charged_points,
        "used_free": used_free,
        "cache_hit": False,
        "quote": quote,
    }).execute()

    return {
        "charged_points": charged_points,
        "used_free": used_free,
        "cached": False,
        "credits_remaining": credits_remaining,
        "free_remaining": free_remaining,
        "idempotent": False,
    }


def _charge_local(kid: str, request_id: str, quote: dict[str, Any],
                  *, cache_hit: bool, actor: dict[str, Any]) -> dict[str, Any]:
    with LOCK:
        state = _load_local_state()
        slot = state["keys"].setdefault(kid, {
            "credits_remaining": int(actor.get("credits", 0) or 0),
            "free_remaining": int(actor.get("free_analyses", 0) or 0),
        })
        charge_key = f"{kid}:{request_id}"
        existing = state["charges"].get(charge_key)
        if existing is not None:
            return {
                "charged_points": existing.get("charged_points", 0),
                "used_free": existing.get("used_free", False),
                "cached": cache_hit,
                "credits_remaining": slot.get("credits_remaining", 0),
                "free_remaining": slot.get("free_remaining", 0),
                "idempotent": True,
            }

        if cache_hit:
            state["charges"][charge_key] = {"charged_points": 0, "used_free": False, "cached": True}
            _save_local_state(state)
            return {
                "charged_points": 0, "used_free": False, "cached": True,
                "credits_remaining": slot.get("credits_remaining", 0),
                "free_remaining": slot.get("free_remaining", 0),
                "idempotent": False,
            }

        charged_points = int(quote.get("total_points", 0) or 0)
        used_free = False
        if slot.get("free_remaining", 0) > 0:
            slot["free_remaining"] -= 1
            charged_points = 0
            used_free = True
        else:
            if slot.get("credits_remaining", 0) < charged_points:
                raise ValueError(
                    f"Insufficient credits: need {charged_points}, have {slot.get('credits_remaining', 0)}"
                )
            slot["credits_remaining"] -= charged_points

        state["charges"][charge_key] = {
            "charged_points": charged_points, "used_free": used_free,
            "cached": False, "quote": quote,
        }
        _save_local_state(state)
        return {
            "charged_points": charged_points,
            "used_free": used_free,
            "cached": False,
            "credits_remaining": slot.get("credits_remaining", 0),
            "free_remaining": slot.get("free_remaining", 0),
            "idempotent": False,
        }
