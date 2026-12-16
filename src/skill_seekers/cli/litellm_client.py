"""LiteLLM SDK transport shared by the ``litellm`` adaptor and AgentClient.

LiteLLM routes an OpenAI-shaped ``completion()`` call to 100+ providers by
model prefix and reads each provider's own credentials, so ``LiteLLMClient``
exposes the ``client.chat.completions.create(...)`` surface the OpenAI code
paths already call.
"""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any

LITELLM_DEFAULT_MODEL = "openai/gpt-4o-mini"
LITELLM_MODEL_ENV = "LITELLM_MODEL"


class LiteLLMClient:
    """OpenAI-SDK-shaped facade over ``litellm.completion``.

    ``api_key`` / ``api_base`` are forwarded only when set; ``drop_params``
    defaults to True so fields a routed provider rejects are dropped.
    """

    def __init__(self, api_key: str | None = None, api_base: str | None = None):
        # Import here so AgentClient can fall back to LOCAL mode when missing.
        import litellm

        self._litellm = litellm
        self.api_key = (api_key or "").strip() or None
        self.api_base = (api_base or "").strip() or None
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self._create))

    def _create(self, **kwargs: Any) -> Any:
        request: dict[str, Any] = {"drop_params": True}
        if self.api_key:
            request["api_key"] = self.api_key
        if self.api_base:
            request["api_base"] = self.api_base
        request.update(kwargs)
        return self._litellm.completion(**request)
