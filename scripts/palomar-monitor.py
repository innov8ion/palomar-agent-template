#!/usr/bin/env python3
"""Read-only Palomar submission status & review monitor (NEVER registers).

Calls documented Palomar routes:
  GET /api/submission
  GET /api/review

Authenticated by the bearer token alone (either bare token, a browser status link
`https://submit.palomar-registry.org/s#<token>`, or saved in `.palomar/token`).
"""
import argparse
import json
import pathlib
import sys
import urllib.error
import urllib.request

BASE = "https://submit.palomar-registry.org"


def fetch_json(url: str, token: str) -> dict:
    req = urllib.request.Request(
        url,
        headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/json",
            "User-Agent": "palomar-agent-template/1.0",
        },
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read().decode("utf-8"))


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--token", default="", help="token, or the status link (.../s#<token>)")
    parser.add_argument("--review", action="store_true", help="Also fetch private review details")
    args = parser.parse_args()

    root = pathlib.Path(__file__).resolve().parents[1]
    token_file = root / ".palomar" / "token"
    token = args.token.strip()

    if not token and token_file.is_file():
        saved = json.loads(token_file.read_text(encoding="utf-8"))
        token = str(saved.get("access_token", "")).strip()

    token = token.rsplit("#", 1)[-1].strip()
    if not token:
        print("error: provide --token (<token> or .../s#<token>), or save access_token in .palomar/token", file=sys.stderr)
        return 2

    try:
        status = fetch_json(f"{BASE}/api/submission", token)
        print("=== Palomar Submission Status ===")
        print(json.dumps(status, indent=2))
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        print(f"HTTP {exc.code}: {body}", file=sys.stderr)
        return 1

    if args.review:
        try:
            review = fetch_json(f"{BASE}/api/review", token)
            print("\n=== Palomar Review (Private) ===")
            print(json.dumps(review, indent=2))
        except urllib.error.HTTPError as exc:
            if exc.code == 404:
                print("\n=== Palomar Review (Private) ===")
                print("no review yet")
            else:
                body = exc.read().decode("utf-8", errors="replace")
                print(f"HTTP {exc.code}: {body}", file=sys.stderr)
                return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
