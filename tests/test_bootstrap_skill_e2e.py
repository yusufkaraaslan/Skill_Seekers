"""End-to-end bootstrap checks using one isolated sample project per session.

Run with pytest tests/test_bootstrap_skill_e2e.py -v. Requires Python, bash and Git.
"""

from pathlib import Path

import pytest


@pytest.fixture
def project_root():
    """Get project root directory."""
    return Path(__file__).parent.parent


@pytest.fixture
def run_bootstrap(bootstrap_artifact):
    """Return the session's completed real bootstrap run."""
    return lambda: bootstrap_artifact[0]


@pytest.fixture
def output_skill_dir(bootstrap_artifact):
    """Isolated output, never the developer's output/ directory."""
    return bootstrap_artifact[1]


@pytest.mark.e2e
class TestBootstrapSkillE2E:
    """End-to-end tests for bootstrap skill"""

    def test_diff_bootstrap_skills(self, project_root, tmp_path):
        """Compare committed snapshots without checking them out over local edits."""
        import os
        import sys

        import git

        from tests.subprocess_helpers import run_process_tree

        repo = git.Repo.init(tmp_path)
        service = tmp_path / "service.py"
        service.write_text("def query(): return 1\n")
        (tmp_path / "legacy.py").write_text("def fetch(): return 1\n")
        repo.index.add(["service.py", "legacy.py"])
        repo.index.commit("Original API")
        repo.create_tag("v1")

        repo.index.remove(["legacy.py"], working_tree=True)
        service.write_text("def query(key: str): return key\n")
        (tmp_path / "db.py").write_text("class DatabaseSingleton:\n    pass\n")
        (tmp_path / "config.json").write_text('{"port": 8000, "debug": false}')
        repo.index.add(["service.py", "db.py", "config.json"])
        head = repo.index.commit("Replace legacy backend")
        service.write_text("uncommitted work\n")

        script = project_root / "scripts/diff_bootstrap_skills.sh"
        result = run_process_tree(
            ["bash", str(script), "v1", "HEAD"],
            cwd=tmp_path,
            env={**os.environ, "PYTHON": sys.executable},
            timeout=60,
        )
        assert result.returncode == 0, result.stderr
        assert "Patterns: 0 -> 1 (+1)" in result.stdout
        assert "Settings: 0 -> 2 (+2)" in result.stdout
        assert "+ db.md" in result.stdout
        assert "- legacy.md" in result.stdout
        assert "~ service.md" in result.stdout
        assert repo.head.commit == head
        assert not repo.head.is_detached
        assert service.read_text() == "uncommitted work\n"
        assert not repo.untracked_files

    def test_diff_bootstrap_checks_both_revisions_before_building(self, project_root, tmp_path):
        import os

        import git

        from tests.subprocess_helpers import run_process_tree

        repo = git.Repo.init(tmp_path)
        repo.index.commit("Initial commit")
        script = project_root / "scripts/diff_bootstrap_skills.sh"
        result = run_process_tree(
            ["bash", str(script), "HEAD", "missing-tag"],
            cwd=tmp_path,
            env={**os.environ, "PYTHON": "must-not-run"},
            timeout=10,
        )
        assert result.returncode != 0
        assert result.stderr.strip() == "Unknown revision: missing-tag"
        assert not result.stdout

    def test_bootstrap_creates_output_structure(self, run_bootstrap, output_skill_dir):
        """Verify bootstrap creates correct directory structure"""
        result = run_bootstrap()

        assert result.returncode == 0, f"Bootstrap failed: {result.stderr}"
        assert output_skill_dir.exists(), "Output directory not created"
        assert (output_skill_dir / "SKILL.md").exists(), "SKILL.md not created"
        assert (output_skill_dir / "SKILL.md").stat().st_size > 0, "SKILL.md is empty"

    def test_bootstrap_prepends_header(self, run_bootstrap, output_skill_dir):
        """Verify header template prepended to SKILL.md"""
        result = run_bootstrap()
        assert result.returncode == 0

        content = (output_skill_dir / "SKILL.md").read_text()

        # Check header sections present
        assert "## Prerequisites" in content, "Missing Prerequisites section"
        assert "pip install skill-seekers" in content, "Missing install instruction"
        assert "## Commands" in content, "Missing Commands section"

    def test_bootstrap_validates_yaml_frontmatter(self, run_bootstrap, output_skill_dir):
        """Verify generated SKILL.md has valid YAML frontmatter"""
        result = run_bootstrap()
        assert result.returncode == 0

        content = (output_skill_dir / "SKILL.md").read_text()

        # Check frontmatter structure
        assert content.startswith("---"), "Missing frontmatter start"

        # Find closing delimiter
        lines = content.split("\n")
        closing_found = False
        for _i, line in enumerate(lines[1:], 1):
            if line.strip() == "---":
                closing_found = True
                break

        assert closing_found, "Missing frontmatter closing delimiter"

        # Check required fields
        assert "name:" in content[:500], "Missing name field"
        assert "description:" in content[:500], "Missing description field"

    def test_bootstrap_routes_to_sample_code_and_docs(self, run_bootstrap, output_skill_dir):
        """Check the generated body contains usable project evidence after the standard header."""
        assert run_bootstrap().returncode == 0
        content = (output_skill_dir / "SKILL.md").read_text()
        expected = {
            "references/api_reference/service.md": "operation_0(value: str)",
            "references/api_reference/test_service.md": "test_normalize()",
            "references/documentation/overview/README.md": "Sample service",
        }
        for path, evidence in expected.items():
            assert f"]({path})" in content
            assert evidence in (output_skill_dir / path).read_text()
        assert len(content.splitlines()) < 2000

    def test_skill_installable_to_claude(self, output_skill_dir, tmp_path, monkeypatch):
        """A generated skill is installed as files, not as a Python package."""
        from skill_seekers.web.installer import install_skill_to_cli

        monkeypatch.setenv("HOME", str(tmp_path))
        import skill_seekers.web.paths as paths

        monkeypatch.setattr(paths, "UI_STATE_DIR", tmp_path / "ui-state")
        monkeypatch.setattr(paths, "TRASH_DIR", tmp_path / "trash")
        monkeypatch.setattr(paths, "MARKET_CACHE_DIR", tmp_path / "market")
        installed = install_skill_to_cli(output_skill_dir, "claude")
        assert (installed / "SKILL.md").read_bytes() == (output_skill_dir / "SKILL.md").read_bytes()
        assert (installed / "references").is_dir()

    def test_skill_packageable_with_adaptors(self, run_bootstrap, output_skill_dir, tmp_path):
        """Verify bootstrap output works with all platform adaptors"""
        result = run_bootstrap()
        assert result.returncode == 0

        # Try to package with claude adaptor (simplest)
        from skill_seekers.cli.adaptors import get_adaptor

        adaptor = get_adaptor("claude")

        # Should be able to package without errors
        try:
            package_path = adaptor.package(
                skill_dir=output_skill_dir,  # Path object, not str
                output_path=tmp_path,  # Path object, not str
            )

            assert Path(package_path).exists(), "Package not created"
            assert Path(package_path).stat().st_size > 0, "Package is empty"
        except Exception as e:
            pytest.fail(f"Packaging failed: {e}")
