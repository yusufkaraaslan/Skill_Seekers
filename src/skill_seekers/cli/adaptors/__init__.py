#!/usr/bin/env python3
"""
Multi-LLM Adaptor Registry

Provides factory function to get platform-specific adaptors for skill generation.
Supports Claude AI, Google Gemini, OpenAI ChatGPT, MiniMax AI, OpenCode,
Kimi, DeepSeek, Qwen, OpenRouter, Requesty, TeamoRouter, Straitly, QuickSilver Pro, LiteLLM,
Together AI, Fireworks AI, and generic Markdown export.
"""

from .base import SkillAdaptor, SkillMetadata

# Import adaptors (some may not be implemented yet)
try:
    from .claude import ClaudeAdaptor
except ImportError:
    ClaudeAdaptor = None

try:
    from .gemini import GeminiAdaptor
except ImportError:
    GeminiAdaptor = None

try:
    from .openai import OpenAIAdaptor
except ImportError:
    OpenAIAdaptor = None

try:
    from .markdown import MarkdownAdaptor
except ImportError:
    MarkdownAdaptor = None

try:
    from .langchain import LangChainAdaptor
except ImportError:
    LangChainAdaptor = None

try:
    from .llama_index import LlamaIndexAdaptor
except ImportError:
    LlamaIndexAdaptor = None

try:
    from .weaviate import WeaviateAdaptor
except ImportError:
    WeaviateAdaptor = None

try:
    from .chroma import ChromaAdaptor
except ImportError:
    ChromaAdaptor = None

try:
    from .faiss_helpers import FAISSHelpers
except ImportError:
    FAISSHelpers = None

try:
    from .qdrant import QdrantAdaptor
except ImportError:
    QdrantAdaptor = None

try:
    from .haystack import HaystackAdaptor
except ImportError:
    HaystackAdaptor = None

try:
    from .pinecone_adaptor import PineconeAdaptor
except ImportError:
    PineconeAdaptor = None

try:
    from .minimax import MiniMaxAdaptor
except ImportError:
    MiniMaxAdaptor = None

try:
    from .opencode import OpenCodeAdaptor
except ImportError:
    OpenCodeAdaptor = None

try:
    from .kimi import KimiAdaptor
except ImportError:
    KimiAdaptor = None

try:
    from .deepseek import DeepSeekAdaptor
except ImportError:
    DeepSeekAdaptor = None

try:
    from .qwen import QwenAdaptor
except ImportError:
    QwenAdaptor = None

try:
    from .openrouter import OpenRouterAdaptor
except ImportError:
    OpenRouterAdaptor = None

try:
    from .requesty import RequestyAdaptor
except ImportError:
    RequestyAdaptor = None

try:
    from .teamorouter import TeamoRouterAdaptor
except ImportError:
    TeamoRouterAdaptor = None

try:
    from .straitly import StraitlyAdaptor
except ImportError:
    StraitlyAdaptor = None

try:
    from .quicksilverpro import QuickSilverProAdaptor
except ImportError:
    QuickSilverProAdaptor = None

try:
    from .litellm import LiteLLMAdaptor
except ImportError:
    LiteLLMAdaptor = None

try:
    from .together import TogetherAdaptor
except ImportError:
    TogetherAdaptor = None

try:
    from .fireworks import FireworksAdaptor
except ImportError:
    FireworksAdaptor = None

try:
    from .ibm_bob import IBMBobAdaptor
except ImportError:
    IBMBobAdaptor = None

try:
    from .atlas import AtlasAdaptor
except ImportError:
    AtlasAdaptor = None


# Registry of available adaptors
ADAPTORS: dict[str, type[SkillAdaptor]] = {}

# Register adaptors that are implemented
if ClaudeAdaptor:
    ADAPTORS["claude"] = ClaudeAdaptor
if GeminiAdaptor:
    ADAPTORS["gemini"] = GeminiAdaptor
if OpenAIAdaptor:
    ADAPTORS["openai"] = OpenAIAdaptor
if MarkdownAdaptor:
    ADAPTORS["markdown"] = MarkdownAdaptor
if LangChainAdaptor:
    ADAPTORS["langchain"] = LangChainAdaptor
if LlamaIndexAdaptor:
    ADAPTORS["llama-index"] = LlamaIndexAdaptor
if WeaviateAdaptor:
    ADAPTORS["weaviate"] = WeaviateAdaptor
if ChromaAdaptor:
    ADAPTORS["chroma"] = ChromaAdaptor
if FAISSHelpers:
    ADAPTORS["faiss"] = FAISSHelpers
if QdrantAdaptor:
    ADAPTORS["qdrant"] = QdrantAdaptor
if HaystackAdaptor:
    ADAPTORS["haystack"] = HaystackAdaptor
if PineconeAdaptor:
    ADAPTORS["pinecone"] = PineconeAdaptor
