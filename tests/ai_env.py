# ABOUTME: The AI settings config.py reads, and a helper that gives a test the production defaults.
# ABOUTME: Shared by the unit and integration conftests so an exported AI_* variable never reaches a test.
import pytest

AI_ENV_NAMES = (
    "AI_API_KEY",
    "OPENAI_API_KEY",
    "AI_BASE_URL",
    "AI_MODEL",
    "AI_RECEIPT_MODEL",
    "CRUDOBOT_RECEIPT_MODEL",
    "AI_SUMMARY_MODEL",
    "AI_SUMMARY_REASONING_EFFORT",
)


def use_default_ai_env(mp: pytest.MonkeyPatch, api_key: str) -> None:
    """Clears every AI variable, then sets only a dummy key: config resolves to today's production defaults."""
    for name in AI_ENV_NAMES:
        mp.delenv(name, raising=False)
    mp.setenv("AI_API_KEY", api_key)
