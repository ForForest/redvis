"""
生成新的 public API key 并写入 Supabase。

用法：
  python create_api_key.py --user-id acme --plan paid --credits 100 --free 0 --label "Acme prod"
  python create_api_key.py --user-id demo --plan free --credits 10 --free 1
  python create_api_key.py --user-id custom --key "rvk_custom_xxx" --plan paid --credits 50
"""
import argparse
import hashlib
import json
import secrets
import sys

from db import ensure_api_key, ensure_api_balance, supabase


def compute_key_id(api_key: str) -> str:
    return hashlib.sha256(api_key.encode("utf-8")).hexdigest()[:16]


def generate_api_key() -> str:
    return f"rvk_{secrets.token_urlsafe(24)}"


def key_exists(key_id: str) -> bool:
    result = supabase.table("api_keys").select("key_id").eq("key_id", key_id).limit(1).execute()
    return bool(result.data)


def main() -> int:
    parser = argparse.ArgumentParser(description="Create a new Redvis public API key")
    parser.add_argument("--user-id", required=True, help="Owner user id")
    parser.add_argument("--plan", default="free", help="Plan name, e.g. free / paid")
    parser.add_argument("--credits", type=int, default=0, help="Initial credits_remaining")
    parser.add_argument("--free", type=int, default=0, help="Initial free_remaining")
    parser.add_argument("--label", default="", help="Human-readable label")
    parser.add_argument("--key", default="", help="Optional custom API key string")
    parser.add_argument("--json", action="store_true", help="Print result as JSON")
    args = parser.parse_args()

    api_key = args.key.strip() or generate_api_key()
    key_id = compute_key_id(api_key)

    if key_exists(key_id):
        print(f"Error: key_id already exists: {key_id}", file=sys.stderr)
        return 1

    ensure_api_key(
        key_id=key_id,
        user_id=args.user_id,
        plan=args.plan,
        label=args.label,
    )
    ensure_api_balance(
        key_id=key_id,
        credits_remaining=args.credits,
        free_remaining=args.free,
    )

    payload = {
        "api_key": api_key,
        "key_id": key_id,
        "user_id": args.user_id,
        "plan": args.plan,
        "credits_remaining": args.credits,
        "free_remaining": args.free,
        "label": args.label,
    }

    if args.json:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        print("Created API key")
        print(f"api_key: {api_key}")
        print(f"key_id: {key_id}")
        print(f"user_id: {args.user_id}")
        print(f"plan: {args.plan}")
        print(f"credits_remaining: {args.credits}")
        print(f"free_remaining: {args.free}")
        if args.label:
            print(f"label: {args.label}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
