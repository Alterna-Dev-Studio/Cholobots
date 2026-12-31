# ABOUTME: Pytest contract for the repo-scoped Codex MCP config in .codex/config.toml.
# ABOUTME: Checks launcher wiring and the absence of credentials without any live server or login.
import os
import re
import tomllib
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
CONFIG = REPO_ROOT / ".codex" / "config.toml"
LAUNCHER_PATH = re.compile(r"scripts/mcp/[\w.-]+\.sh")

# Codex passes an MCP child only the variables its env_vars lists, so every variable a launcher
# reads from the environment must be listed for that entry (the launcher alone cannot tell).
REQUIRED_ENV_VARS = {
    "taiga-py": {
        "TAIGA_API_URL",
        "TAIGA_USERNAME",
        "TAIGA_PASSWORD",
        "PYTAIGA_MCP_HOME",
        "CHOLOBOTS_DEVCONTAINER",
    },
    "chrome-devtools": {"CHOLOBOTS_DEVCONTAINER", "CHROME_PATH"},
}
LAUNCHER_OWN_VARS = {"TAIGA_TRANSPORT", "CHROME_DEVTOOLS_MCP_VERSION"}  # set by the launcher itself
ENV_NAME = re.compile(r"\b(?:CHOLOBOTS|CHROME|PYTAIGA|TAIGA)(?:_[A-Z]+)+\b")


def servers() -> dict:
    return tomllib.loads(CONFIG.read_text(encoding="utf-8"))["mcp_servers"]


def launcher_of(entry: dict) -> Path:
    """The repo script an entry starts, directly or through the bash -c wrapper."""
    text = " ".join([entry["command"], *entry.get("args", [])])
    match = LAUNCHER_PATH.search(text)
    assert match, f"no scripts/mcp launcher in {text!r}"
    return REPO_ROOT / match.group(0)


def test_config_parses_and_names_servers():
    assert set(servers()) == {"taiga-py", "chrome-devtools"}


@pytest.mark.parametrize("name", ["taiga-py", "chrome-devtools"])
def test_launcher_is_executable_repo_script(name):
    launcher = launcher_of(servers()[name])
    assert launcher.is_file()
    assert os.access(launcher, os.X_OK)


@pytest.mark.parametrize("name", ["taiga-py", "chrome-devtools"])
def test_launcher_found_from_any_directory(name):
    # Codex resolves a relative command against its working directory, so the entry
    # must locate the repo root itself instead of relying on a relative path.
    entry = servers()[name]
    assert not entry["command"].startswith("scripts/")
    assert "git rev-parse --show-toplevel" in " ".join(entry.get("args", []))


@pytest.mark.parametrize("name", sorted(REQUIRED_ENV_VARS))
def test_required_env_vars_forwarded(name):
    assert REQUIRED_ENV_VARS[name] <= set(servers()[name]["env_vars"])


@pytest.mark.parametrize("name", sorted(REQUIRED_ENV_VARS))
def test_env_vars_cover_launcher_reads(name):
    # Catches a variable the launcher starts reading that the config never forwards.
    text = launcher_of(servers()[name]).read_text(encoding="utf-8")
    read = set(ENV_NAME.findall(text)) - LAUNCHER_OWN_VARS
    assert read <= set(servers()[name]["env_vars"]), read - set(servers()[name]["env_vars"])


def launcher_flags() -> list[str]:
    text = (REPO_ROOT / "scripts" / "mcp" / "chrome-devtools.sh").read_text(encoding="utf-8")
    body = re.search(r"^FLAGS=\(\n(.*?)^\)", text, re.MULTILINE | re.DOTALL)
    assert body, "FLAGS array not found in chrome-devtools.sh"
    return body.group(1).split()


def prepare_clone_flags() -> list[str]:
    text = (REPO_ROOT / "scripts" / "devcontainer" / "prepare-clone.sh").read_text(encoding="utf-8")
    block = re.search(r'"chrome-devtools": \{.*?"args": \[(.*?)\]', text, re.DOTALL)
    assert block, "chrome-devtools args not found in prepare-clone.sh"
    args = re.findall(r'"([^"]*)"', block.group(1))
    # --executablePath is followed by its value, which only the container knows.
    index = args.index("--executablePath")
    return args[:index] + args[index + 2 :]


def test_chrome_flags_match_prepare_clone():
    assert launcher_flags() == prepare_clone_flags()


def test_no_credentials_in_config():
    text = CONFIG.read_text(encoding="utf-8")
    for name, entry in servers().items():
        env = entry.get("env", {})
        assert not [key for key in env if key.startswith("TAIGA_")], name
    assert not re.search(r"password\s*=|token|://[^/\s\"']+:[^/\s\"']*@", text, re.IGNORECASE)


def test_taiga_uses_workflow_server():
    text = str(servers()["taiga-py"])
    assert "server_full" not in text
    assert not re.search(r"\bfull\b", text)
