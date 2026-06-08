import json
from typing import Any

from .billing import authenticate_api_key
from .policy import serialize_public_result
from .service import run_keyword_insight, run_account_insight, run_comment_insight


TOOLS = [
    {
        "name": "xhs_keyword_insight",
        "description": "Analyze a Xiaohongshu keyword and return productized content insights, patterns, and limited evidence.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "keyword": {"type": "string"},
                "sample_size": {"type": "integer", "minimum": 1, "maximum": 100},
                "analyze_comments": {"type": "boolean"},
                "comment_note_limit": {"type": "integer", "minimum": 1, "maximum": 30},
                "include_note_id": {"type": "boolean"},
                "include_note_link": {"type": "boolean"}
            },
            "required": ["keyword"]
        }
    },
    {
        "name": "xhs_account_insight",
        "description": "Analyze a Xiaohongshu account by user_id and return posting structure, hot themes, and reusable content patterns.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "user_id": {"type": "string"},
                "sample_size": {"type": "integer", "minimum": 1, "maximum": 100},
                "pages_limit": {"type": "integer", "minimum": 1, "maximum": 5},
                "include_note_id": {"type": "boolean"},
                "include_note_link": {"type": "boolean"}
            },
            "required": ["user_id"]
        }
    },
    {
        "name": "xhs_comment_insight",
        "description": "Analyze Xiaohongshu comments for a keyword and return user demand, pain points, sentiment themes, and limited quote evidence.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "keyword": {"type": "string"},
                "sample_size": {"type": "integer", "minimum": 1, "maximum": 100},
                "comment_note_limit": {"type": "integer", "minimum": 1, "maximum": 30},
                "include_note_id": {"type": "boolean"},
                "include_note_link": {"type": "boolean"}
            },
            "required": ["keyword"]
        }
    },
    {
        "name": "xhs_note_preview",
        "description": "Return a limited preview of sample notes already included in other insight flows, not a raw export API.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "keyword": {"type": "string"},
                "sample_size": {"type": "integer", "minimum": 1, "maximum": 10}
            },
            "required": ["keyword"]
        }
    },
]



def _send_json(handler, status: int, payload: dict[str, Any]) -> None:
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    handler.send_response(status)
    handler.send_header("Content-Type", "application/json; charset=utf-8")
    handler.send_header("Access-Control-Allow-Origin", "*")
    handler.send_header("Access-Control-Allow-Headers", "Content-Type, Authorization, X-API-Key, X-Idempotency-Key")
    handler.send_header("Access-Control-Allow-Methods", "POST, OPTIONS")
    handler.send_header("Content-Length", str(len(body)))
    handler.end_headers()
    handler.wfile.write(body)



def _extract_api_key(handler) -> str:
    auth = handler.headers.get("Authorization", "")
    if auth.lower().startswith("bearer "):
        return auth.split(" ", 1)[1].strip()
    return handler.headers.get("X-API-Key", "").strip()



def _mcp_result(result: dict[str, Any]) -> dict[str, Any]:
    return {"content": [{"type": "text", "text": json.dumps(result, ensure_ascii=False)}]}



def handle_mcp_request(handler, method: str, body: dict[str, Any]) -> bool:
    if method == "OPTIONS":
        _send_json(handler, 204, {})
        return True
    if method != "POST":
        _send_json(handler, 405, {"jsonrpc": "2.0", "id": body.get("id"), "error": {"code": -32601, "message": "Method not allowed"}})
        return True

    request_id = body.get("id")
    rpc_method = body.get("method")
    params = body.get("params", {}) or {}

    try:
        actor = authenticate_api_key(_extract_api_key(handler))
    except Exception as e:
        _send_json(handler, 401, {"jsonrpc": "2.0", "id": request_id, "error": {"code": -32001, "message": str(e)}})
        return True

    if rpc_method == "initialize":
        _send_json(handler, 200, {
            "jsonrpc": "2.0",
            "id": request_id,
            "result": {
                "protocolVersion": "2025-03-26",
                "serverInfo": {"name": "redvis-xhs-insight", "version": "0.1.0"},
                "capabilities": {"tools": {}}
            }
        })
        return True

    if rpc_method == "tools/list":
        _send_json(handler, 200, {"jsonrpc": "2.0", "id": request_id, "result": {"tools": TOOLS}})
        return True

    if rpc_method != "tools/call":
        _send_json(handler, 200, {"jsonrpc": "2.0", "id": request_id, "error": {"code": -32601, "message": f"Unsupported method: {rpc_method}"}})
        return True

    name = params.get("name", "")
    arguments = params.get("arguments", {}) or {}
    include_note_id = bool(arguments.get("include_note_id", False))
    include_note_link = bool(arguments.get("include_note_link", False))
    plan = actor.get("plan", "free")

    try:
        if name == "xhs_keyword_insight":
            raw = __import__("asyncio").run(run_keyword_insight(
                arguments.get("keyword", ""),
                sample_size=int(arguments.get("sample_size", 10) or 10),
                analyze_comments=bool(arguments.get("analyze_comments", False)),
                comment_note_limit=int(arguments.get("comment_note_limit", 3) or 3),
                plan=plan,
            ))
            result = serialize_public_result("keyword_insight", raw, include_note_id=include_note_id, include_note_link=include_note_link)
        elif name == "xhs_account_insight":
            raw = __import__("asyncio").run(run_account_insight(
                arguments.get("user_id", ""),
                sample_size=int(arguments.get("sample_size", 10) or 10),
                pages_limit=int(arguments.get("pages_limit", 1) or 1),
                plan=plan,
            ))
            result = serialize_public_result("account_insight", raw, include_note_id=include_note_id, include_note_link=include_note_link)
        elif name == "xhs_comment_insight":
            raw = __import__("asyncio").run(run_comment_insight(
                arguments.get("keyword", ""),
                sample_size=int(arguments.get("sample_size", 10) or 10),
                comment_note_limit=int(arguments.get("comment_note_limit", 3) or 3),
                plan=plan,
            ))
            result = serialize_public_result("comment_insight", raw, include_note_id=include_note_id, include_note_link=include_note_link)
        elif name == "xhs_note_preview":
            raw = __import__("asyncio").run(run_keyword_insight(
                arguments.get("keyword", ""),
                sample_size=min(int(arguments.get("sample_size", 5) or 5), 10),
                analyze_comments=False,
                plan=plan,
            ))
            result = {
                "type": "note_preview",
                "notes": raw.get("note_stats", {}).get("all_notes", [])[:10],
            }
            result = serialize_public_result("note_preview", result, include_note_id=True, include_note_link=True)
        else:
            raise ValueError(f"Unknown tool: {name}")

        _send_json(handler, 200, {"jsonrpc": "2.0", "id": request_id, "result": _mcp_result(result)})
    except Exception as e:
        _send_json(handler, 200, {"jsonrpc": "2.0", "id": request_id, "error": {"code": -32000, "message": str(e)}})
    return True
