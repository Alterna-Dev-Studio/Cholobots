#!/usr/bin/env python3
# ABOUTME: Verify a product manager's Taiga identity in their own terminal.
# ABOUTME: Save the private JSON file used by the workflow MCP login tool.
import argparse
import getpass
import json
import os
import re
import sys
import tempfile
import warnings
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "lib"))

from taiga_client import TaigaClient, TaigaError  # noqa: E402

DEFAULT_API_URL = "https://backlog.growthgarage.org"
DEFAULT_PATH = "~/.config/cholobots/taiga-pm.json"


def save(path: Path, username: str, password: str, force: bool) -> None:
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    # Publish a complete 0600 file. Truncating in place would follow links
    # and retain the old permissions, even if they allow other readers.
    fd, temp = tempfile.mkstemp(dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            json.dump({"username": username, "password": password}, stream)
        if force:
            os.replace(temp, path)
        else:
            os.link(temp, path)
    finally:
        Path(temp).unlink(missing_ok=True)


def main(
    argv=None, prompt=input, secret=getpass.getpass, client_factory=TaigaClient
) -> int:
    parser = argparse.ArgumentParser(
        description="Save your Taiga credentials for product planning. Run in a real terminal. "
        "Claude Code's ! prefix cannot handle the interactive password prompt."
    )
    parser.add_argument(
        "--path",
        default=os.getenv("CHOLOBOTS_TAIGA_PM_CREDENTIALS") or DEFAULT_PATH,
        help=f"Defaults to $CHOLOBOTS_TAIGA_PM_CREDENTIALS or {DEFAULT_PATH}",
    )
    parser.add_argument(
        "--force", action="store_true", help="Replace an existing credentials file"
    )
    parser.add_argument(
        "--api-url",
        help=f"Explicitly choose a trusted HTTPS origin (default {DEFAULT_API_URL})",
    )
    args = parser.parse_args(argv)
    url = (
        args.api_url
        if args.api_url is not None
        else os.getenv("TAIGA_API_URL") or DEFAULT_API_URL
    ).rstrip("/")
    if not re.fullmatch(r"https://[A-Za-z0-9.-]+(?::[0-9]+)?", url):
        print(
            "ERROR: Use an HTTPS Taiga origin without a path or user information.",
            file=sys.stderr,
        )
        return 1
    if args.api_url is None and url != DEFAULT_API_URL:
        print(
            f"ERROR: TAIGA_API_URL points to {url}. Use --api-url explicitly if you trust it.",
            file=sys.stderr,
        )
        return 1

    try:
        path = Path(args.path).expanduser()
    except RuntimeError:
        print("ERROR: Could not resolve the credentials path.", file=sys.stderr)
        return 1
    try:
        if not args.force and path.exists():
            raise FileExistsError
        username = prompt(f"Taiga username for {url}: ").strip()
        with warnings.catch_warnings():
            # Stop before getpass can fall back to visible keyboard input.
            warnings.simplefilter("error", getpass.GetPassWarning)
            password = secret("Taiga password: ")
        if not username or not password:
            print("ERROR: Both username and password are required.", file=sys.stderr)
            return 1
        client = client_factory(url, username, password)
        profile = client.get("/api/v1/users/me")
        account = profile.get("username") if isinstance(profile, dict) else None
        if not isinstance(account, str) or not account.strip():
            raise TaigaError("Missing Taiga account")
        if account.casefold() == "slave1-codex":
            print(
                "ERROR: Use your personal Taiga account instead of the agent account.",
                file=sys.stderr,
            )
            return 1
        save(path, username, password, args.force)
    except FileExistsError:
        print(
            "ERROR: Credentials file exists. Use --force to replace it.",
            file=sys.stderr,
        )
        return 1
    except (EOFError, KeyboardInterrupt, getpass.GetPassWarning):
        print(
            "ERROR: Enter your credentials in an interactive terminal.", file=sys.stderr
        )
        return 1
    except (TaigaError, ValueError):
        print("ERROR: Could not verify your Taiga login.", file=sys.stderr)
        return 1
    except OSError:
        print(
            "ERROR: Check that curl is installed and the credentials path is writable.",
            file=sys.stderr,
        )
        return 1
    print(
        f"Saved credentials for {account} ({profile.get('full_name') or account}) to {path}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
