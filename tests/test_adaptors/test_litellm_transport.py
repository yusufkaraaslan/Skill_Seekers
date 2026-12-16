"""LiteLLM adaptor + AgentClient provider tests.

Most tests install a stub ``litellm`` module that records ``completion()``
kwargs, so they run without the optional extra (CI installs no extras). The
last class drives the real SDK offline via ``mock_response`` when litellm is
installed.
"""

import json
import sys
import types
import zipfile
from types import SimpleNamespace

import pytest

from skill_seekers.cli.adaptors import get_adaptor, get_enhancement_platforms
from skill_seekers.cli.agent_client import AgentClient
from skill_seekers.cli.enhance_command import main as enhance_main
from skill_seekers.cli.litellm_client import LiteLLMClient

_ENV_VARS = (
    "ANTHROPIC_API_KEY",
    "ANTHROPIC_AUTH_TOKEN",
    "GOOGLE_API_KEY",
    "OPENAI_API_KEY",
    "MOONSHOT_API_KEY",
    "MINIMAX_API_KEY",
    "LITELLM_MODEL",
    "SKILL_SEEKER_MODEL",
    "SKILL_SEEKER_PROVIDER",
)


@pytest.fixture(autouse=True)
def clean_env(monkeypatch):
    for var in _ENV_VARS:
        monkeypatch.delenv(var, raising=False)


@pytest.fixture
def skill_dir(tmp_path):
    """Create a skill whose instructions and references can be distinguished."""
    skill = tmp_path / "litellm-test"
    (skill / "references").mkdir(parents=True)
    (skill / "SKILL.md").write_text("# Original instructions", encoding="utf-8")
    (skill / "references" / "guide.md").write_text(
        "# Reference sentinel\nExample documentation.", encoding="utf-8"
    )
    return skill


@pytest.fixture
def fake_litellm(monkeypatch):
    """Stub ``litellm`` that records completion() kwargs and returns an OpenAI-shaped reply."""
    calls = []
    response = {"content": "# Enhanced instructions", "finish_reason": "stop"}

    def completion(**kwargs):
        calls.append(kwargs)
        return SimpleNamespace(
            choices=[
                SimpleNamespace(
                    finish_reason=response["finish_reason"],
                    message=SimpleNamespace(role="assistant", content=response["content"]),
                )
            ]
        )

    module = types.ModuleType("litellm")
    module.completion = completion
    monkeypatch.setitem(sys.modules, "litellm", module)
    return calls, response


@pytest.fixture
def no_litellm(monkeypatch):
    """Make ``import litellm`` fail as if the optional extra were not installed."""
    monkeypatch.setitem(sys.modules, "litellm", None)


def _messages_text(call):
    return json.dumps(call["messages"])


class TestEnhanceCli:
    @pytest.mark.parametrize("model", [None, "vertex_ai/gemini-2.5-flash"])
    def test_enhance_needs_no_skill_seekers_key(self, skill_dir, fake_litellm, monkeypatch, model):
        """--target litellm works with only the routed provider's own credentials."""
        calls, _ = fake_litellm
        # A key for another provider must not leak into the LiteLLM call.
        monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-unrelated")
        argv = ["enhance", str(skill_dir), "--target", "litellm"]
        if model:
            argv.extend(["--model", model])
        monkeypatch.setattr(sys, "argv", argv)

        assert enhance_main() == 0

        assert len(calls) == 1
        call = calls[0]
        assert call["model"] == (model or "openai/gpt-4o-mini")
        assert "api_key" not in call  # LiteLLM reads the provider's env itself
        assert "api_base" not in call
        assert call["drop_params"] is True
        assert "Reference sentinel" in _messages_text(call)
        assert "Original instructions" in _messages_text(call)
        assert (skill_dir / "SKILL.md").read_text(encoding="utf-8") == "# Enhanced instructions"
        assert (skill_dir / "SKILL.md.backup").read_text(encoding="utf-8") == (
            "# Original instructions"
        )
        assert not (skill_dir / "SKILL.md.tmp").exists()

    def test_explicit_api_key_is_forwarded(self, skill_dir, fake_litellm, monkeypatch):
        calls, _ = fake_litellm
        monkeypatch.setattr(
            sys,
            "argv",
            ["enhance", str(skill_dir), "--target", "litellm", "--api-key", "sk-routed"],
        )

        assert enhance_main() == 0

        assert calls[0]["api_key"] == "sk-routed"

    @pytest.mark.parametrize("content,finish_reason", [("# Partial", "length"), ("", "stop")])
    def test_unusable_response_preserves_original(
        self, skill_dir, fake_litellm, content, finish_reason
    ):
        """Truncated or empty output must not overwrite existing knowledge."""
        calls, response = fake_litellm
        response.update(content=content, finish_reason=finish_reason)

        assert not get_adaptor("litellm").enhance(skill_dir, "")

        assert calls
        assert (skill_dir / "SKILL.md").read_text(encoding="utf-8") == "# Original instructions"
        assert not (skill_dir / "SKILL.md.backup").exists()


