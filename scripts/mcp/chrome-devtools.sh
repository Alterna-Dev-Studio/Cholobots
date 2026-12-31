#!/usr/bin/env bash
# ABOUTME: Starts the Chrome DevTools MCP server for Codex, using the image's binary in the devcontainer
# ABOUTME: and the pinned npx version on the host; the flags match the .mcp.json prepare-clone.sh writes.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"

# Keep identical to the chrome-devtools args in scripts/devcontainer/prepare-clone.sh, minus
# --executablePath (tests/scripts/test_codex_mcp_config.py compares the two).
FLAGS=(
    --headless
    --isolated
    --chrome-arg=--no-sandbox
    --chrome-arg=--disable-gpu
    --chrome-arg=--disable-dev-shm-usage
    --no-usage-statistics
)

if [ "${CHOLOBOTS_DEVCONTAINER:-}" = "1" ]; then
    if [ -z "${CHROME_PATH:-}" ]; then
        echo "chrome-devtools.sh: CHROME_PATH is empty in the devcontainer: the image has no Chrome (arm64, #71)" >&2
        exit 1
    fi
    if [ ! -f "$CHROME_PATH" ] || [ ! -x "$CHROME_PATH" ]; then
        echo "chrome-devtools.sh: CHROME_PATH=$CHROME_PATH is not an executable file: the image has no Chrome (arm64, #71)" >&2
        exit 1
    fi
    TOOL="chrome-devtools-mcp"
    CMD=("$TOOL" "${FLAGS[@]}" --executablePath "$CHROME_PATH")
else
    eval "$("$ROOT/scripts/devcontainer/pins.sh" "$ROOT")"
    if [ -z "${CHROME_DEVTOOLS_MCP_VERSION:-}" ]; then
        echo "chrome-devtools.sh: no CHROME_DEVTOOLS_MCP_VERSION from scripts/devcontainer/pins.sh" >&2
        exit 1
    fi
    TOOL="npx"
    CMD=(npx -y "chrome-devtools-mcp@${CHROME_DEVTOOLS_MCP_VERSION}" "${FLAGS[@]}")
    if [ -n "${CHROME_PATH:-}" ]; then
        CMD+=(--executablePath "$CHROME_PATH")
    fi
fi

if ! command -v "$TOOL" >/dev/null 2>&1; then
    echo "chrome-devtools.sh: $TOOL is not on PATH" >&2
    exit 1
fi

if [ "${1:-}" = "--check" ]; then
    echo "ok: ${CMD[*]}"
    exit 0
fi

exec "${CMD[@]}"
