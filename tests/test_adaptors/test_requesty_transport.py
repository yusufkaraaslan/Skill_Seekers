"""Requesty CLI regression tests through the real SDK with offline HTTP transport."""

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
    skill = tmp_path / "requesty-test"
    (skill / "references").mkdir(parents=True)
    (skill / "SKILL.md").write_text("# Original instructions", encoding="utf-8")
    (skill / "references" / "guide.md").write_text(
        "# Reference sentinel\nExample documentation.", encoding="utf-8"
    )
    return skill


@pytest.fixture
def requesty_http(monkeypatch):
    """Inject a mock HTTP client so no SDK request can reach a live provider."""
    requests = []
    response = {"content": "# Enhanced instructions", "finish_reason": "stop"}

    def handle(request):
        body = json.loads(request.content)
        requests.append((request, body))
        return httpx.Response(
            200,
            json={
                "id": "requesty-offline-test",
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
        monkeypatch.setenv("REQUESTY_API_KEY", "requesty-offline-test-key")
        monkeypatch.setenv("OPENAI_API_KEY", "unrelated-openai-test-key")
        monkeypatch.setenv("OPENAI_BASE_URL", "https://unrelated.invalid/v1")
        yield requests, response


@pytest.mark.parametrize("model", [None, "anthropic/claude-sonnet-4-5"])
def test_enhance_cli_uses_requesty_key_endpoint_and_model(
    skill_dir, requesty_http, monkeypatch, model
):
    """Exercise target parsing, env-key lookup, SDK serialization and atomic save."""
    requests, _ = requesty_http
    argv = ["enhance", str(skill_dir), "--target", "requesty"]
    if model:
        argv.extend(["--model", model])
    monkeypatch.setattr(sys, "argv", argv)

    assert enhance_main() == 0

    assert len(requests) == 1
    request, body = requests[0]
    assert str(request.url) == "https://router.requesty.ai/v1/chat/completions"
    assert request.headers["authorization"] == "Bearer requesty-offline-test-key"
    assert body["model"] == (model or "openai/gpt-4o-mini")
    assert "Reference sentinel" in json.dumps(body["messages"])
    assert "Original instructions" in json.dumps(body["messages"])
    assert (skill_dir / "SKILL.md").read_text(encoding="utf-8") == "# Enhanced instructions"
    assert (skill_dir / "SKILL.md.backup").read_text(encoding="utf-8") == (
        "# Original instructions"
    )
    assert not (skill_dir / "SKILL.md.tmp").exists()


@pytest.mark.parametrize("content,finish_reason", [("# Partial", "length"), ("", "stop")])
def test_enhance_preserves_original_on_unusable_response(
    skill_dir, requesty_http, content, finish_reason
):
    """Empty or truncated provider output must not overwrite existing knowledge."""
    requests, response = requesty_http
    response.update(content=content, finish_reason=finish_reason)

    assert not get_adaptor("requesty").enhance(skill_dir, "requesty-offline-test-key")

    assert requests
    assert (skill_dir / "SKILL.md").read_text(encoding="utf-8") == "# Original instructions"
    assert not (skill_dir / "SKILL.md.backup").exists()


def test_package_is_local_and_upload_only_validates_instructions(
    skill_dir, requesty_http, tmp_path
):
    """Validation makes a chat call, without persisting a skill or reference files."""
    requests, _ = requesty_http
    adaptor = get_adaptor("requesty")
    package = adaptor.package(skill_dir, tmp_path / "packages")
    assert package.exists()
    assert not requests

    result = adaptor.upload(package, "requesty-offline-test-key")

    assert result["success"]
    assert result["skill_id"] is None
    assert len(requests) == 1
    request, body = requests[0]
    assert str(request.url) == "https://router.requesty.ai/v1/chat/completions"
    assert request.headers["authorization"] == "Bearer requesty-offline-test-key"
    assert body["model"] == "openai/gpt-4o-mini"
    assert "Original instructions" in json.dumps(body["messages"])
    assert "Reference sentinel" not in json.dumps(body["messages"])


def test_missing_credentials_stop_before_transport(skill_dir, requesty_http, tmp_path, monkeypatch):
    """The SDK must never receive uncredentialed instructions."""
    from skill_seekers.cli.upload_skill import upload_skill_api

    monkeypatch.delenv("REQUESTY_API_KEY", raising=False)
    requests, _ = requesty_http
    adaptor = get_adaptor("requesty")
    package = adaptor.package(skill_dir, tmp_path / "packages")
    ok, reason = upload_skill_api(package, target="requesty")
    assert not ok
    assert "REQUESTY_API_KEY" in reason
    assert not adaptor.upload(package, "   ")["success"]
    assert not adaptor.enhance(skill_dir, "")
    assert not requests


def test_chat_validation_is_not_publication(skill_dir, requesty_http, tmp_path, capsys):
    """A successful completion does not imply a hosted skill."""
    from skill_seekers.cli.upload_skill import upload_skill_api

    package = get_adaptor("requesty").package(skill_dir, tmp_path / "packages")
    ok, reason = upload_skill_api(package, target="requesty")
    assert ok and "Validation" in reason
    assert len(requesty_http[0]) == 1
    out = capsys.readouterr().out
    assert "No hosted skill" in out
    assert "now available" not in out


async def test_validation_report_is_explicit_in_mcp_and_cli(skill_dir, requesty_http):
    """The MCP JSON response wraps the CLI report, including the validation receipt."""
    pytest.importorskip("mcp")
    from skill_seekers.mcp.tools.packaging_tools import package_skill_tool

    args = {"skill_dir": str(skill_dir), "target": "requesty", "json_output": True}
    local = json.loads((await package_skill_tool({**args, "auto_upload": False}))[0].text)
    assert local["ok"] and local["upload_result"] is None
    assert not requesty_http[0]
    result = json.loads((await package_skill_tool({**args, "auto_upload": True}))[0].text)
    assert result["ok"] and result["uploaded"] is None
    assert result["upload_result"] == {"validated": True, "model": "openai/gpt-4o-mini"}
    assert len(requesty_http[0]) == 1
    text = (await package_skill_tool({**args, "auto_upload": True, "json_output": False}))[0].text
    assert "No hosted skill was created" in text
    assert "packaged and uploaded" not in text


async def test_package_opt_in_and_failure_report(skill_dir, requesty_http, monkeypatch):
    """Having a configured provider is independent from requesting a call."""
    pytest.importorskip("mcp")
    from skill_seekers.mcp import server_fastmcp

    args = {"skill_dir": str(skill_dir), "target": "requesty", "json_output": True}
    report = json.loads(await server_fastmcp.package_skill(**args))
    assert report["ok"] and report["uploaded"] is None and report["upload_result"] is None
    assert not requesty_http[0]

    monkeypatch.delenv("REQUESTY_API_KEY")
    failed = json.loads(await server_fastmcp.package_skill(**args, auto_upload=True))
    assert not failed["ok"] and failed["uploaded"] is False
    assert failed["package_path"] == report["package_path"]
    assert "REQUESTY_API_KEY" in failed["errors"][0]
    assert not requesty_http[0]


async def test_explicit_model_in_validation_receipt(skill_dir, requesty_http):
    """Return the exact model validated and avoid reporting publication."""
    pytest.importorskip("mcp")
    from skill_seekers.mcp import server_fastmcp

    receipt = json.loads(
        await server_fastmcp.package_skill(
            str(skill_dir),
            target="requesty",
            model="test/selected",
            auto_upload=True,
            json_output=True,
        )
    )
    assert receipt["ok"] and receipt["uploaded"] is None
    assert receipt["upload_result"] == {"validated": True, "model": "test/selected"}
    assert len(requesty_http[0]) == 1
    assert requesty_http[0][0][1]["model"] == "test/selected"
