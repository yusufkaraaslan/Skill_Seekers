#!/usr/bin/env python3
"""
Anubis Router Adaptor

OpenAI-compatible LLM platform adaptor for Anubis Router.
"""

from .openai_compatible import OpenAICompatibleAdaptor


class AnubisRouterAdaptor(OpenAICompatibleAdaptor):
    """Anubis Router platform adaptor."""

    PLATFORM = "anubisrouter"
    PLATFORM_NAME = "Anubis Router"
    DEFAULT_API_ENDPOINT = "https://api.anubisrouter.com/v1"
    DEFAULT_MODEL = "deepseek/deepseek-v4.1-flash"
    ENV_VAR_NAME = "ANUBIS_ROUTER_API_KEY"
    PLATFORM_URL = "https://anubisrouter.com/"
