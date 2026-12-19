#!/usr/bin/env python3
"""
BF16 Adaptor

OpenAI-compatible LLM platform adaptor for BF16.
"""

from .openai_compatible import OpenAICompatibleAdaptor


class BF16Adaptor(OpenAICompatibleAdaptor):
    """BF16 platform adaptor."""

    PLATFORM = "bf16"
    PLATFORM_NAME = "BF16"
    DEFAULT_API_ENDPOINT = "https://api.bf16.ai/v1"
    DEFAULT_MODEL = "deepseek/deepseek-v4.1-flash-uncensored"
    ENV_VAR_NAME = "BF16_API_KEY"
    PLATFORM_URL = "https://bf16.ai/"