if MiniMaxAdaptor:
    ADAPTORS["minimax"] = MiniMaxAdaptor
if OpenCodeAdaptor:
    ADAPTORS["opencode"] = OpenCodeAdaptor
if KimiAdaptor:
    ADAPTORS["kimi"] = KimiAdaptor
if DeepSeekAdaptor:
    ADAPTORS["deepseek"] = DeepSeekAdaptor
if QwenAdaptor:
    ADAPTORS["qwen"] = QwenAdaptor
if OpenRouterAdaptor:
    ADAPTORS["openrouter"] = OpenRouterAdaptor
if RequestyAdaptor:
    ADAPTORS["requesty"] = RequestyAdaptor
if TeamoRouterAdaptor:
    ADAPTORS["teamorouter"] = TeamoRouterAdaptor
if StraitlyAdaptor:
    ADAPTORS["straitly"] = StraitlyAdaptor
if QuickSilverProAdaptor:
    ADAPTORS["quicksilverpro"] = QuickSilverProAdaptor
if LiteLLMAdaptor:
    ADAPTORS["litellm"] = LiteLLMAdaptor
if TogetherAdaptor:
    ADAPTORS["together"] = TogetherAdaptor
if FireworksAdaptor:
    ADAPTORS["fireworks"] = FireworksAdaptor
if IBMBobAdaptor:
    ADAPTORS["ibm-bob"] = IBMBobAdaptor
if AtlasAdaptor:
    ADAPTORS["atlas"] = AtlasAdaptor


def get_adaptor(platform: str, config: dict = None) -> SkillAdaptor:
    """
    Factory function to get platform-specific adaptor instance.

    Args:
        platform: Platform identifier (e.g., 'claude', 'gemini', 'openai', 'minimax',
                  'opencode', 'kimi', 'deepseek', 'qwen', 'openrouter', 'requesty',
                  'teamorouter', 'straitly', 'quicksilverpro', 'litellm', 'together',
                  'fireworks', 'markdown')
        config: Optional platform-specific configuration

    Returns:
        SkillAdaptor instance for the specified platform

    Raises:
        ValueError: If platform is not supported or not yet implemented

    Examples:
        >>> adaptor = get_adaptor('claude')
        >>> adaptor = get_adaptor('minimax')
        >>> adaptor = get_adaptor('gemini', {'api_version': 'v1beta'})
    """
    if platform not in ADAPTORS:
        available = ", ".join(ADAPTORS.keys())
        if not ADAPTORS:
            raise ValueError(
                f"No adaptors are currently implemented. Platform '{platform}' is not available."
            )
        raise ValueError(
            f"Platform '{platform}' is not supported or not yet implemented. Available platforms: {available}"
        )

    adaptor_class = ADAPTORS[platform]
    return adaptor_class(config)


def list_platforms() -> list[str]:
    """
    List all supported platforms.

    Returns:
        List of platform identifiers

    Examples:
        >>> list_platforms()
        ['claude', 'gemini', 'openai', 'minimax', 'markdown']
    """
    return list(ADAPTORS.keys())


def get_enhancement_platforms() -> list[str]:
    """
    List platforms whose adaptor supports AI-powered SKILL.md enhancement.

    Derived from each adaptor's ``supports_enhancement()`` so the set can never
    drift from the actual capability (unlike a hand-maintained list).

    Returns:
        Platform identifiers in registry order (e.g. ['claude', 'gemini',
        'openai', 'minimax', 'kimi', 'deepseek', ...])
    """
    platforms = []
    for name, adaptor_class in ADAPTORS.items():
        try:
            if adaptor_class().supports_enhancement():
                platforms.append(name)
        except Exception:
            # A broken/optional adaptor must not break target discovery.
            continue
    return platforms


def get_upload_platforms() -> list[str]:
    """
    List platforms whose adaptor performs a real upload/push.

    Derived from each adaptor's ``supports_upload()`` so the upload command's
    ``--target`` choices can never drift from the adaptors that actually upload
    (unlike a hand-maintained list).

    Returns:
        Platform identifiers in registry order.
    """
    platforms = []
    for name, adaptor_class in ADAPTORS.items():
        try:
            if adaptor_class().supports_upload():
                platforms.append(name)
        except Exception:
            continue
    return platforms


def is_platform_available(platform: str) -> bool:
    """
    Check if a platform adaptor is available.

    Args:
        platform: Platform identifier to check

    Returns:
        True if platform is available

    Examples:
        >>> is_platform_available('claude')
        True
        >>> is_platform_available('unknown')
        False
    """
    return platform in ADAPTORS


# Export public interface
__all__ = [
    "SkillAdaptor",
    "SkillMetadata",
    "get_adaptor",
    "list_platforms",
    "get_enhancement_platforms",
    "get_upload_platforms",
    "is_platform_available",
    "ADAPTORS",
]
