import json
import traceback
from typing import Any

from .billing import authenticate_api_key, quote_cost, ensure_sufficient_balance, charge_request, get_balance
from .policy import serialize_public_result
from .service import (
    CACHE_TTL_SECONDS,
    run_keyword_insight,
    run_account_insight,
    run_comment_insight,
)
from .usage import build_cache_key, get_cached_response, set_cached_response, log_usage
from .mcp_server import handle_mcp_request


PUBLIC_ROUTES = {
    "/public/keyword-insight": "keyword_insight",
    "/public/account-insight": "account_insight",
    "/public/comment-insight": "comment_insight",
    "/public/balance": "balance",
    "/mcp": "mcp",
}



def _send_json(handler, status: int, payload: dict[str, Any]) -> None:
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    handler.send_response(status)
    handler.send_header("Content-Type", "application/json; charset=utf-8")
    handler.send_header("Access-Control-Allow-Origin", "*")
    handler.send_header("Access-Control-Allow-Headers", "Content-Type, Authorization, X-API-Key, X-Idempotency-Key")
    handler.send_header("Access-Control-Allow-Methods", "POST, GET, OPTIONS")
    handler.send_header("Content-Length", str(len(body)))
    handler.end_headers()
    handler.wfile.write(body)



def send_options(handler) -> None:
    handler.send_response(204)
    handler.send_header("Access-Control-Allow-Origin", "*")
    handler.send_header("Access-Control-Allow-Headers", "Content-Type, Authorization, X-API-Key, X-Idempotency-Key")
    handler.send_header("Access-Control-Allow-Methods", "POST, GET, OPTIONS")
    handler.end_headers()



def _extract_api_key(handler) -> str:
    auth = handler.headers.get("Authorization", "")
    if auth.lower().startswith("bearer "):
        return auth.split(" ", 1)[1].strip()
    return handler.headers.get("X-API-Key", "").strip()



def _request_id(handler, body: dict[str, Any]) -> str:
    return (
        handler.headers.get("X-Idempotency-Key", "").strip()
        or str(body.get("request_id", "")).strip()
        or "default-request"
    )



def _bool(value: Any, default: bool = False) -> bool:
    if isinstance(value, bool):
        return value
    if value is None:
        return default
    return str(value).lower() in ("1", "true", "yes", "on")



def _parse_public_payload(tool_name: str, body: dict[str, Any], actor: dict[str, Any]) -> dict[str, Any]:
    include_note_id = _bool(body.get("include_note_id"), default=False)
    include_note_link = _bool(body.get("include_note_link"), default=False)
    base = {
        "plan": actor.get("plan", "free"),
        "include_note_id": include_note_id,
        "include_note_link": include_note_link,
    }
    if tool_name == "keyword_insight":
        base.update({
            "keyword": str(body.get("keyword", "")).strip(),
            "sample_size": int(body.get("sample_size", 10) or 10),
            "analyze_comments": _bool(body.get("analyze_comments"), default=False),
            "comment_note_limit": int(body.get("comment_note_limit", 3) or 3),
            "comment_pages": int(body.get("comment_pages", 1) or 1),
        })
    elif tool_name == "account_insight":
        base.update({
            "user_id": str(body.get("user_id", body.get("account_url", ""))).strip(),
            "sample_size": int(body.get("sample_size", 10) or 10),
            "pages_limit": int(body.get("pages_limit", 1) or 1),
        })
    elif tool_name == "comment_insight":
        base.update({
            "keyword": str(body.get("keyword", "")).strip(),
            "sample_size": int(body.get("sample_size", 10) or 10),
            "comment_note_limit": int(body.get("comment_note_limit", 3) or 3),
            "comment_pages": int(body.get("comment_pages", 1) or 1),
        })
    return base



def _validate_payload(tool_name: str, payload: dict[str, Any]) -> None:
    if tool_name in ("keyword_insight", "comment_insight") and not payload.get("keyword"):
        raise ValueError("keyword is required")
    if tool_name == "account_insight" and not payload.get("user_id"):
        raise ValueError("user_id or account_url is required")



