"""All OpenAI image API calls live here (the chat-model call for the prompt writer stays in llm.py).

Parameters follow OpenAI's image-generation guide (developers.openai.com/api/docs/guides/image-generation):
- images.generate(model, prompt, size, quality, output_format) -> data[0].b64_json
- sizes 1024x1024, 1536x1024, 1024x1536; quality low|medium|high|auto
"""

from __future__ import annotations

import base64
import os

from openai import APIStatusError, OpenAIError, PermissionDeniedError

import llm
import llm_config

TIMEOUT_SECONDS = 180
ORG_NOT_ENABLED = (
    "Image generation is not enabled for this OpenAI organization. "
    "Check organization verification in OpenAI settings."
)


class ImageGenError(RuntimeError):
    """Safe-to-show failure from the image API. `status` is the HTTP status to return."""

    def __init__(self, message: str, status: int = 502):
        super().__init__(message)
        self.status = status


def image_model() -> str | None:
    return os.getenv("WUSHILAND_IMAGE_MODEL") or None


def image_quality() -> str:
    return os.getenv("WUSHILAND_IMAGE_QUALITY") or "low"


def generate(prompt: str, size: str) -> bytes:
    """Return PNG bytes. 180 s timeout; one retry on a 5xx response only."""
    if not llm_config.api_key():
        provider = "OpenRouter" if llm_config.backend() == "openrouter" else "OpenAI"
        raise ImageGenError(f"Add your {provider} key in Brand tools > AI settings.", 503)
    client = llm.get_client(timeout=TIMEOUT_SECONDS)  # client construction stays in llm.py
    for attempt in (1, 2):
        try:
            result = client.images.generate(
                model=image_model(), prompt=prompt, size=size, quality=image_quality(), output_format="png"
            )
            break
        except PermissionDeniedError:
            raise ImageGenError(ORG_NOT_ENABLED) from None
        except APIStatusError as e:
            text = str(getattr(e, "message", e)).lower()
            if e.status_code in (401, 403) or "must be verified" in text or "organization" in text and "verif" in text:
                raise ImageGenError(ORG_NOT_ENABLED) from None
            if e.status_code >= 500 and attempt == 1:
                continue
            raise ImageGenError(f"Image request failed ({e.status_code}): {getattr(e, 'message', 'error')}") from None
        except OpenAIError as e:
            raise ImageGenError(f"Image request failed ({type(e).__name__})") from None
    b64 = result.data[0].b64_json if result.data else None
    if not b64:
        raise ImageGenError("The image API returned no image.")
    return base64.b64decode(b64)
