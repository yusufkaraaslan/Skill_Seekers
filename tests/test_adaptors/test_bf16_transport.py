"""BF16 CLI and MCP regression tests through the real SDK with offline HTTP transport."""

import json
import sys

import pytest

from skill_seekers.cli.adaptors import get_adaptor
from skill_seekers.cli.enhance_command import main as enhance_main

openai = pytest.importorskip("openai")
httpx = pytest.importorskip("httpx")


@pytest.fixture
def skill_dir(tmp_path):
    """Create a skill whose instructions and references can be distinguished."""
    skill = tmp_path / "bf16-test"
    (skill / "references").mkdir(parents=True)
    (skill / "SKILL.md").write_text("# Original instructions", encoding="utf-8")
    (skill / "references" / "guide.md").write_text(
        "# Reference sentinel\nExample documentation.", encoding="utf-8"
    )
    return skill


@pytest.fixture
def bf16_http(monkeypatch):
    """Inject a mock HTTP client so no SDK request can reach a live provider."""
    requests = []
    response = {"content": "# Enhanced instructions", "finish_reason": "stop"}

    def handle(request):
        body = json.loads(request.content)
        requests.append((request, body))
        return httpx.Response(
            200,
            json={
                "id": "bf16-offline-test",
                "object": "chat.completion",
                "created": 1,
                "model": body["model"],
                "choices": [
                    {
                        "index": 0,
                        "message": {"role": "assistant", "content": response["content"]},
                        "finish_reason": response["finish_reason"],
                    }
                ],
            },
        )

    real_openai = openai.OpenAI
    with httpx.Client(transport=httpx.MockTransport(handle)) as http_client:

        def make_client(**kwargs):
            return real_openai(**kwargs, http_client=http_client)

        monkeypatch.setattr(openai, "OpenAI", make_client)
        monkeypatch.setenv("BF16_API_KEY", "bf16-offline-test-key")
        monkeypatch.setenv("OPENAI_API_KEY", "unrelated-openai-test-key")
        monkeypatch.setenv("OPENAI_BASE_URL", "https://unrelated.invalid/v1")
        yield requests, response


@pytest.mark.parametrize("model", [None, "zai-org/glm-5.3-uncensored"])
def test_enhance_cli_uses_bf16_key_endpoint_and_model(skill_dir, bf16_http, monkeypatch, model):
    """Exercise target parsing, env-key lookup, SDK serialization and atomic save."""
    requests, _ = bf16_http
    argv = ["enhance", str(skill_dir), "--target", "bf16"]
    if model:
        argv.extend(["--model", model])
    monkeypatch.setattr(sys, "argv", argv)

    assert enhance_main() == 0

    assert len(requests) == 1
    request, body = requests[0]
    assert str(request.url) == "https://api.bf16.ai/v1/chat/completions"
    assert request.headers["authorization"] == "Bearer bf16-offline-test-key"
    assert body["model"] == (model or "deepseek/deepseek-v4.1-flash-uncensored")
    assert "Reference sentinel" in json.dumps(body["messages"])
    assert "Original instructions" in json.dumps(body["messages"])
    assert (skill_dir / "SKILL.md").read_text(encoding="utf-8") == "# Enhanced instructions"
    assert (skill_dir / "SKILL.md.backup").read_text(encoding="utf-8") == "# Original instructions"
    assert not (skill_dir / "SKILL.md.tmp").exists()


@pytest.mark.parametrize("content,finish_reason", [("# Partial", "length"), ("", "stop")])
def test_enhance_preserves_original_on_unusable_response(
    skill_dir, bf16_http, content, finish_reason
):
    """Empty or truncated provider output must not overwrite existing knowledge."""
    requests, response = bf16_http
    response.update(content=content, finish_reason=finish_reason)

    assert not get_adaptor("bf16").enhance(skill_dir, "bf16-offline-test-key")

    assert requests
    assert (skill_dir / "SKILL.md").read_text(encoding="utf-8") == "# Original instructions"
    assert not (skill_dir / "SKILL.md.backup").exists()


def test_package_is_local_and_upload_only_validates_instructions(skill_dir, bf16_http, tmp_path):
    """Validation makes a chat call, without persisting a skill or reference files."""
    requests, _ = bf16_http
    adaptor = get_adaptor("bf16")
    package = adaptor.package(skill_dir, tmp_path / "packages")
    assert package.exists()
    assert not requests

    result = adaptor.upload(package, "bf16-offline-test-key")

    assert result["success"]
    assert result["skill_id"] is None
    assert result["validated"] is True
    assert result["model"] == "deepseek/deepseek-v4.1-flash-uncensored"
    assert len(requests) == 1
    request, body = requests[0]
    assert str(request.url) == "https://api.bf16.ai/v1/chat/completions"
    assert request.headers["authorization"] == "Bearer bf16-offline-test-key"
    assert body["model"] == "deepseek/deepseek-v4.1-flash-uncensored"
    assert "Original instructions" in json.dumps(body["messages"])
    assert "Reference sentinel" not in json.dumps(body["messages"])


async def test_packaged_model_reaches_opt_in_bf16_validation(skill_dir, bf16_http, monkeypatch):
    """Preserve the selected model while keeping the package local by default."""
    pytest.importorskip("mcp")
    from skill_seekers.cli.upload_skill import upload_skill_api
    from skill_seekers.mcp import server_fastmcp

    requests, _ = bf16_http
    selected_model = "deepseek/deepseek-v4.1-flash-uncensored-fast"
    args = {
        "skill_dir": str(skill_dir),
        "target": "bf16",
        "model": selected_model,
        "json_output": True,
    }
    local = json.loads(await server_fastmcp.package_skill(**args))
    assert local["ok"] and local["upload_result"] is None
    assert not requests
    with monkeypatch.context() as patch:
        patch.delenv("BF16_API_KEY")
        ok, reason = upload_skill_api(local["package_path"], target="bf16")
        assert not ok and "BF16_API_KEY" in reason
        assert not requests

    result = json.loads(await server_fastmcp.package_skill(**args, auto_upload=True))
    assert result["ok"] and result["uploaded"] is None
    assert result["upload_result"] == {"validated": True, "model": selected_model}
    assert len(requests) == 1
    request, body = requests[0]
    assert str(request.url) == "https://api.bf16.ai/v1/chat/completions"
    assert body["model"] == selected_model


async def test_fastmcp_enhancement_uses_selected_gateway_model(skill_dir, bf16_http):
    """An agent can choose its API model without changing the server environment."""
    pytest.importorskip("mcp")
    from skill_seekers.mcp import server_fastmcp

    selected_model = "moonshotai/kimi-k3.1-pro-uncensored"
    result = await server_fastmcp.enhance_skill(
        str(skill_dir), mode="api", target="bf16", model=selected_model
    )
    assert "❌" not in result
    requests, _ = bf16_http
    assert len(requests) == 1
    assert requests[0][1]["model"] == selected_model
    assert (skill_dir / "SKILL.md").read_text(encoding="utf-8") == "# Enhanced instructions"
