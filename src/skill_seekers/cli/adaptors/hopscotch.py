#!/usr/bin/env python3
"""
Hopscotch Adaptor

OpenAI-compatible LLM platform adaptor for Hopscotch.
"""

from .openai_compatible import OpenAICompatibleAdaptor


class HopscotchAdaptor(OpenAICompatibleAdaptor):
    """Hopscotch platform adaptor."""

    PLATFORM = "hopscotch"
    PLATFORM_NAME = "Hopscotch"
    DEFAULT_API_ENDPOINT = "https://api.hopscotchlabs.ai/v1"
    DEFAULT_MODEL = "z-ai/glm-5.3"
    ENV_VAR_NAME = "HOPSCOTCH_API_KEY"
    PLATFORM_URL = "https://hopscotchlabs.ai/"
