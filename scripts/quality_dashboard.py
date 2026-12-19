"""Run the quality CLI for each skill and write a GitHub Actions job summary."""

import html
import json
import os
from pathlib import Path
import subprocess
import sys


def skill_directories(requested: str) -> list[Path]:
    """Resolve a manual selection or discover output directories in this checkout."""
    root = Path.cwd()
    if requested:
        directory = Path(requested).resolve()
        if not directory.is_relative_to(root) or not directory.is_dir():
            raise ValueError("Choose an existing skill directory in the checkout.")
        return [directory]
    if os.environ.get("GITHUB_EVENT_NAME") == "workflow_dispatch":
        raise ValueError("A manual run requires a skill directory.")

    output = root / "output"
    if not output.is_dir() or output.is_symlink():
        return []
    return sorted(path for path in output.iterdir() if path.is_dir() and not path.is_symlink())


def main() -> int:
    """Keep every report, including those that fail the quality gate."""
    with Path(os.environ["GITHUB_STEP_SUMMARY"]).open("a", encoding="utf-8") as summary:
        print("## Quality metrics\n", file=summary)
        try:
            threshold = float(os.environ.get("FAIL_THRESHOLD_INPUT") or "70")
            if not 0 <= threshold <= 100:
                raise ValueError
        except ValueError:
            print("The threshold must be a number from 0 to 100.", file=summary)
            return 1
        try:
            directories = skill_directories(os.environ.get("SKILL_DIR_INPUT", ""))
        except ValueError as error:
            print(error, file=summary)
            return 1
        if not directories:
            print(
                "No skill directories found in `output/`. No scores were calculated.", file=summary
            )
            return 0

        reports = Path(os.environ["RUNNER_TEMP"]) / "quality-reports"
        reports.mkdir()
        print(f"Minimum score of {threshold:g}/100\n", file=summary)
        print("| Skill | Score | Grade | Result |\n| --- | ---: | --- | --- |", file=summary)
        failed = False
        for index, directory in enumerate(directories, start=1):
            # Keep filenames independent of PR-controlled paths and artifact restrictions.
            report = reports / f"quality_{index:03d}.json"
            result = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "skill_seekers.cli.main",
                    "quality",
                    str(directory),
                    "--report",
                    "--output",
                    str(report),
                    # The CLI accepts a ten-point threshold and reports scores out of 100.
                    "--threshold",
                    str(threshold / 10),
                ],
                capture_output=True,
                text=True,
            )
            report.with_suffix(".txt").write_text(result.stdout + result.stderr, encoding="utf-8")
            name = html.escape(" ".join(directory.name.splitlines())).replace("|", "&#124;")
            if report.is_file():
                score = json.loads(report.read_text(encoding="utf-8"))["overall_score"]
                total = f"{score['total_score']:.1f}"
                grade = score["grade"]
                status = "PASS" if result.returncode == 0 else "FAIL"
            else:
                total, grade, status = "—", "—", "ERROR"
            print(f"| <code>{name}</code> | {total} | {grade} | {status} |", file=summary)
            failed |= status != "PASS"
    return int(failed)


if __name__ == "__main__":
    sys.exit(main())
