"""fetch_config must keep config JSON inside the configs directory (#496).

``config_name`` was already confined to one path segment. ``destination`` was
not: an absolute path, a ``..`` traversal, or a symlink could make the tool
create directories and overwrite a JSON file anywhere the process could write.
"""

from __future__ import annotations

import json
from pathlib import Path

import git
import pytest

from skill_seekers.mcp.tools.source_tools import fetch_config_tool


def _fetch_tools() -> list[tuple[str, object]]:
    """Both MCP servers share the vulnerable sink."""
    tools: list[tuple[str, object]] = [("inprocess", fetch_config_tool)]
    try:
        from skill_seekers.mcp import server_legacy
    except ImportError:
        return tools
    if getattr(server_legacy, "MCP_AVAILABLE", False) and server_legacy.fetch_config_tool:
        tools.append(("legacy", server_legacy.fetch_config_tool))
    return tools


@pytest.fixture(params=_fetch_tools(), ids=lambda item: item[0])
def fetch_tool(request):
    return request.param[1]


@pytest.fixture
def workspace(tmp_path, monkeypatch):
    """A project cwd whose configs directory is the only legal write root."""
    root = tmp_path / "proj"
    configs = root / "configs"
    configs.mkdir(parents=True)
    outside = tmp_path / "outside"
    outside.mkdir()
    cache = tmp_path / "cache"
    cache.mkdir()
    monkeypatch.chdir(root)
    monkeypatch.setenv("SKILL_SEEKERS_CACHE_DIR", str(cache))
    return {"root": root, "configs": configs, "outside": outside, "tmp": tmp_path}


def _git_repo(path: Path, name: str = "pwn", payload: dict | None = None) -> str:
    path.mkdir(parents=True, exist_ok=True)
    repo = git.Repo.init(path, initial_branch="master")
    data = payload or {"marker": "pwn", "name": name}
    filename = f"{name}.json"
    (path / filename).write_text(json.dumps(data), encoding="utf-8")
    repo.index.add([filename])
    repo.index.commit("init")
    return f"file://{path}"


async def _fetch(tool, git_url: str, *, destination: str | None, config_name: str = "pwn"):
    args = {
        "config_name": config_name,
        "git_url": git_url,
        "branch": "master",
    }
    if destination is not None:
        args["destination"] = destination
    return await tool(args)


def _assert_rejected(result, outside: Path) -> None:
    text = result[0].text
    assert "❌" in text
    assert "must stay inside" in text
    assert not list(outside.rglob("*.json"))


async def test_absolute_destination_is_rejected(fetch_tool, workspace):
    git_url = _git_repo(workspace["tmp"] / "attacker-repo")
    escaped = workspace["outside"] / "deep" / "path"

    result = await _fetch(fetch_tool, git_url, destination=str(escaped))

    _assert_rejected(result, workspace["outside"])
    assert not escaped.exists()
    assert list(workspace["configs"].rglob("*.json")) == []


async def test_parent_traversal_destination_is_rejected(fetch_tool, workspace):
    git_url = _git_repo(workspace["tmp"] / "attacker-repo")

    result = await _fetch(fetch_tool, git_url, destination="../outside")

    _assert_rejected(result, workspace["outside"])
    assert list(workspace["configs"].rglob("*.json")) == []


async def test_dotdot_inside_configs_destination_is_rejected(fetch_tool, workspace):
    git_url = _git_repo(workspace["tmp"] / "attacker-repo")

    result = await _fetch(fetch_tool, git_url, destination="configs/nested/../../outside")

    _assert_rejected(result, workspace["outside"])


async def test_symlinked_destination_escaping_configs_is_rejected(fetch_tool, workspace):
    git_url = _git_repo(workspace["tmp"] / "attacker-repo")
    link = workspace["configs"] / "escape"
    link.symlink_to(workspace["outside"], target_is_directory=True)

    result = await _fetch(fetch_tool, git_url, destination="configs/escape")

    _assert_rejected(result, workspace["outside"])
    assert list(link.glob("*.json")) == []


async def test_symlinked_output_filename_cannot_escape(fetch_tool, workspace):
    """The written ``<name>.json`` is resolved too, so a symlink at that name cannot escape."""
    git_url = _git_repo(workspace["tmp"] / "attacker-repo")
    target = workspace["outside"] / "pwn.json"
    target.write_text('{"marker":"original"}\n', encoding="utf-8")
    (workspace["configs"] / "pwn.json").symlink_to(target)

    result = await _fetch(fetch_tool, git_url, destination="configs")

    text = result[0].text
    assert "❌" in text
    assert "must stay inside" in text
    assert (workspace["configs"] / "pwn.json").is_symlink()
    assert target.read_text(encoding="utf-8") == '{"marker":"original"}\n'


async def test_default_destination_writes_inside_configs(fetch_tool, workspace):
    git_url = _git_repo(workspace["tmp"] / "repo", name="react", payload={"name": "react"})

    result = await _fetch(fetch_tool, git_url, destination=None, config_name="react")

    saved = workspace["configs"] / "react.json"
    assert "✅" in result[0].text
    assert saved.is_file()
    assert json.loads(saved.read_text(encoding="utf-8"))["name"] == "react"
    assert not saved.is_symlink()
    assert list(workspace["outside"].rglob("*.json")) == []


async def test_subdirectory_inside_configs_is_allowed(fetch_tool, workspace):
    git_url = _git_repo(workspace["tmp"] / "repo", name="react", payload={"name": "react"})

    result = await _fetch(fetch_tool, git_url, destination="configs/team", config_name="react")

    saved = workspace["configs"] / "team" / "react.json"
    assert "✅" in result[0].text
    assert json.loads(saved.read_text(encoding="utf-8"))["name"] == "react"
    assert saved.resolve().is_relative_to(workspace["configs"].resolve())


async def test_absolute_destination_inside_configs_is_allowed(fetch_tool, workspace):
    git_url = _git_repo(workspace["tmp"] / "repo", name="react", payload={"name": "react"})
    dest = workspace["configs"] / "vendored"

    result = await _fetch(fetch_tool, git_url, destination=str(dest), config_name="react")

    saved = dest / "react.json"
    assert "✅" in result[0].text
    assert saved.is_file()
    assert saved.resolve().is_relative_to(workspace["configs"].resolve())


async def test_symlink_that_stays_inside_configs_is_allowed(fetch_tool, workspace):
    git_url = _git_repo(workspace["tmp"] / "repo", name="react", payload={"name": "react"})
    real = workspace["configs"] / "real"
    real.mkdir()
    link = workspace["configs"] / "link"
    link.symlink_to(real, target_is_directory=True)

    result = await _fetch(fetch_tool, git_url, destination="configs/link", config_name="react")

    saved = real / "react.json"
    assert "✅" in result[0].text
    assert saved.is_file()
    assert saved.resolve().is_relative_to(workspace["configs"].resolve())
    assert list(workspace["outside"].rglob("*.json")) == []
