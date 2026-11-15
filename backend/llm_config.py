"""Configuration for chat-model routing.

The role values deliberately live in the environment so deployments can change
models without changing application code.
"""

from __future__ import annotations

import os

OPENROUTER_BASE_URL = "https://openrouter.ai/api/v1"
ROLES = ("default", "cheap", "strong")


def backend() -> str:
    value = os.getenv("LLM_BACKEND", "openrouter").lower()
    if value not in ("openrouter", "openai"):
        raise ValueError("LLM_BACKEND must be 'openrouter' or 'openai'.")
    return value


def api_key() -> str | None:
    return os.getenv("OPENROUTER_API_KEY" if backend() == "openrouter" else "OPENAI_API_KEY") or None


def model(role: str) -> str | None:
    if role not in ROLES:
        raise ValueError(f"Unknown LLM role '{role}'.")
    value = os.getenv(f"LLM_{role.upper()}") or None
    if value and backend() == "openai" and value.startswith("openai/"):
        return value.removeprefix("openai/")
    return value


def fallback_models(role: str) -> list[str]:
    primary = model(role)
    values = [value.strip() for value in os.getenv("LLM_FALLBACKS", "").split(",") if value.strip()]
    return [primary, *values] if primary else values


def _bool(name: str, default: bool) -> bool:
    value = os.getenv(name)
    if value is None or not value.strip():
        return default
    if value.lower() in ("1", "true", "yes", "on"):
        return True
    if value.lower() in ("0", "false", "no", "off"):
        return False
    raise ValueError(f"{name} must be true or false.")


def provider_controls() -> dict:
    return {
        "allow_fallbacks": _bool("LLM_ALLOW_FALLBACKS", True),
        "require_parameters": _bool("LLM_REQUIRE_PARAMETERS", True),
        "data_collection": os.getenv("LLM_DATA_COLLECTION", "deny"),
        "zdr": _bool("LLM_ZDR", False),
    }


def timeout_seconds() -> float:
    return float(os.getenv("LLM_TIMEOUT_SECONDS", "60"))