class TestPackageAndUpload:
    def test_package_is_local_and_records_model(self, skill_dir, fake_litellm, tmp_path):
        calls, _ = fake_litellm
        adaptor = get_adaptor("litellm", {"custom_model": "anthropic/claude-sonnet-4-5"})
        package = adaptor.package(skill_dir, tmp_path / "packages")

        assert package.name.endswith("-litellm.zip")
        assert not calls
        with zipfile.ZipFile(package) as zf:
            metadata = json.loads(zf.read("litellm_metadata.json"))
        assert metadata["platform"] == "litellm"
        assert metadata["model"] == "anthropic/claude-sonnet-4-5"

    def test_upload_validates_through_litellm_not_openai_sdk(
        self, skill_dir, fake_litellm, monkeypatch, tmp_path
    ):
        calls, _ = fake_litellm
        openai = pytest.importorskip("openai")

        def no_openai_client(**_kwargs):
            raise AssertionError("LiteLLM upload must not construct an OpenAI client")

        monkeypatch.setattr(openai, "OpenAI", no_openai_client)
        adaptor = get_adaptor("litellm", {"custom_model": "vertex_ai/gemini-2.5-flash"})
        package = adaptor.package(skill_dir, tmp_path / "packages")

        result = adaptor.upload(package, "")

        assert result["success"], result["message"]
        assert result["skill_id"] is None
        assert "LiteLLM vertex_ai/gemini-2.5-flash" in result["message"]
        call = calls[0]
        assert call["model"] == "vertex_ai/gemini-2.5-flash"
        assert "api_key" not in call
        assert call["drop_params"] is True
        assert "Original instructions" in _messages_text(call)
        assert "Reference sentinel" not in _messages_text(call)

    def test_upload_without_litellm_explains_install(self, skill_dir, no_litellm, tmp_path):
        pytest.importorskip("openai")
        adaptor = get_adaptor("litellm")
        package = adaptor.package(skill_dir, tmp_path / "packages")

        result = adaptor.upload(package, "")

        assert not result["success"]
        assert "skill-seekers[litellm]" in result["message"]

    def test_no_key_required(self):
        adaptor = get_adaptor("litellm")
        assert adaptor.requires_api_key() is False
        assert adaptor.validate_api_key("")
        assert get_adaptor("openai").requires_api_key() is True


class TestAgentClientProvider:
    def test_explicit_provider_needs_no_key(self, fake_litellm):
        client = AgentClient(mode="auto", provider="litellm")

        assert client.mode == "api"
        assert client.api_key is None
        assert client.api_protocol == "openai"
        assert isinstance(client.client, LiteLLMClient)

    def test_never_borrows_another_providers_key(self, fake_litellm, monkeypatch):
        calls, _ = fake_litellm
        monkeypatch.setenv("OPENAI_API_KEY", "sk-openai-unrelated")

        client = AgentClient(mode="api", provider="litellm", model="anthropic/claude-sonnet-4-5")
        client.call("hi")

        assert client.api_key is None
        assert "api_key" not in calls[0]

    def test_skill_seeker_provider_selects_litellm_for_all_callers(self, fake_litellm, monkeypatch):
        monkeypatch.setenv("SKILL_SEEKER_PROVIDER", "litellm")
        monkeypatch.setenv("OPENAI_API_KEY", "sk-openai-unrelated")

        client = AgentClient()

        assert client.provider == "litellm"
        assert client.mode == "api"
        assert client.api_key is None

    def test_call_forwards_system_temperature_and_timeout(self, fake_litellm):
        calls, _ = fake_litellm
        client = AgentClient(mode="api", provider="litellm", model="gemini/gemini-2.5-flash")

        assert client.call("hi", system="be brief", temperature=0.2, timeout=30) == (
            "# Enhanced instructions"
        )

        call = calls[0]
        assert call["model"] == "gemini/gemini-2.5-flash"
        assert call["messages"] == [
            {"role": "system", "content": "be brief"},
            {"role": "user", "content": "hi"},
        ]
        assert call["temperature"] == 0.2
        assert call["timeout"] == 30

    def test_missing_sdk_raises_in_api_mode(self, no_litellm):
        with pytest.raises(RuntimeError, match="litellm SDK is required"):
            AgentClient(mode="api", provider="litellm")

    def test_missing_sdk_falls_back_to_local_in_auto_mode(self, no_litellm):
        client = AgentClient(mode="auto", provider="litellm")
        assert client.mode == "local"


class TestLiteLLMClient:
    def test_blank_key_and_base_are_omitted(self, fake_litellm):
        """Blank values fall back to the provider's own env vars inside LiteLLM."""
        calls, _ = fake_litellm
        LiteLLMClient(api_key="  ", api_base="").chat.completions.create(model="m", messages=[])
        assert "api_key" not in calls[0]
        assert "api_base" not in calls[0]


class TestRegistry:
    def test_listed_for_enhancement(self):
        assert "litellm" in get_enhancement_platforms()


class TestRealSdkOffline:
    """Real litellm (when installed) with ``mock_response``: no network, real response objects."""

    @pytest.fixture
    def real_litellm(self, monkeypatch):
        litellm = pytest.importorskip("litellm")
        seen = []
        real_completion = litellm.completion

        def completion(**kwargs):
            seen.append(kwargs)
            return real_completion(**kwargs, mock_response="# Enhanced via real SDK")

        monkeypatch.setattr(litellm, "completion", completion)
        return seen

    def test_enhance_parses_real_model_response(self, skill_dir, real_litellm):
        assert get_adaptor("litellm").enhance(skill_dir, "") is True

        assert real_litellm[0]["drop_params"] is True
        assert (skill_dir / "SKILL.md").read_text(encoding="utf-8") == "# Enhanced via real SDK"

    def test_client_returns_openai_shaped_response(self, real_litellm):
        response = LiteLLMClient().chat.completions.create(
            model="anthropic/claude-sonnet-4-5", messages=[{"role": "user", "content": "ping"}]
        )
        assert response.choices[0].message.content == "# Enhanced via real SDK"
        assert response.choices[0].finish_reason == "stop"
