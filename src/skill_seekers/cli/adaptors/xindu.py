"""Xindu adaptor for OpenAI-compatible chat requests."""

from .openai_compatible import OpenAICompatibleAdaptor


class XinduAdaptor(OpenAICompatibleAdaptor):
    """Package locally and use Xindu for explicit enhancement or validation."""

    PLATFORM = "xindu"
    PLATFORM_NAME = "Xindu"
    DEFAULT_API_ENDPOINT = "https://xindu.xyz/v1"
    DEFAULT_MODEL = "gpt-6.3-astra"
    ENV_VAR_NAME = "XINDU_API_KEY"
    PLATFORM_URL = "https://xindu.xyz"
