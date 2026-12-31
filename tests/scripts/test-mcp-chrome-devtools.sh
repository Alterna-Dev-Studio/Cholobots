#!/usr/bin/env bash
# ABOUTME: Tests scripts/mcp/chrome-devtools.sh with PATH shims that record argv (no browser, no network).
# ABOUTME: Covers the container and host command lines, the empty CHROME_PATH refusal and --check.
set -euo pipefail

RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m'

pass() { echo -e "${GREEN}✓ $1${NC}"; }
fail() { echo -e "${RED}✗ $1${NC}"; FAILURES=$((FAILURES + 1)); }
info() { echo -e "${YELLOW}→ $1${NC}"; }

FAILURES=0

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"
LAUNCHER="$REPO_ROOT/scripts/mcp/chrome-devtools.sh"

info "Testing $LAUNCHER"

if [ ! -x "$LAUNCHER" ]; then
    fail "chrome-devtools.sh exists and is executable"
    exit 1
fi
pass "chrome-devtools.sh exists and is executable"

TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT

BASH_BIN="$(command -v bash)"
SHIMS="$TMP/shims"
mkdir -p "$SHIMS"
for tool in chrome-devtools-mcp npx; do
    cat > "$SHIMS/$tool" <<'FAKE'
#!/usr/bin/env bash
echo "$(basename "$0") $*" > "$RAN_FILE"
FAKE
    chmod +x "$SHIMS/$tool"
done
# Tools the launcher and pins.sh need, without any real npx or chrome-devtools-mcp.
SYSBIN="$TMP/sysbin"
mkdir -p "$SYSBIN"
for tool in bash env basename dirname sed head cat; do
    ln -s "$(command -v "$tool")" "$SYSBIN/$tool"
done

FAKE_CHROME="$TMP/chrome"
printf '#!/bin/sh\n' > "$FAKE_CHROME"
chmod +x "$FAKE_CHROME"
NOEXEC_CHROME="$TMP/chrome-noexec"
: > "$NOEXEC_CHROME"

PIN="$("$REPO_ROOT/scripts/devcontainer/pins.sh" | sed -n "s/^CHROME_DEVTOOLS_MCP_VERSION='\(.*\)'$/\1/p")"
FLAGS="--headless --isolated --chrome-arg=--no-sandbox --chrome-arg=--disable-gpu --chrome-arg=--disable-dev-shm-usage --no-usage-statistics"

# run_launcher <path-dirs> <env assignments...> -- <args...>; sets OUT, CODE, RAN.
run_launcher() {
    local path="$1"; shift
    local envs=()
    while [ "$1" != "--" ]; do envs+=("$1"); shift; done
    shift
    rm -f "$TMP/ran"
    set +e
    OUT=$(env -i HOME="$TMP" PATH="$path" RAN_FILE="$TMP/ran" "${envs[@]}" "$BASH_BIN" "$LAUNCHER" "$@" 2>&1)
    CODE=$?
    set -e
    RAN=""
    [ -f "$TMP/ran" ] && RAN="$(cat "$TMP/ran")"
    return 0
}

expect() { # <name> <condition result 0/1>
    if [ "$2" -eq 0 ]; then pass "$1"; else fail "$1 (exit=$CODE out=$OUT ran=$RAN)"; fi
}

[ -n "$PIN" ] || { fail "pins.sh prints CHROME_DEVTOOLS_MCP_VERSION"; exit 1; }

info "Container with CHROME_PATH"
run_launcher "$SHIMS:$SYSBIN" CHOLOBOTS_DEVCONTAINER=1 CHROME_PATH="$FAKE_CHROME" --
[ "$CODE" -eq 0 ] && [ "$RAN" = "chrome-devtools-mcp $FLAGS --executablePath $FAKE_CHROME" ] && RC=0 || RC=1
expect "runs chrome-devtools-mcp with the flags and --executablePath" $RC

info "Container with empty CHROME_PATH"
run_launcher "$SHIMS:$SYSBIN" CHOLOBOTS_DEVCONTAINER=1 CHROME_PATH= --
[ "$CODE" -eq 1 ] && [ -z "$RAN" ] && [[ "$OUT" == *CHROME_PATH* ]] && RC=0 || RC=1
expect "exits 1 naming CHROME_PATH and never runs the shim" $RC

info "Container with CHROME_PATH that is missing or not executable (arm64 sets it without Chrome)"
for bad in "$TMP/absent-chrome" "$NOEXEC_CHROME"; do
    run_launcher "$SHIMS:$SYSBIN" CHOLOBOTS_DEVCONTAINER=1 CHROME_PATH="$bad" --
    [ "$CODE" -eq 1 ] && [ -z "$RAN" ] && [[ "$OUT" == *"$bad"* ]] && RC=0 || RC=1
    expect "exits 1 naming $(basename "$bad") and never runs the shim" $RC
    run_launcher "$SHIMS:$SYSBIN" CHOLOBOTS_DEVCONTAINER=1 CHROME_PATH="$bad" -- --check
    [ "$CODE" -eq 1 ] && [[ "$OUT" != ok:* ]] && RC=0 || RC=1
    expect "--check fails for $(basename "$bad")" $RC
done

info "Host"
run_launcher "$SHIMS:$SYSBIN" --
[ "$CODE" -eq 0 ] && [ "$RAN" = "npx -y chrome-devtools-mcp@$PIN $FLAGS" ] && RC=0 || RC=1
expect "runs the pinned npx version with no --executablePath" $RC

run_launcher "$SHIMS:$SYSBIN" CHROME_PATH=/opt/host/chrome --
[ "$CODE" -eq 0 ] && [ "$RAN" = "npx -y chrome-devtools-mcp@$PIN $FLAGS --executablePath /opt/host/chrome" ] && RC=0 || RC=1
expect "passes a host CHROME_PATH as --executablePath" $RC

info "Missing tool"
run_launcher "$SYSBIN" --
[ "$CODE" -eq 1 ] && [[ "$OUT" == *npx* ]] && RC=0 || RC=1
expect "host without npx exits 1 naming npx" $RC

info "--check"
run_launcher "$SHIMS:$SYSBIN" CHOLOBOTS_DEVCONTAINER=1 CHROME_PATH="$FAKE_CHROME" -- --check
[ "$CODE" -eq 0 ] && [ -z "$RAN" ] && [[ "$OUT" == "ok: chrome-devtools-mcp $FLAGS --executablePath $FAKE_CHROME" ]] && RC=0 || RC=1
expect "container --check prints the command and never runs the shim" $RC
run_launcher "$SHIMS:$SYSBIN" -- --check
[ "$CODE" -eq 0 ] && [ -z "$RAN" ] && [[ "$OUT" == "ok: npx -y chrome-devtools-mcp@$PIN"* ]] && RC=0 || RC=1
expect "host --check prints the command and never runs the shim" $RC

if [ "$FAILURES" -gt 0 ]; then
    echo -e "${RED}$FAILURES failure(s)${NC}"
    exit 1
fi
echo -e "${GREEN}All chrome-devtools launcher tests passed${NC}"
