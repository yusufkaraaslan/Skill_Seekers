"""TeamoRouter CLI regression tests through the real SDK with offline HTTP transport."""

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
    skill = tmp_path / "teamorouter-test"
    (skill / "references").mkdir(parents=True)
    (skill / "SKILL.md").write_text("# Original instructions", encoding="utf-8")
    (skill / "references" / "guide.md").write_text(
        "# Reference sentinel\nExample documentation.", encoding="utf-8"
    )
    return skill


@pytest.fixture
def teamorouter_http(monkeypatch):
    """Inject a mock HTTP client so no SDK request can reach a live provider."""
    requests = []
    response = {"content": "# Enhanced instructions", "finish_reason": "stop"}

    def handle(request):
        body = json.loads(request.content)
        requests.append((request, body))
        return httpx.Response(
            200,
            json={
                "id": "teamorouter-offline-test",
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
        monkeypatch.setenv("TEAMOROUTER_API_KEY", "teamorouter-offline-test-key")
        monkeypatch.setenv("OPENAI_API_KEY", "unrelated-openai-test-key")
        monkeypatch.setenv("OPENAI_BASE_URL", "https://unrelated.invalid/v1")
        yield requests, response


@pytest.mark.parametrize("model", [None, "glm-5.3"])
def test_enhance_cli_uses_teamorouter_key_endpoint_and_model(
    skill_dir, teamorouter_http, monkeypatch, model
):
    """Exercise target parsing, env-key lookup, SDK serialization and atomic save."""
    requests, _ = teamorouter_http
    argv = ["enhance", str(skill_dir), "--target", "teamorouter"]
    if model:
        argv.extend(["--model", model])
    monkeypatch.setattr(sys, "argv", argv)

    assert enhance_main() == 0

    assert len(requests) == 1
    request, body = requests[0]
    assert str(request.url) == "https://api.teamorouter.com/v1/chat/completions"
    assert request.headers["authorization"] == "Bearer teamorouter-offline-test-key"
    assert body["model"] == (model or "deepseek-v4-flash")
    assert "Reference sentinel" in json.dumps(body["messages"])
    assert "Original instructions" in json.dumps(body["messages"])
    assert (skill_dir / "SKILL.md").read_text(encoding="utf-8") == "# Enhanced instructions"
    assert (skill_dir / "SKILL.md.backup").read_text(encoding="utf-8") == (
        "# Original instructions"
    )
    assert not (skill_dir / "SKILL.md.tmp").exists()


@pytest.mark.parametrize("content,finish_reason", [("# Partial", "length"), ("", "stop")])
def test_enhance_preserves_original_on_unusable_response(
    skill_dir, teamorouter_http, content, finish_reason
):
    """Empty or truncated provider output must not overwrite existing knowledge."""
    requests, response = teamorouter_http
    response.update(content=content, finish_reason=finish_reason)

    assert not get_adaptor("teamorouter").enhance(skill_dir, "teamorouter-offline-test-key")

    assert requests
    assert (skill_dir / "SKILL.md").read_text(encoding="utf-8") == "# Original instructions"
    assert not (skill_dir / "SKILL.md.backup").exists()


def test_package_is_local_and_upload_only_validates_instructions(
    skill_dir, teamorouter_http, tmp_path
):
    """Validation makes a chat call, without persisting a skill or reference files."""
    requests, _ = teamorouter_http
    adaptor = get_adaptor("teamorouter")
    package = adaptor.package(skill_dir, tmp_path / "packages")
    assert package.exists()
    assert not requests

    result = adaptor.upload(package, "teamorouter-offline-test-key")

    assert result["success"]
    assert result["skill_id"] is None
    assert len(requests) == 1
    request, body = requests[0]
    assert str(request.url) == "https://api.teamorouter.com/v1/chat/completions"
    assert request.headers["authorization"] == "Bearer teamorouter-offline-test-key"
    assert body["model"] == "deepseek-v4-flash"
    assert "Original instructions" in json.dumps(body["messages"])
    assert "Reference sentinel" not in json.dumps(body["messages"])


async def test_mcp_gateway_delivery_is_explicit(skill_dir, teamorouter_http, monkeypatch):
    """Opt-in validation sends one request and returns the selected model."""
    pytest.importorskip("mcp")
    from skill_seekers.mcp import server_fastmcp
    from skill_seekers.cli.upload_skill import upload_skill_api

    requests, _ = teamorouter_http
    args = {
        "skill_dir": str(skill_dir),
        "target": "teamorouter",
        "json_output": True,
        "model": "example/chosen",
    }
    local = json.loads(await server_fastmcp.package_skill(**args))
    assert local["ok"] and local["uploaded"] is None
    assert not requests

    key = "TEAMOROUTER_API_KEY"
    with monkeypatch.context() as patch:
        patch.delenv(key)
        ok, reason = upload_skill_api(local["package_path"], target="teamorouter")
        assert not ok and key in reason
        assert not requests

    checked = json.loads(await server_fastmcp.package_skill(**args, auto_upload=True))
    assert checked["ok"] and checked["uploaded"] is None
    assert checked["upload_result"] == {"validated": True, "model": "example/chosen"}
    assert len(requests) == 1
    assert requests[0][1]["model"] == "example/chosen"
