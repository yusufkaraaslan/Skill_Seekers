#!/usr/bin/env python3
"""
Flatkey Adaptor

OpenAI-compatible LLM platform adaptor for Flatkey.
"""

from .openai_compatible import OpenAICompatibleAdaptor


class FlatkeyAdaptor(OpenAICompatibleAdaptor):
    """Flatkey platform adaptor."""

    PLATFORM = "flatkey"
    PLATFORM_NAME = "Flatkey"
    DEFAULT_API_ENDPOINT = "https://router.flatkey.ai/v1"
    DEFAULT_MODEL = "deepseek-v4-1-flash-1214"
    ENV_VAR_NAME = "FLATKEY_API_KEY"
    PLATFORM_URL = "https://console.flatkey.ai/"
