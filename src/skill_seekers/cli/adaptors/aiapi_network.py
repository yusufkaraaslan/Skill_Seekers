#!/usr/bin/env python3
"""
AI API (aiapi.network) Adaptor

OpenAI-compatible LLM platform adaptor for AI API (aiapi.network).
"""

from .openai_compatible import OpenAICompatibleAdaptor


class AIAPINetworkAdaptor(OpenAICompatibleAdaptor):
    """AI API (aiapi.network) platform adaptor."""

    PLATFORM = "aiapi-network"
    PLATFORM_NAME = "AI API (aiapi.network)"
    DEFAULT_API_ENDPOINT = "https://api.aiapi.network/v1"
    DEFAULT_MODEL = "deepseek-v4.1-flash"
    ENV_VAR_NAME = "AI_API_KEY"
    PLATFORM_URL = "https://aiapi.network/keys"
