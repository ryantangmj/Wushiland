"""AI settings saved from the app, so nobody has to edit a config file.

They live in the same .env file the app loads at startup. The key is written there and never sent back to the browser.
"""

from __future__ import annotations

import os

from dotenv import set_key

import image_gen
import llm
import llm_config
import paths


def current() -> dict:
    key = llm_config.api_key() or ""
    return {
        "key_set": bool(key),
        "key_hint": f"…{key[-4:]}" if key else None,
        "chat_model": llm.model_name(),
        "image_model": image_gen.image_model(),
        "image_quality": image_gen.image_quality(),
    }


def set_demo(on: bool) -> None:
    """Demo mode gives canned answers and placeholder images, so the tool can be shown with no key."""
    value = "1" if on else "0"
    paths.ENV_PATH.touch()
    set_key(str(paths.ENV_PATH), "WUSHILAND_MOCK", value, quote_mode="never")
    os.environ["WUSHILAND_MOCK"] = value


def models(api_key: str | None) -> dict:
    """The account's chat and image models, for the dropdowns. Raises llm.LLMError if the key doesn't work."""
    key = api_key or llm_config.api_key()
    if not key:
        provider = "OpenRouter" if llm_config.backend() == "openrouter" else "OpenAI"
        raise llm.MissingAPIKey(f"Paste your {provider} API key first.")
    ids = llm.list_models(key)
    return {
        "chat": [m for m in ids if llm.is_chat_model(m)],
        "image": [m for m in ids if "image" in m],
    }


def save(api_key: str | None, chat_model: str, image_model: str | None, image_quality: str) -> dict:
    """Write the settings and apply them straight away, with no restart."""
    if not api_key and not llm_config.api_key():
        provider = "OpenRouter" if llm_config.backend() == "openrouter" else "OpenAI"
        raise llm.MissingAPIKey(f"Paste your {provider} API key first.")
    values = {"LLM_DEFAULT": chat_model, "WUSHILAND_IMAGE_MODEL": image_model or "", "WUSHILAND_IMAGE_QUALITY": image_quality}
    if api_key:
        values["OPENROUTER_API_KEY" if llm_config.backend() == "openrouter" else "OPENAI_API_KEY"] = api_key
    paths.ENV_PATH.touch()
    for name, value in values.items():
        set_key(str(paths.ENV_PATH), name, value, quote_mode="never")
        os.environ[name] = value
    llm.reset_client()
    return current()
