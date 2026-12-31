#!/usr/bin/env python3
"""Send a product-planning report through the dev team's Discord webhook."""

import argparse
import json
import os
import sys
import urllib.error
import urllib.request
from collections.abc import Callable, Iterator, Sequence
from pathlib import Path

CONTENT_LIMIT = 2000
Transport = Callable[[str, str, dict[str, str], bytes], tuple[int, object]]


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """A redirect is a failed webhook delivery, even if the target returns 200."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def urllib_transport(method: str, url: str, headers: dict[str, str], body: bytes) -> tuple[int, None]:
    request = urllib.request.Request(url, data=body, method=method, headers=headers)
    try:
        with urllib.request.build_opener(_NoRedirect).open(request, timeout=30) as response:
            return response.status, None
    except urllib.error.HTTPError as error:
        error.close()
        return error.code, None


def chunks(text: str) -> Iterator[str]:
    """Prefer complete lines, hard-splitting only when no line fits."""
    start = 0
    while start < len(text):
        end = start + CONTENT_LIMIT
        if end < len(text):
            newline = text.rfind("\n", start + 1, end)
            if newline != -1:
                end = newline + 1
        chunk = text[start:end]
        if chunk.strip():  # Discord rejects whitespace-only messages.
            yield chunk
        start = end


def main(argv: Sequence[str], transport: Transport = urllib_transport) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--message-file", required=True, type=Path)
    args = parser.parse_args(argv)
    url = os.environ.get("DEV_DISCORD_WEBHOOK_URL", "").strip()
    if not url:
        print("DEV_DISCORD_WEBHOOK_URL is not set; paste the message yourself", file=sys.stderr)
        return 2

    try:
        text = args.message_file.read_text(encoding="utf-8")
    except (OSError, UnicodeError):
        print("ERROR: cannot read the message file as UTF-8", file=sys.stderr)
        return 1
    if not text.strip():
        print("ERROR: the message file is empty", file=sys.stderr)
        return 1

    for chunk in chunks(text):
        body = json.dumps({"content": chunk, "allowed_mentions": {"parse": []}}).encode()
        try:
            status, _ = transport("POST", url, {"Content-Type": "application/json"}, body)
        except Exception:
            # Exceptions and response bodies can include the secret webhook URL.
            print("ERROR: webhook request failed", file=sys.stderr)
            return 1
        if not 200 <= status < 300:
            print(f"ERROR: webhook returned HTTP {status}", file=sys.stderr)
            return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
