#!/usr/bin/env python3
# ABOUTME: Read the comment history of a Taiga story, issue or epic by project ref.
# ABOUTME: Print matching comments oldest first, as text or JSON, with their count.
import argparse
import json
import sys
from collections.abc import Callable, Sequence
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "lib"))

from taiga_client import TaigaClient, TaigaError, TaigaHttpError  # noqa: E402

# by_ref uses the plural resource while history takes a singular type.
ENDPOINTS = {
    "story": ("userstories", "userstory"),
    "issue": ("issues", "issue"),
    "epic": ("epics", "epic"),
}


def read_comments(client: TaigaClient, args: argparse.Namespace) -> list[dict[str, str]]:
    collection, kind = ENDPOINTS[args.type]
    item = client.get(f"/api/v1/{collection}/by_ref", ref=args.ref, project=args.project_id)
    if not isinstance(item, dict) or not isinstance(item.get("id"), int):
        raise TaigaError("Missing Taiga item id")

    history = client.list_all(f"/api/v1/history/{kind}/{item['id']}", type="comment")
    comments = []
    for entry in history:
        text = entry.get("comment")
        if entry.get("delete_comment_date") or not text or not text.strip():
            continue
        user = entry.get("user") or {}
        username = user.get("username") or ""
        if args.author is not None and username != args.author:
            continue
        if args.grep is not None and args.grep not in text:
            continue
        comments.append({
            "id": entry["id"],
            "author_username": username,
            "author_name": user.get("name") or "",
            "created": entry["created_at"],
            "text": text,
        })

    return sorted(comments, key=lambda row: datetime.fromisoformat(row["created"].replace("Z", "+00:00")))


def main(argv: Sequence[str], client_factory: Callable[[], TaigaClient] = TaigaClient.from_env) -> int:
    parser = argparse.ArgumentParser(description="List Taiga comments oldest first.")
    parser.add_argument("ref", type=int)
    parser.add_argument("--type", choices=ENDPOINTS, required=True)
    parser.add_argument("--project-id", type=int, default=39)
    parser.add_argument("--grep", metavar="TEXT", help="Case-sensitive substring of the comment")
    parser.add_argument("--author", metavar="USERNAME", help="Exact Taiga username")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    try:
        comments = read_comments(client_factory(), args)
    except TaigaHttpError as exc:
        print(f"ERROR: Taiga returned HTTP {exc.status} reading {args.type} #{args.ref}", file=sys.stderr)
        return 1
    except (TaigaError, OSError, ValueError, KeyError, TypeError, AttributeError):
        print(f"ERROR: Could not read {args.type} #{args.ref}. Check the Taiga environment and response.", file=sys.stderr)
        return 1

    if args.json:
        print(json.dumps({"ref": args.ref, "type": args.type, "count": len(comments), "comments": comments}))
    else:
        for row in comments:
            print(f"{row['created']}  {row['author_name']} (@{row['author_username']})")
            print(row["text"], end="\n\n")
        print(f"count: {len(comments)}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
