"""Workspace creation, source suggestions, and accurate links to generated skills."""
# ruff: noqa: F811 -- pytest injects the imported fixture by name.

import io
import time
import zipfile

import pytest

from skill_seekers.web import registry, runner
from tests.test_web_api import workspace  # noqa: F401


@pytest.mark.parametrize(
    "source, expected",
    [
        ("https://docs.example.org/start", {"type": "docs", "name": "example"}),
        ("https://docs.example.org/install.html", {"type": "docs", "name": "example"}),
        ("owner/project", {"type": "github", "name": "project"}),
        ("https://github.com/owner/example.git", {"type": "github", "name": "example"}),
        ("./output/demo", {"type": "local", "name": "demo"}),
        ("guide.docx", {"type": "docx", "name": "guide"}),
        ("lesson.ipynb", {"type": "notebook", "name": "lesson"}),
    ],
)
def test_detect_uses_workspace_without_creating_jobs(workspace, source, expected):
    root, client = workspace
    if source in ("guide.docx", "lesson.ipynb"):
        (root / source).touch()
    response = client.post("/api/sources/detect", json={"input": source})
    assert response.json() == expected
    assert client.get("/api/jobs").json() == []


@pytest.mark.parametrize("source", ["", "--config", "./missing", "missing.pdf", "https://"])
def test_auto_rejects_invalid_sources_before_queueing(workspace, source):
    _, client = workspace
    entry = {"input": source}
    assert client.post("/api/sources/detect", json=entry).status_code == 400
    assert client.post("/api/create", json={"entries": [entry]}).status_code == 400
    assert client.get("/api/jobs").json() == []


@pytest.mark.parametrize("preset", ["quick", "standard", "comprehensive"])
def test_analysis_presets_only_reach_the_local_converter(preset):
    flags = {"preset": preset, "index": True}
    assert runner._create_flag_argv(flags, "local") == ["--index", "--preset", preset]
    for source_type in ("github", "docs", "config", "pdf"):
        assert "--preset" not in runner._create_flag_argv(flags, source_type)


def test_create_html_and_download_package_end_to_end(workspace):
    root, client = workspace
    (root / "guide.html").write_text(
        "<html><title>Orchard</title><body><main><h1>Harvest</h1>"
        "<p>Count the apples in a crate.</p></main></body></html>",
        encoding="utf-8",
    )
    result = client.post(
        "/api/create",
        json={
            "entries": [{"type": "auto", "input": "guide.html"}],
            "targets": ["claude"],
            # Older drafts supplied web and merge options for every source.
            "flags": {"enhance_level": 0, "rate_limit": "0.5", "merge_mode": "claude-enhanced"},
        },
    ).json()
    assert result["name"] == "guide"
    deadline = time.monotonic() + 30
    while True:
        job = client.get("/api/jobs").json()[0]
        if job["status"] not in {"running", "queued"} or time.monotonic() > deadline:
            break
        time.sleep(0.1)
    assert job["status"] == "done", job["log"]
    assert not any("not applicable" in line for line in job["log"])
    skill_id = registry.skill_id_for(root / "output" / "guide")
    assert job["meta"]["skillId"] == skill_id
    assert client.get(f"/api/skills/{skill_id}/detail").json()["sourceType"] == "html"
    index = job["downloadableArtifacts"][0]
    download = client.get(f"/api/jobs/{job['id']}/artifacts/{index}")
    assert download.status_code == 200
    with zipfile.ZipFile(io.BytesIO(download.content)) as archive:
        assert archive.testzip() is None
        assert "SKILL.md" in archive.namelist()


def test_preview_does_not_run_converters_or_replace_config(workspace, monkeypatch):
    root, _ = workspace
    config = root / "configs" / "guide-unified.json"
    config.parent.mkdir()
    config.write_text("keep")
    monkeypatch.setattr(runner, "_run_cli_main", lambda *_: pytest.fail("Unexpected build"))
    entries = [{"type": "html", "input": "./guide.html"}]
    for sources in (entries, [*entries, {"type": "docs", "input": "https://example.org"}]):
        assert (
            runner.run_create(
                {"name": "guide", "entries": sources, "cwd": str(root), "flags": {"dry_run": True}}
            )
            == 0
        )
    assert config.read_text() == "keep"
    assert not (root / "output" / "guide").exists()


