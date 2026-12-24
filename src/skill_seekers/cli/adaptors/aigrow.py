#!/usr/bin/env python3
"""
AIGROW Adaptor

OpenAI-compatible LLM platform adaptor for AIGROW.
"""

from .openai_compatible import OpenAICompatibleAdaptor


class AigrowAdaptor(OpenAICompatibleAdaptor):
    """AIGROW platform adaptor."""

    PLATFORM = "aigrow"
    PLATFORM_NAME = "AIGROW"
    DEFAULT_API_ENDPOINT = "https://aigrow.gg/v1"
    DEFAULT_MODEL = "claude-haiku-5.5"
    ENV_VAR_NAME = "AIGROW_API_KEY"
    PLATFORM_URL = "https://aigrow.gg/ai-api"
