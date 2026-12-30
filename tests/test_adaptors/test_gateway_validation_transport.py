"""Exercise chat validation and explicit gateway selection through the offline OpenAI SDK."""

import json
import sys

import pytest

from skill_seekers.cli.adaptors import get_adaptor
from skill_seekers.cli.enhance_command import main as enhance_main
from skill_seekers.cli.upload_skill import upload_skill_api

openai = pytest.importorskip("openai")
httpx = pytest.importorskip("httpx")


@pytest.fixture
def skill_dir(tmp_path):
    skill = tmp_path / "example"
    (skill / "references").mkdir(parents=True)
    (skill / "SKILL.md").write_text("# Local instructions", encoding="utf-8")
    (skill / "references" / "guide.md").write_text("Reference sentinel", encoding="utf-8")
    return skill


@pytest.fixture
def gateway_http(monkeypatch):
    requests = []
    reply = {
        "id": "offline",
        "object": "chat.completion",
        "created": 1,
        "model": "gpt-6.3-astra",
        "choices": [
            {
                "index": 0,
                "message": {"role": "assistant", "content": "# Ready"},
                "finish_reason": "stop",
            }
        ],
    }

    def handle(request):
        requests.append(request)
        return httpx.Response(200, json=reply)

    real_openai = openai.OpenAI
    with httpx.Client(transport=httpx.MockTransport(handle)) as http_client:

        def make_client(**kwargs):
            return real_openai(**kwargs, http_client=http_client)

        monkeypatch.setattr(openai, "OpenAI", make_client)
        monkeypatch.setenv("OPENAI_API_KEY", "unrelated-key")
        monkeypatch.setenv("OPENAI_BASE_URL", "https://unrelated.invalid/v1")
        yield requests, reply


@pytest.mark.parametrize("case", ["error_only", "error_with_choices", "empty_choices"])
def test_http_200_without_a_successful_completion_fails_validation(
    skill_dir, tmp_path, gateway_http, case
):
    """The SDK can return a completion object even when a gateway reports an error."""
    requests, reply = gateway_http
    if case == "error_only":
        reply.clear()
    if case == "empty_choices":
        reply["choices"] = []
    else:
        reply["error"] = {"message": "upstream echoed private data"}

    adaptor = get_adaptor("requesty")
    package = adaptor.package(skill_dir, tmp_path / "packages")
    result = adaptor.upload(package, "offline-fixture")

    assert len(requests) == 1
    assert not result["success"] and not result.get("validated")
    assert "Validation failed" in result["message"]
    assert "private data" not in result["message"]


def test_xindu_packaging_and_validation_use_only_the_selected_key(
    skill_dir, tmp_path, gateway_http, monkeypatch
):
    requests, reply = gateway_http
    reply["error"] = None
    monkeypatch.delenv("XINDU_API_KEY", raising=False)
    package = get_adaptor("xindu").package(skill_dir, tmp_path / "packages")
    ok, message = upload_skill_api(package, target="xindu")
    assert not ok and "XINDU_API_KEY" in message
    assert not requests

    monkeypatch.setenv("XINDU_API_KEY", "xindu-offline-key")
    ok, message = upload_skill_api(package, target="xindu")
    assert ok and message == "Validation successful"
    (request,) = requests
    assert str(request.url) == "https://xindu.xyz/v1/chat/completions"
    assert request.headers["authorization"] == "Bearer xindu-offline-key"
    body = json.loads(request.content)
    assert body["model"] == "gpt-6.3-astra"
    assert "Local instructions" in body["messages"][0]["content"]
    assert "Reference sentinel" not in json.dumps(body)


def test_xindu_enhancement_respects_model_override(skill_dir, gateway_http, monkeypatch):
    requests, _ = gateway_http
    monkeypatch.setenv("XINDU_API_KEY", "xindu-offline-key")
    monkeypatch.setattr(
        sys, "argv", ["enhance", str(skill_dir), "--target", "xindu", "--model", "gemini-4-argon"]
    )
    assert enhance_main() == 0
    (request,) = requests
    assert str(request.url) == "https://xindu.xyz/v1/chat/completions"
    assert request.headers["authorization"] == "Bearer xindu-offline-key"
    assert json.loads(request.content)["model"] == "gemini-4-argon"
    assert (skill_dir / "SKILL.md").read_text(encoding="utf-8") == "# Ready"
