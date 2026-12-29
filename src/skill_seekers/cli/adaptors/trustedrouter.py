#!/usr/bin/env python3
"""
TrustedRouter Adaptor

OpenAI-compatible LLM platform adaptor for TrustedRouter.
"""

from .openai_compatible import OpenAICompatibleAdaptor


class TrustedRouterAdaptor(OpenAICompatibleAdaptor):
    """TrustedRouter platform adaptor."""

    PLATFORM = "trustedrouter"
    PLATFORM_NAME = "TrustedRouter"
    DEFAULT_API_ENDPOINT = "https://api.trustedrouter.com/v1"
    DEFAULT_MODEL = "deepseek/deepseek-v4.1-flash"
    ENV_VAR_NAME = "TRUSTEDROUTER_API_KEY"
    PLATFORM_URL = "https://trustedrouter.com/"
