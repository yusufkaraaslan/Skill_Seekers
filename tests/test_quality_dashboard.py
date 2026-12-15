"""Exercise the dashboard with the installed CLI and Actions-style file paths."""

import json
import os
from pathlib import Path
import subprocess
import sys

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "quality_dashboard.py"


def run_dashboard(tmp_path, *, manual=None, threshold=""):
    """Run from a fresh checkout with the runner's output files outside it."""
    checkout = tmp_path / "repo"
    checkout.mkdir(exist_ok=True)
    summary = tmp_path / "summary.md"
    result = subprocess.run(
        [sys.executable, str(SCRIPT)],
        cwd=checkout,
        env={
            **os.environ,
            "GITHUB_EVENT_NAME": "pull_request" if manual is None else "workflow_dispatch",
            "GITHUB_STEP_SUMMARY": str(summary),
            "RUNNER_TEMP": str(tmp_path),
            "SKILL_DIR_INPUT": manual or "",
            "FAIL_THRESHOLD_INPUT": threshold,
        },
        text=True,
        capture_output=True,
    )
    assert summary.exists(), result.stderr
    return result.returncode, summary.read_text(encoding="utf-8")


def test_config_only_pr_reports_no_skills(tmp_path):
    code, summary = run_dashboard(tmp_path)
    assert code == 0
    assert "No skill directories" in summary
    assert not (tmp_path / "quality-reports").exists()


def test_manual_path_is_one_argument_and_threshold_uses_hundred_point_scale(tmp_path):
    directory = tmp_path / "repo" / "Sam's example & demo"
    directory.mkdir(parents=True)
    (directory / "SKILL.md").write_text("# Sample\n", encoding="utf-8")
    code, summary = run_dashboard(tmp_path, manual=directory.name, threshold="50")
    report = json.loads((tmp_path / "quality-reports/quality_001.json").read_text())
    assert report["skill_name"] == directory.name
    assert report["overall_score"]["total_score"] >= 50
    assert code == 0
    assert "PASS" in summary
    assert "Sam&#x27;s example &amp; demo" in summary
    assert not (directory / "quality_report.json").exists()


def test_failed_gate_still_reports_all_skills(tmp_path):
    for name in ("alpha", "second skill"):
        directory = tmp_path / "repo" / "output" / name
        directory.mkdir(parents=True)
        (directory / "SKILL.md").write_text("# Sample\n", encoding="utf-8")
    code, summary = run_dashboard(tmp_path)
    assert code == 1
    assert "70/100" in summary
    assert "alpha" in summary and "second skill" in summary
    assert summary.count("FAIL") == 2
    reports = tmp_path / "quality-reports"
    assert len(list(reports.glob("*.json"))) == 2
    assert len(list(reports.glob("*.txt"))) == 2


def test_unreadable_skill_does_not_hide_the_next_score(tmp_path):
    output = tmp_path / "repo" / "output"
    for name in ("broken", "working"):
        (output / name).mkdir(parents=True)
    (output / "broken" / "SKILL.md").write_bytes(b"\xff")
    (output / "working" / "SKILL.md").write_text("# Sample", encoding="utf-8")
    code, summary = run_dashboard(tmp_path, threshold="0")
    assert code == 1
    assert "ERROR" in summary and "PASS" in summary
    assert (tmp_path / "quality-reports/quality_001.txt").stat().st_size > 0
    assert (tmp_path / "quality-reports/quality_002.json").exists()


@pytest.mark.parametrize("manual", ["", "missing", ".."])
def test_invalid_manual_selection_fails(tmp_path, manual):
    code, summary = run_dashboard(tmp_path, manual=manual)
    assert code == 1
    assert "skill directory" in summary


@pytest.mark.parametrize("threshold", ["-1", "101", "nan", "bad"])
def test_invalid_threshold_fails_even_without_skills(tmp_path, threshold):
    code, summary = run_dashboard(tmp_path, threshold=threshold)
    assert code == 1
    assert "0 to 100" in summary
