#!/usr/bin/env python3
"""
QuickSilver Pro Adaptor

OpenAI-compatible LLM platform adaptor for QuickSilver Pro.
"""

from .openai_compatible import OpenAICompatibleAdaptor


class QuickSilverProAdaptor(OpenAICompatibleAdaptor):
    """QuickSilver Pro platform adaptor."""

    PLATFORM = "quicksilverpro"
    PLATFORM_NAME = "QuickSilver Pro"
    DEFAULT_API_ENDPOINT = "https://api.quicksilverpro.io/v1"
    DEFAULT_MODEL = "deepseek-v4.1-flash-1214"
    ENV_VAR_NAME = "QUICKSILVERPRO_API_KEY"
    PLATFORM_URL = "https://quicksilverpro.io/"
