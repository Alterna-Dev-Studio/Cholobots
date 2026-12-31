#!/usr/bin/env bash
# ABOUTME: Tests scripts/mcp/taiga-workflow.sh with a fake pytaiga-mcp tree (no network, no live credentials).
# ABOUTME: Covers pass-through, refusal on missing credentials or install, the container-only marker rule, default home and --check.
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
LAUNCHER="$REPO_ROOT/scripts/mcp/taiga-workflow.sh"

info "Testing $LAUNCHER"

if [ ! -x "$LAUNCHER" ]; then
    fail "taiga-workflow.sh exists and is executable"
    exit 1
fi
pass "taiga-workflow.sh exists and is executable"

TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT

BASH_BIN="$(command -v bash)"
URL_SENTINEL="https://sentinel-url.invalid"
USER_SENTINEL="sentinel-user"
PASS_SENTINEL="sentinel-pass"

MARKER="$("$REPO_ROOT/tools/pytaiga-mcp/install.sh" --print-marker)"

# A fake pytaiga-mcp tree whose python records how it was started.
make_home() {
    local home="$1"
    mkdir -p "$home/.venv/bin" "$home/src"
    : > "$home/src/server_workflow.py"
    echo "$MARKER" > "$home/.installed"
    cat > "$home/.venv/bin/python" <<'FAKE'
#!/usr/bin/env bash
{
    echo "argv=$*"
    echo "pwd=$PWD"
    echo "transport=${TAIGA_TRANSPORT:-unset}"
    echo "url=${TAIGA_API_URL:-unset}"
    echo "user=${TAIGA_USERNAME:-unset}"
    echo "pass=${TAIGA_PASSWORD:-unset}"
} > "$RAN_FILE"
FAKE
    chmod +x "$home/.venv/bin/python"
}

# run_launcher <home-or-empty> <env assignments...> -- <args...>
# Sets OUT, CODE; RAN_FILE exists only when the fake python ran.
run_launcher() {
    local home="$1"; shift
    local envs=()
    while [ "$1" != "--" ]; do envs+=("$1"); shift; done
    shift
    rm -f "$RAN_FILE"
    local base=(HOME="$TMP/nohome" PATH="/usr/bin:/bin" RAN_FILE="$RAN_FILE")
    if [ -n "$home" ]; then base+=(PYTAIGA_MCP_HOME="$home"); fi
    set +e
    OUT=$(env -i "${base[@]}" "${envs[@]}" "$BASH_BIN" "$LAUNCHER" "$@" 2>&1)
    CODE=$?
    set -e
}

RAN_FILE="$TMP/ran"
HOME_A="$TMP/home-a"
make_home "$HOME_A"
ALL=(TAIGA_API_URL="$URL_SENTINEL" TAIGA_USERNAME="$USER_SENTINEL" TAIGA_PASSWORD="$PASS_SENTINEL")

info "All variables set: starts the workflow server"
run_launcher "$HOME_A" "${ALL[@]}" --
if [ "$CODE" -eq 0 ] && [ -f "$RAN_FILE" ]; then pass "server started"; else fail "server started (code=$CODE out=$OUT)"; fi
if grep -qx "argv=$HOME_A/src/server_workflow.py" "$RAN_FILE"; then pass "runs src/server_workflow.py"; else fail "runs src/server_workflow.py"; fi
if grep -qx "transport=stdio" "$RAN_FILE"; then pass "TAIGA_TRANSPORT=stdio"; else fail "TAIGA_TRANSPORT=stdio"; fi
if grep -qx "pwd=$HOME_A" "$RAN_FILE"; then pass "cwd is the pytaiga-mcp home"; else fail "cwd is the pytaiga-mcp home"; fi
if grep -qx "url=$URL_SENTINEL" "$RAN_FILE" && grep -qx "user=$USER_SENTINEL" "$RAN_FILE" && grep -qx "pass=$PASS_SENTINEL" "$RAN_FILE"; then
    pass "credentials pass through unchanged"
else
    fail "credentials pass through unchanged"
fi

info "Each variable unset or empty: refuses, names the variable, leaks no value"
for var in TAIGA_API_URL TAIGA_USERNAME TAIGA_PASSWORD; do
    for mode in unset empty; do
        envs=()
        for kv in "${ALL[@]}"; do
            name="${kv%%=*}"
            if [ "$name" = "$var" ]; then
                [ "$mode" = "empty" ] && envs+=("$name=")
            else
                envs+=("$kv")
            fi
        done
        run_launcher "$HOME_A" "${envs[@]}" --
        label="$var $mode"
        if [ "$CODE" -ne 0 ]; then pass "$label: non-zero exit"; else fail "$label: non-zero exit"; fi
        if grep -q "$var" <<<"$OUT"; then pass "$label: names the variable"; else fail "$label: names the variable ($OUT)"; fi
        if grep -qE "$URL_SENTINEL|$USER_SENTINEL|$PASS_SENTINEL" <<<"$OUT"; then fail "$label: leaks a value"; else pass "$label: no value printed"; fi
        if [ ! -e "$RAN_FILE" ]; then pass "$label: server never ran"; else fail "$label: server never ran"; fi
    done