def test_history_ignores_previews_and_other_outputs_with_identical_names(workspace, monkeypatch):
    from skill_seekers.web.jobs import Job, get_job_manager

    root, client = workspace
    skill_id = registry.skill_id_for(root / "output/demo")
    other_id = registry.skill_id_for(root / "elsewhere/demo")
    rows = [
        Job(key, "create", "demo", "", meta=meta, spec={"cwd": str(root), "name": "demo"})
        for key, meta in (
            ("preview", {"preview": True}),
            ("other", {"skillId": other_id}),
            ("build", {"skillId": skill_id}),
        )
    ]
    # Restore the real queue before the workspace fixture waits for workers.
    with monkeypatch.context() as scoped:
        scoped.setattr(get_job_manager(), "_jobs", rows)
        history = client.get(f"/api/skills/{skill_id}/history").json()
    assert [row["id"] for row in history] == ["build"]


def test_single_site_config_reaches_the_web_converter(workspace, monkeypatch):
    root, _ = workspace
    config = root / "orchard.json"
    config.write_text('{"base_url": "https://example.org/", "max_pages": 25}')
    calls = []

    def run_cli(module, argv):
        calls.append((module, argv))
        out = root / "output/orchard"
        out.mkdir()
        (out / "SKILL.md").write_text("# Orchard")
        return 0

    monkeypatch.setattr(runner, "_run_cli_main", run_cli)
    assert (
        runner.run_create(
            {
                "name": "orchard",
                "cwd": str(root),
                "entries": [{"type": "config", "input": "orchard.json"}],
                "flags": {"enhance_level": 0, "merge_mode": "rule-based"},
            }
        )
        == 0
    )
    [(module, args)] = calls
    assert module == "skill_seekers.cli.main"
    assert args[:4] == ["create", "https://example.org/", "--config", "orchard.json"]
    assert "--merge-mode" not in args


def test_explicit_source_type_and_workspace_name_suggestions(workspace):
    root, client = workspace
    (root / "api.json").write_text('{"openapi":"3.1.0"}')
    for entry, expected in [
        ({"type": "openapi", "input": "api.json"}, {"type": "openapi", "name": "api"}),
        (
            {"type": "docs", "input": "https://docs.example.org/guide"},
            {"type": "docs", "name": "example"},
        ),
        ({"input": "https://docs.example.org/install.html"}, {"type": "docs", "name": "example"}),
        ({"input": "https://api.example.org/openapi.json"}, {"type": "openapi", "name": "api"}),
    ]:
        assert client.post("/api/sources/detect", json=entry).json() == expected
    assert (
        client.post(
            "/api/create",
            json={
                "entries": [
                    {"type": "config", "input": "api.json"},
                    {"input": "https://example.org"},
                ]
            },
        ).status_code
        == 400
    )
    assert client.get("/api/jobs").json() == []


def test_manual_openapi_json_uses_declared_converter(workspace, monkeypatch):
    import json

    root, _ = workspace
    spec = root / "api.json"
    spec.write_text('{"openapi":"3.1.0"}')

    def check_source(_module, argv):
        assert argv[0] == "create"
        config = json.loads((root / argv[1]).read_text())
        assert config["sources"] == [{"type": "openapi", "path": str(spec)}]
        out = root / "output/api"
        out.mkdir()
        (out / "SKILL.md").write_text("# API")
        return 0

    monkeypatch.setattr(runner, "_run_cli_main", check_source)
    assert (
        runner.run_create(
            {
                "name": "api",
                "cwd": str(root),
                "entries": [{"type": "openapi", "input": str(spec)}],
            }
        )
        == 0
    )


def test_preview_acknowledgement_is_never_linked_as_a_build(workspace, monkeypatch):
    from skill_seekers.web.jobs import Job, get_job_manager

    _, client = workspace
    monkeypatch.setattr(
        get_job_manager(),
        "submit",
        lambda *args: Job("test", args[0], args[1], args[2], spec=args[3], meta=args[4]),
    )
    request = {"entries": [{"input": "https://docs.orchard.test/"}], "flags": {"dry_run": True}}
    response = client.post("/api/create", json=request).json()
    assert response["job"]["meta"] == {"preview": True}
    assert response["name"] == "orchard"
