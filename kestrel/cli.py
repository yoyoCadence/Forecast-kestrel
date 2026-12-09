import argparse
import json
import os
from pathlib import Path

import httpx


def main():
    parser = argparse.ArgumentParser(description="Read or write to a Forecast Kestrel service")
    parser.add_argument("method", choices=["GET", "POST", "PUT"])
    parser.add_argument("path", help="An API path starting with /v1/")
    parser.add_argument("--json-file", type=Path)
    args = parser.parse_args()
    if not args.path.startswith("/v1/"):
        parser.error("Use an API path starting with /v1/")
    token = os.environ.get("KESTREL_API_TOKEN")
    if not token:
        parser.error("Set KESTREL_API_TOKEN")
    base_url = os.environ.get("KESTREL_API_URL", "http://127.0.0.1:8000")
    data = json.loads(args.json_file.read_text()) if args.json_file else None
    try:
        response = httpx.request(
            args.method,
            base_url.rstrip("/") + args.path,
            headers={"Authorization": f"Bearer {token}"},
            json=data,
            timeout=180,
        )
    except httpx.RequestError as err:
        parser.exit(1, f"{err}\n")
    if not response.is_success:
        parser.exit(1, f"{response.status_code} {response.text}\n")
    print(json.dumps(response.json(), indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