done

info "Missing install: refuses and points at install.sh"
HOME_NOPY="$TMP/home-nopy"
make_home "$HOME_NOPY"
rm "$HOME_NOPY/.venv/bin/python"
HOME_NOSRV="$TMP/home-nosrv"
make_home "$HOME_NOSRV"
rm "$HOME_NOSRV/src/server_workflow.py"
for h in "$HOME_NOPY" "$HOME_NOSRV" "$TMP/home-absent"; do
    run_launcher "$h" "${ALL[@]}" --
    name="$(basename "$h")"
    if [ "$CODE" -ne 0 ]; then pass "$name: non-zero exit"; else fail "$name: non-zero exit"; fi
    if grep -q "tools/pytaiga-mcp/install.sh" <<<"$OUT"; then pass "$name: names install.sh"; else fail "$name: names install.sh ($OUT)"; fi
    if [ ! -e "$RAN_FILE" ]; then pass "$name: nothing ran"; else fail "$name: nothing ran"; fi
done

info "Install marker: required in the devcontainer, optional on the host unless stale"
HOME_NOMARK="$TMP/home-nomark"
make_home "$HOME_NOMARK"
rm "$HOME_NOMARK/.installed"
HOME_OLDMARK="$TMP/home-oldmark"
make_home "$HOME_OLDMARK"
echo "0000000000000000000000000000000000000000 uv-sync-frozen" > "$HOME_OLDMARK/.installed"

run_launcher "$HOME_NOMARK" "${ALL[@]}" --
if [ "$CODE" -eq 0 ] && [ -f "$RAN_FILE" ]; then pass "host, no marker: starts"; else fail "host, no marker: starts (code=$CODE out=$OUT)"; fi
run_launcher "$HOME_OLDMARK" "${ALL[@]}" --
if [ "$CODE" -ne 0 ] && grep -q "tools/pytaiga-mcp/install.sh" <<<"$OUT" && [ ! -e "$RAN_FILE" ]; then pass "host, stale marker: refuses"; else fail "host, stale marker: refuses (code=$CODE out=$OUT)"; fi
for h in "$HOME_NOMARK" "$HOME_OLDMARK"; do
    run_launcher "$h" "${ALL[@]}" CHOLOBOTS_DEVCONTAINER=1 --
    name="container, $(basename "$h")"
    if [ "$CODE" -ne 0 ] && grep -q "tools/pytaiga-mcp/install.sh" <<<"$OUT" && [ ! -e "$RAN_FILE" ]; then pass "$name: refuses"; else fail "$name: refuses (code=$CODE out=$OUT)"; fi
done
run_launcher "$HOME_A" "${ALL[@]}" CHOLOBOTS_DEVCONTAINER=1 --
if [ "$CODE" -eq 0 ] && [ -f "$RAN_FILE" ]; then pass "container, right marker: starts"; else fail "container, right marker: starts (code=$CODE out=$OUT)"; fi

info "PYTAIGA_MCP_HOME unset: defaults to \$HOME/work/utils/pytaiga-mcp"
make_home "$TMP/nohome/work/utils/pytaiga-mcp"
run_launcher "" "${ALL[@]}" --
if [ "$CODE" -eq 0 ] && grep -qx "pwd=$TMP/nohome/work/utils/pytaiga-mcp" "$RAN_FILE"; then
    pass "default home used"
else
    fail "default home used (code=$CODE out=$OUT)"
fi

info "--check: validates and exits without starting the server"
run_launcher "$HOME_A" "${ALL[@]}" -- --check
if [ "$CODE" -eq 0 ] && [ ! -e "$RAN_FILE" ]; then pass "--check exits 0 without running python"; else fail "--check exits 0 without running python (code=$CODE)"; fi
if grep -q "ok: workflow server at $HOME_A" <<<"$OUT"; then pass "--check reports the home"; else fail "--check reports the home ($OUT)"; fi
run_launcher "$HOME_A" TAIGA_API_URL="$URL_SENTINEL" -- --check
if [ "$CODE" -ne 0 ]; then pass "--check still refuses missing credentials"; else fail "--check still refuses missing credentials"; fi

if [ "$FAILURES" -gt 0 ]; then
    echo -e "${RED}$FAILURES failure(s)${NC}"
    exit 1
fi
echo -e "${GREEN}All tests passed${NC}"
