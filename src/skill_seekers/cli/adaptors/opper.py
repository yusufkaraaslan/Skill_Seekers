#!/usr/bin/env python3
"""
Opper Adaptor

OpenAI-compatible LLM platform adaptor for Opper.
"""

from .openai_compatible import OpenAICompatibleAdaptor


class OpperAdaptor(OpenAICompatibleAdaptor):
    """Opper platform adaptor."""

    PLATFORM = "opper"
    PLATFORM_NAME = "Opper"
    DEFAULT_API_ENDPOINT = "https://api.opper.ai/v3/compat"
    DEFAULT_MODEL = "deepseek-v4-flash"
    ENV_VAR_NAME = "OPPER_API_KEY"
    PLATFORM_URL = "https://platform.opper.ai/"
