"""QuickSilver Pro CLI regression tests through the real SDK with offline HTTP transport."""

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
    skill = tmp_path / "quicksilverpro-test"
    (skill / "references").mkdir(parents=True)
    (skill / "SKILL.md").write_text("# Original instructions", encoding="utf-8")
    (skill / "references" / "guide.md").write_text(
        "# Reference sentinel\nExample documentation.", encoding="utf-8"
    )
    return skill


@pytest.fixture
def quicksilverpro_http(monkeypatch):
    """Inject a mock HTTP client so no SDK request can reach a live provider."""
    requests = []
    response = {"content": "# Enhanced instructions", "finish_reason": "stop"}

    def handle(request):
        body = json.loads(request.content)
        requests.append((request, body))
        return httpx.Response(
            200,
            json={
                "id": "quicksilverpro-offline-test",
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
        monkeypatch.setenv("QUICKSILVERPRO_API_KEY", "quicksilverpro-offline-test-key")
        monkeypatch.setenv("OPENAI_API_KEY", "unrelated-openai-test-key")
        monkeypatch.setenv("OPENAI_BASE_URL", "https://unrelated.invalid/v1")
        yield requests, response


@pytest.mark.parametrize("model", [None, "glm-5.4"])
def test_enhance_cli_uses_quicksilverpro_key_endpoint_and_model(
    skill_dir, quicksilverpro_http, monkeypatch, model
):
    """Exercise target parsing, env-key lookup, SDK serialization and atomic save."""
    requests, _ = quicksilverpro_http
    argv = ["enhance", str(skill_dir), "--target", "quicksilverpro"]
    if model:
        argv.extend(["--model", model])
    monkeypatch.setattr(sys, "argv", argv)

    assert enhance_main() == 0

    assert len(requests) == 1
    request, body = requests[0]
    assert str(request.url) == "https://api.quicksilverpro.io/v1/chat/completions"
    assert request.headers["authorization"] == "Bearer quicksilverpro-offline-test-key"
    assert body["model"] == (model or "deepseek-v4.1-flash-1214")
    assert "Reference sentinel" in json.dumps(body["messages"])
    assert "Original instructions" in json.dumps(body["messages"])
    assert (skill_dir / "SKILL.md").read_text(encoding="utf-8") == "# Enhanced instructions"
    assert (skill_dir / "SKILL.md.backup").read_text(encoding="utf-8") == (
        "# Original instructions"
    )
    assert not (skill_dir / "SKILL.md.tmp").exists()


@pytest.mark.parametrize("content,finish_reason", [("# Partial", "length"), ("", "stop")])
def test_enhance_preserves_original_on_unusable_response(
    skill_dir, quicksilverpro_http, content, finish_reason
):
    """Empty or truncated provider output must not overwrite existing knowledge."""
    requests, response = quicksilverpro_http
    response.update(content=content, finish_reason=finish_reason)

    assert not get_adaptor("quicksilverpro").enhance(skill_dir, "quicksilverpro-offline-test-key")

    assert requests
    assert (skill_dir / "SKILL.md").read_text(encoding="utf-8") == "# Original instructions"
    assert not (skill_dir / "SKILL.md.backup").exists()


def test_package_is_local_and_upload_only_validates_instructions(
    skill_dir, quicksilverpro_http, tmp_path
):
    """Validation makes a chat call, without persisting a skill or reference files."""
    requests, _ = quicksilverpro_http
    adaptor = get_adaptor("quicksilverpro")
    package = adaptor.package(skill_dir, tmp_path / "packages")
    assert package.exists()
    assert not requests

    result = adaptor.upload(package, "quicksilverpro-offline-test-key")

    assert result["success"]
    assert result["skill_id"] is None
    assert len(requests) == 1
    request, body = requests[0]
    assert str(request.url) == "https://api.quicksilverpro.io/v1/chat/completions"
    assert request.headers["authorization"] == "Bearer quicksilverpro-offline-test-key"
    assert body["model"] == "deepseek-v4.1-flash-1214"
    assert "Original instructions" in json.dumps(body["messages"])
    assert "Reference sentinel" not in json.dumps(body["messages"])


async def test_packaged_model_reaches_opt_in_quicksilverpro_validation(
    skill_dir, quicksilverpro_http, monkeypatch
):
    """Preserve the selected model while keeping the package local by default."""
    pytest.importorskip("mcp")
    from skill_seekers.mcp import server_fastmcp
    from skill_seekers.cli.upload_skill import upload_skill_api

    requests, _ = quicksilverpro_http
    args = {
        "skill_dir": str(skill_dir),
        "target": "quicksilverpro",
        "model": "example/selected",
        "json_output": True,
    }
    local = json.loads(await server_fastmcp.package_skill(**args))
    assert local["ok"] and local["upload_result"] is None
    assert not requests
    with monkeypatch.context() as patch:
        patch.delenv("QUICKSILVERPRO_API_KEY")
        ok, reason = upload_skill_api(local["package_path"], target="quicksilverpro")
        assert not ok and "QUICKSILVERPRO_API_KEY" in reason
        assert not requests

    result = json.loads(await server_fastmcp.package_skill(**args, auto_upload=True))
    assert result["ok"] and result["uploaded"] is None
    assert result["upload_result"] == {"validated": True, "model": "example/selected"}
    assert len(requests) == 1
    request, body = requests[0]
    assert str(request.url) == "https://api.quicksilverpro.io/v1/chat/completions"
    assert body["model"] == "example/selected"


async def test_fastmcp_enhancement_uses_selected_gateway_model(skill_dir, quicksilverpro_http):
    """An agent can choose its API model without changing the server environment."""
    pytest.importorskip("mcp")
    from skill_seekers.mcp import server_fastmcp

    result = await server_fastmcp.enhance_skill(
        str(skill_dir), mode="api", target="quicksilverpro", model="example/agent-selected"
    )
    assert "❌" not in result
    requests, _ = quicksilverpro_http
    assert len(requests) == 1
    assert requests[0][1]["model"] == "example/agent-selected"
    assert (skill_dir / "SKILL.md").read_text(encoding="utf-8") == "# Enhanced instructions"