def _usage_entry(actor: dict[str, Any], tool_name: str, request_id: str, payload: dict[str, Any],
                 quote: dict[str, Any], charge: dict[str, Any], cache_hit: bool,
                 status: str, error: str = "") -> dict[str, Any]:
    return {
        "user_id": actor.get("user_id", ""),
        "key_id": actor.get("key_id", ""),
        "tool": tool_name,
        "request_id": request_id,
        "plan": actor.get("plan", "free"),
        "sample_size": payload.get("sample_size", 0),
        "comment_note_limit": payload.get("comment_note_limit", 0),
        "pages_limit": payload.get("pages_limit", 0),
        "charged_points": charge.get("charged_points", 0),
        "used_free": charge.get("used_free", False),
        "cache_hit": cache_hit,
        "status": status,
        "error": error,
    }



def handle_public_request(handler, method: str, path: str, body: dict[str, Any] | None = None) -> bool:
    if path not in PUBLIC_ROUTES:
        return False

    if method == "OPTIONS":
        send_options(handler)
        return True

    body = body or {}

    if path == "/mcp":
        return handle_mcp_request(handler, method, body)

    if path == "/public/balance":
        try:
            actor = authenticate_api_key(_extract_api_key(handler))
            balance = get_balance(actor)
            _send_json(handler, 200, {"ok": True, "balance": balance, "plan": actor.get("plan")})
        except Exception as e:
            _send_json(handler, 401, {"ok": False, "error": str(e)})
        return True

    if method not in ("POST", "GET"):
        _send_json(handler, 405, {"ok": False, "error": "Method not allowed"})
        return True

    tool_name = PUBLIC_ROUTES[path]
    cache_hit = False
    charge = {"charged_points": 0, "used_free": False}

    try:
        actor = authenticate_api_key(_extract_api_key(handler))
        payload = _parse_public_payload(tool_name, body, actor)
        _validate_payload(tool_name, payload)
        quote = quote_cost(tool_name, payload)
        ensure_sufficient_balance(actor, quote)
        request_id = _request_id(handler, body)
        cache_key = build_cache_key(tool_name, payload, actor.get("plan", "free"))
        cached = get_cached_response(cache_key, CACHE_TTL_SECONDS)
        if cached is not None:
            cache_hit = True
            charge = charge_request(actor, request_id, quote, cache_hit=True)
            result = cached
        else:
            if tool_name == "keyword_insight":
                raw = asyncio.run(run_keyword_insight(
                    payload["keyword"],
                    sample_size=payload["sample_size"],
                    analyze_comments=payload["analyze_comments"],
                    comment_note_limit=payload["comment_note_limit"],
                    comment_pages=payload["comment_pages"],
                    plan=payload["plan"],
                ))
            elif tool_name == "account_insight":
                raw = asyncio.run(run_account_insight(
                    payload["user_id"],
                    sample_size=payload["sample_size"],
                    pages_limit=payload["pages_limit"],
                    plan=payload["plan"],
                ))
            else:
                raw = asyncio.run(run_comment_insight(
                    payload["keyword"],
                    sample_size=payload["sample_size"],
                    comment_note_limit=payload["comment_note_limit"],
                    comment_pages=payload["comment_pages"],
                    plan=payload["plan"],
                ))
            result = serialize_public_result(
                tool_name,
                raw,
                include_note_id=payload.get("include_note_id", False),
                include_note_link=payload.get("include_note_link", False),
            )
            set_cached_response(cache_key, result)
            charge = charge_request(actor, request_id, quote, cache_hit=False)

        log_usage(_usage_entry(actor, tool_name, request_id, payload, quote, charge, cache_hit, "ok"))
        _send_json(handler, 200, {
            "ok": True,
            "tool": tool_name,
            "plan": actor.get("plan"),
            "billing": {
                **quote,
                **charge,
            },
            "result": result,
        })
    except ValueError as e:
        log_usage({"tool": tool_name, "status": "error", "error": str(e)})
        _send_json(handler, 400 if "required" in str(e).lower() or "credits" in str(e).lower() else 401, {
            "ok": False,
            "error": str(e),
        })
    except Exception as e:
        traceback.print_exc()
        log_usage({"tool": tool_name, "status": "error", "error": str(e)})
        _send_json(handler, 500, {"ok": False, "error": str(e)})
    return True
