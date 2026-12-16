#!/usr/bin/env python3
"""
LiteLLM Adaptor

Routes enhancement and upload validation through the LiteLLM SDK, which reaches
100+ providers by model prefix (``anthropic/...``, ``vertex_ai/...``, ``bedrock/...``,
``azure/...``, ``ollama/...``) using each provider's own credentials.
"""

from typing import Any

from .openai_compatible import OpenAICompatibleAdaptor
from skill_seekers.cli.litellm_client import LITELLM_DEFAULT_MODEL


class LiteLLMAdaptor(OpenAICompatibleAdaptor):
    """LiteLLM SDK platform adaptor."""

    PLATFORM = "litellm"
    PLATFORM_NAME = "LiteLLM"
    API_PROVIDER = "litellm"
    # No endpoint or key of its own: the SDK picks the provider from the model
    # prefix and reads that provider's credentials from its usual env vars.
    DEFAULT_API_ENDPOINT = ""
    DEFAULT_MODEL = LITELLM_DEFAULT_MODEL
    ENV_VAR_NAME = ""
    PLATFORM_URL = "https://docs.litellm.ai/docs/providers"

    def _resolve_model(self) -> str:
        """Resolve explicit model, then SKILL_SEEKER_MODEL / LITELLM_MODEL, then the default."""
        from skill_seekers.cli.agent_client import AgentClient

        return self.config.get("custom_model") or AgentClient.get_model("litellm")

    def _chat_client(self, api_key: str) -> Any:
        """Validate uploads through ``litellm.completion`` instead of the OpenAI SDK."""
        try:
            from skill_seekers.cli.litellm_client import LiteLLMClient

            return LiteLLMClient(api_key=api_key)
        except ImportError as e:
            raise ImportError(
                "litellm library not installed. Run: pip install 'skill-seekers[litellm]'"
            ) from e

    def requires_api_key(self) -> bool:
        """Provider credentials are resolved by LiteLLM from the routed provider's env."""
        return False

    def validate_api_key(self, api_key: str) -> bool:
        """An explicit key is optional and forwarded to the routed provider as-is."""
        return True
