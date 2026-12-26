#!/usr/bin/env python3
"""
MartLLM Adaptor

OpenAI-compatible LLM platform adaptor for MartLLM.
"""

from .openai_compatible import OpenAICompatibleAdaptor


class MartLLMAdaptor(OpenAICompatibleAdaptor):
    """MartLLM platform adaptor."""

    PLATFORM = "martllm"
    PLATFORM_NAME = "MartLLM"
    DEFAULT_API_ENDPOINT = "https://api.martllm.com/v1"
    DEFAULT_MODEL = "deepseek/deepseek-v4.1-flash"
    ENV_VAR_NAME = "MARTLLM_API_KEY"
    PLATFORM_URL = "https://martllm.com/"
