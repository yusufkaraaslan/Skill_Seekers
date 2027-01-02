"""Infron chat validation and enhancement through the OpenAI-compatible API."""

from .openai_compatible import OpenAICompatibleAdaptor


class InfronAdaptor(OpenAICompatibleAdaptor):
    """Use Infron's vendor-qualified model IDs and dedicated inference key."""

    PLATFORM = "infron"
    PLATFORM_NAME = "Infron"
    DEFAULT_API_ENDPOINT = "https://llm.onerouter.pro/v1"
    DEFAULT_MODEL = "openai/gpt-4o-mini"
    ENV_VAR_NAME = "INFRON_API_KEY"
    PLATFORM_URL = "https://infron.ai/docs/frameworks-and-integrations/openai-sdk"
