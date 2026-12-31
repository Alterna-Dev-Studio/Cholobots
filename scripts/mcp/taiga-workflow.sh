#!/usr/bin/env bash
# ABOUTME: Starts the pinned pytaiga-mcp workflow server for Codex from the environment only.
# ABOUTME: Refuses missing credentials so the server never falls back to its own checkout's .env.
set -euo pipefail

# pytaiga-mcp's src/config.py calls load_dotenv() on its own checkout without override, so an
# empty or unset variable would be filled silently from that file (another account or instance).
missing=()
for name in TAIGA_API_URL TAIGA_USERNAME TAIGA_PASSWORD; do
    if [ -z "${!name:-}" ]; then
        missing+=("$name")
    fi
done
if [ "${#missing[@]}" -gt 0 ]; then
    echo "taiga-workflow.sh: missing ${missing[*]}: load the project environment (direnv allow, see scripts/README.md Credentials)" >&2
    exit 1
fi

HOME_DIR="${PYTAIGA_MCP_HOME:-$HOME/work/utils/pytaiga-mcp}"
if [ ! -x "$HOME_DIR/.venv/bin/python" ] || [ ! -f "$HOME_DIR/src/server_workflow.py" ]; then
    echo "taiga-workflow.sh: no workflow server at $HOME_DIR: run tools/pytaiga-mcp/install.sh" >&2
    exit 1
fi

# install.sh writes .installed last, holding the pinned commit. In the devcontainer install.sh
# always does the install, so the marker must match. On the host the clone may predate install.sh
# (set up by hand or by jon-dev-env), so a missing marker is accepted; a present but different
# one is a stale or failed install.sh run and must not be launched.
EXPECTED_MARKER="$("$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/../../tools/pytaiga-mcp/install.sh" --print-marker)"
if [ -f "$HOME_DIR/.installed" ]; then
    ACTUAL_MARKER="$(cat "$HOME_DIR/.installed")"
elif [ "${CHOLOBOTS_DEVCONTAINER:-}" = "1" ]; then
    ACTUAL_MARKER=""
else
    ACTUAL_MARKER="$EXPECTED_MARKER"
fi
if [ "$ACTUAL_MARKER" != "$EXPECTED_MARKER" ]; then
    echo "taiga-workflow.sh: $HOME_DIR is not a complete pinned install (.installed marker missing or different): run tools/pytaiga-mcp/install.sh" >&2
    exit 1
fi

if [ "${1:-}" = "--check" ]; then
    echo "ok: workflow server at $HOME_DIR"
    exit 0
fi

export TAIGA_TRANSPORT=stdio
cd "$HOME_DIR"
exec "$HOME_DIR/.venv/bin/python" "$HOME_DIR/src/server_workflow.py"
