"""Check Infron's CLI and MCP requests through an offline OpenAI SDK transport."""

import json
import sys
from zipfile import ZipFile

import pytest

from skill_seekers.cli.adaptors import get_adaptor
from skill_seekers.cli.enhance_command import main as enhance
from skill_seekers.cli.upload_skill import upload_skill_api

httpx = pytest.importorskip("httpx")
openai = pytest.importorskip("openai")


@pytest.fixture
def skill(tmp_path):
    root = tmp_path / "sample"
    (root / "references").mkdir(parents=True)
    (root / "SKILL.md").write_text("# Original", encoding="utf-8")
    (root / "references" / "notes.md").write_text("Reference marker", encoding="utf-8")
    return root


@pytest.fixture
def requests_sent(monkeypatch):
    """Capture SDK requests, including any accidental fallback to the OpenAI key."""
    calls = []

    def reply(request):
        body = json.loads(request.content)
        calls.append((request, body))
        return httpx.Response(
            200,
            json={
                "id": "offline",
                "object": "chat.completion",
                "created": 1,
                "model": body["model"],
                "choices": [
                    {
                        "index": 0,
                        "message": {"role": "assistant", "content": "# Revised"},
                        "finish_reason": "stop",
                    }
                ],
            },
        )

    monkeypatch.setenv("OPENAI_API_KEY", "unrelated")
    monkeypatch.setenv("OPENAI_BASE_URL", "https://other.invalid/v1")
    monkeypatch.setenv("INFRON_API_KEY", "infron-test-only")
    sdk = openai.OpenAI
    with httpx.Client(transport=httpx.MockTransport(reply)) as client:
        monkeypatch.setattr(openai, "OpenAI", lambda **kw: sdk(http_client=client, **kw))
        yield calls


def test_local_package_and_missing_key_never_send_instructions(skill, requests_sent, monkeypatch):
    monkeypatch.delenv("INFRON_API_KEY")
    package = get_adaptor("infron").package(skill, skill.parent)
    with ZipFile(package) as archive:
        config = json.loads(archive.read("infron_metadata.json"))
        assert config["api_base"] == "https://llm.onerouter.pro/v1"
        assert config["model"] == "openai/gpt-4o-mini"
    ok, reason = upload_skill_api(package, target="infron")
    assert not ok and "INFRON_API_KEY" in reason
    assert not requests_sent


@pytest.mark.parametrize("override", [None, "google/gemma-4-31b-it"])
def test_enhance_uses_infron_key_and_full_model_id(skill, requests_sent, monkeypatch, override):
    argv = ["enhance", str(skill), "--target", "infron"]
    if override:
        argv.extend(["--model", override])
    monkeypatch.setattr(sys, "argv", argv)
    assert enhance() == 0

    [(request, body)] = requests_sent
    assert str(request.url) == "https://llm.onerouter.pro/v1/chat/completions"
    assert request.headers["authorization"] == "Bearer infron-test-only"
    assert body["model"] == (override or "openai/gpt-4o-mini")
    assert "Reference marker" in json.dumps(body["messages"])
    assert (skill / "SKILL.md").read_text(encoding="utf-8") == "# Revised"
    assert (skill / "SKILL.md.backup").read_text(encoding="utf-8") == "# Original"


async def test_mcp_validation_sends_only_instructions_and_preserves_model(skill, requests_sent):
    pytest.importorskip("mcp")
    from skill_seekers.mcp.server_fastmcp import package_skill

    model = "google/gemma-4-31b-it"
    args = {"skill_dir": str(skill), "target": "infron", "model": model, "json_output": True}
    local = json.loads(await package_skill(**args))
    assert local["ok"] and local["upload_result"] is None
    assert not requests_sent

    result = json.loads(await package_skill(**args, auto_upload=True))
    assert result["ok"] and result["uploaded"] is None
    assert result["upload_result"] == {"validated": True, "model": model}
    [(request, body)] = requests_sent
    assert str(request.url) == "https://llm.onerouter.pro/v1/chat/completions"
    assert request.headers["authorization"] == "Bearer infron-test-only"
    assert body["model"] == model
    assert "# Original" in json.dumps(body["messages"])
    assert "Reference marker" not in json.dumps(body["messages"])
