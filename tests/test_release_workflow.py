"""Regression tests for tag validation and the release job permissions."""

import os
from pathlib import Path
import shutil
import subprocess
import sys

import pytest
import yaml

import skill_seekers

ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = yaml.safe_load((ROOT / ".github/workflows/release.yml").read_text(encoding="utf-8"))
JOBS = WORKFLOW["jobs"]


def test_release_privileges_stay_out_of_builds_and_pull_requests():
    build = JOBS["build"]
    assert build.get("permissions", WORKFLOW["permissions"]) == {"contents": "read"}
    assert "secrets." not in str(build)
    assert "environment" not in build

    verify = JOBS["verify"]
    assert verify["needs"] == "build"
    assert verify["permissions"] == {}
    assert "secrets." not in str(verify)
    assert "environment" not in verify
    assert "if" not in verify

    publish = JOBS["publish"]
    assert set(publish["needs"]) == {"build", "verify"}
    assert publish["environment"]["name"] == "pypi"
    assert publish["permissions"] == {"contents": "read"}
    release = JOBS["github-release"]
    assert set(release["needs"]) == {"build", "publish"}
    assert release["permissions"] == {"contents": "write"}
    for job in (publish, release):
        assert job["if"] == "github.event_name == 'push' && startsWith(github.ref, 'refs/tags/v')"
    for job in (verify, publish, release):
        assert "actions/checkout" not in str(job)
        downloads = [
            step
            for step in job["steps"]
            if step.get("uses", "").startswith("actions/download-artifact@")
        ]
        assert len(downloads) == 1
        assert downloads[0]["with"]["artifact-ids"] == "${{ needs.build.outputs.artifact_id }}"


def test_both_uv_installs_require_verified_wheels():
    for job in (JOBS["build"], JOBS["publish"]):
        install = next(s["run"] for s in job["steps"] if "uv.txt" in s.get("run", ""))
        for flag in ("--force-reinstall", "--only-binary=:all:", "--require-hashes"):
            assert flag in install
    assert "ref=$GITHUB_SHA" in str(JOBS["publish"])


def test_only_the_upload_step_receives_the_pypi_token():
    uploads = [s for s in JOBS["publish"]["steps"] if " publish " in s.get("run", "")]
    assert len(uploads) == 1
    upload = uploads[0]
    assert upload["env"] == {"UV_PUBLISH_TOKEN": "${{ secrets.PYPI_API_TOKEN }}"}
    assert str(WORKFLOW).count("secrets.") == 1
    assert "--token" not in upload["run"]
    assert "--trusted-publishing never" in upload["run"]


def run_build_step(name, cwd, tag, event="push"):
    """Run the workflow shell, keeping the triggering ref in the environment."""
    if not shutil.which("bash"):
        pytest.skip("The Ubuntu release runner uses bash")
    script = next(s["run"] for s in JOBS["build"]["steps"] if s.get("name") == name)
    return subprocess.run(
        ["bash", "-e", "-c", script],
        cwd=cwd,
        env={
            **os.environ,
            "PATH": str(Path(sys.executable).parent) + os.pathsep + os.environ["PATH"],
            "GITHUB_EVENT_NAME": event,
            "GITHUB_REF_NAME": tag,
            "RUNNER_TEMP": str(cwd),
        },
        text=True,
        capture_output=True,
    )


def test_release_version_must_match_on_tag_only():
    step = "Verify release version"
    tag = f"v{skill_seekers.__version__}"
    valid = run_build_step(step, ROOT, tag)
    assert valid.returncode == 0, valid.stderr
    mismatch = run_build_step(step, ROOT, tag + ".bad")
    assert mismatch.returncode != 0
    assert "Expected tag" in mismatch.stderr
    preview = run_build_step(step, ROOT, "123/merge", "pull_request")
    assert preview.returncode == 0, preview.stderr


def test_release_notes_match_one_version_and_preserve_the_last_line(tmp_path):
    (tmp_path / "release").mkdir()
    (tmp_path / "CHANGELOG.md").write_text(
        "## [2.0.1]\nNewest\n## [2.0.0] - Today\nTarget\n## [1.0.0]\nOldest\n",
        encoding="utf-8",
    )
    notes = tmp_path / "release/release_notes.md"
    for tag, expected in (
        ("v2.0.0", "## [2.0.0] - Today\nTarget\n"),
        ("v1.0.0", "## [1.0.0]\nOldest\n"),
        ("v3.0.0", "Release v3.0.0\n"),
    ):
        result = run_build_step("Extract release notes", tmp_path, tag)
        assert result.returncode == 0, result.stderr
        assert notes.read_text(encoding="utf-8") == expected
