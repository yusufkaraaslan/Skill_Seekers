"""Creation, enhancement previews and installation as a single local workflow."""

import json
import re
import subprocess
import sys
from pathlib import Path
from urllib.parse import unquote

import pytest
import yaml

from skill_seekers.cli.adaptors.markdown import MarkdownAdaptor
from skill_seekers.cli.doc_scraper import DocToSkillConverter
from skill_seekers.cli.enhance_skill_local import LocalSkillEnhancer
from skill_seekers.cli.html_parsing import parse_html
from skill_seekers.cli.main import create_parser, main
from skill_seekers.cli.quality_checker import SkillQualityChecker
from skill_seekers.cli.quality_metrics import QualityAnalyzer
from skill_seekers.cli.unified_skill_builder import UnifiedSkillBuilder
from skill_seekers.cli.utils import read_reference_files


def _metadata(skill):
    return yaml.safe_load((skill / "SKILL.md").read_text(encoding="utf-8").split("---", 2)[1])


def test_docs_only_skill_has_portable_distinct_links_and_metadata(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    for name in ("guide-a/README.md", "guide-b/README.md", "Quick (start).md"):
        path = tmp_path / "docs" / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(f"# Guide for {name}\n\nRead {name} for setup.", encoding="utf-8")
    description = "Use for releases: compare #1 and #2"
    assert (
        main(
            [
                "create",
                "./docs",
                "--enhance-level",
                "0",
                "--name",
                "my_guides",
                "--description",
                description,
            ]
        )
        == 0
    )
    skill = tmp_path / "output/my_guides"
    assert _metadata(skill) == {"name": "my-guides", "description": description}
    md = (skill / "SKILL.md").read_text(encoding="utf-8")
    assert "Files Analyzed" not in md and str(tmp_path) not in md
    links = re.findall(r"\]\((references/[^)]+)\)", md)
    assert len(set(links)) == 3
    assert any("%20%28start%29" in link for link in links)
    assert len({(skill / unquote(link)).read_text() for link in links}) == 3
    assert not (skill / "references/dependencies").exists()
    assert not (tmp_path / ".agents").exists()
    assert MarkdownAdaptor()._build_skill_metadata(skill).description == description


def test_version_fields_survive_generated_yaml_and_legacy_yaml(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    docs = tmp_path / "docs"
    docs.mkdir()
    (docs / "setup.md").write_text("# Migration\n\nSet migration mode.")
    assert (
        main(
            [
                "create",
                "./docs",
                "--name",
                "updates",
                "--doc-version",
                "16.20",
                "--enhance-level",
                "0",
            ]
        )
        == 0
    )
    skill = tmp_path / "output/updates"
    assert _metadata(skill)["metadata"] == {"doc_version": "16.20"}
    assert MarkdownAdaptor()._build_skill_metadata(skill).doc_version == "16.20"
    (skill / "SKILL.md").write_text("---\nname: updates\ndoc_version: 16.20\n---\n")
    assert MarkdownAdaptor()._build_skill_metadata(skill).doc_version == "16.20"


@pytest.mark.parametrize("count", [1, 2])
def test_unified_local_guides_survive_create_and_cache_rebuild(tmp_path, monkeypatch, count):
    monkeypatch.chdir(tmp_path)
    config = {
        "name": "operations",
        "description": "Check retention: blue #1 and amber #2.",
        "sources": [],
        "index": True,
    }
    policies = ["Keep blue snapshots for 17 days.", "Keep amber backups for 9 days."][:count]
    for number, policy in enumerate(policies):
        path = tmp_path / str(number) / "guides"
        path.mkdir(parents=True)
        (path / "index.md").write_text(f"# Retention\n\n{policy}")
        config["sources"].append({"type": "local", "path": str(path)})
    (tmp_path / "config.json").write_text(json.dumps(config))
    skill = tmp_path / "custom"
    args = ["create", "config.json", "--output", str(skill), "--enhance-level", "0"]
    for flags in ([], ["--skip-scrape"]):
        assert main([*args, *flags]) == 0
        assert _metadata(skill)["description"] == config["description"]
        content = (skill / "SKILL.md").read_text()
        links = re.findall(r"\]\((references/local/[^)]+/index\.md)\)", content)
        assert len(set(links)) == count
        assert all(
            policy in (skill / link).read_text()
            for link, policy in zip(links, policies, strict=True)
        )
        result = subprocess.run(
            [sys.executable, "-IS", skill / "scripts/search.py", "blue snapshots", "--context"],
            check=True,
            capture_output=True,
            text=True,
        )
        assert policies[0] in result.stdout
        # Ensure a cached build recreates the links and the underlying files.
        (skill / "SKILL.md").unlink()
        for link in links:
            (skill / link).unlink()


def test_web_and_local_guides_keep_valid_frontmatter_and_distinct_links(tmp_path):
    web = tmp_path / "sources/test_docs"
    local = tmp_path / "data/local"
    for root in (web, local):
        (root / "references").mkdir(parents=True)
        (root / "references/guide.md").write_text(f"# Setup\n\nSource {root.name}")
    (web / "SKILL.md").write_text(
        "---\nname: web\ndescription: A guide\nmetadata:\n  version: '16.20'\n---\n\n"
        "# Guide\n\n## Reference Files\n\n- [Web](references/guide.md)\n"
    )
    config = {
        "name": "test",
        "description": "Search: web and local",
        "output_dir": str(tmp_path / "skill"),
    }
    data = {
        "documentation": [{"source_id": "test_docs", "refs_dir": str(web / "references")}],
        "local": [
            {
                "source_id": "notes",
                "refs_dir": str(local / "references"),
                "skill_md": "## Guides\n\n[Local](references/guide.md)",
            }
        ],
    }
    UnifiedSkillBuilder(config, data, cache_dir=str(tmp_path)).build()
    skill = tmp_path / "skill"
    assert _metadata(skill) == {
        "name": "test",
        "description": "Search: web and local",
        "metadata": {"version": "16.20"},
    }
    links = re.findall(r"\]\((references/[^)]+)\)", (skill / "SKILL.md").read_text())
    assert len(links) == 2
    assert {(skill / link).read_text().split()[-1] for link in links} == {"test_docs", "local"}


def test_build_install_and_rebuild_avoid_feedback_and_overwrites(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "guide.md").write_text("# Queues\n\nRetry timeouts with a delay.")
    out = tmp_path / "tmp-results/v1"
    args = [
        "create",
        ".",
        "--name",
        "queues",
        "--output",
        str(out),
        "--index",
        "--enhance-level",
        "0",
    ]
    assert main([*args, "--install-to", "codex"]) == 0
    installed = tmp_path / ".agents/skills/queues"
    entry = installed / "SKILL.md"
    content = entry.read_text(encoding="utf-8")
    assert content == (out / "SKILL.md").read_text(encoding="utf-8")
    assert "references/documentation/" in content
    assert "scripts/search.py" in content
    assert (installed / "scripts/index.db").exists()
    result = subprocess.run(
        [
            sys.executable,
            "-I",
            "-S",
            installed / "scripts/search.py",
            "How do I retry timeouts?",
            "--context",
            "--json",
        ],
        check=True,
        text=True,
        capture_output=True,
    )
    assert "Retry timeouts" in json.loads(result.stdout)[0]["content"]
    assert main(args) == 0
    assert (out / "SKILL.md").read_text(encoding="utf-8") == content
    assert len(list((out / "references").rglob("*.md"))) == 1
    entry.write_text("# Manually edited\n")
    assert main([*args, "--install-to", "codex"]) == 1
    assert entry.read_text() == "# Manually edited\n"


def test_rebuild_retires_deleted_sources_and_the_empty_search_tool(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    docs = tmp_path / "docs"
    docs.mkdir()
    guide = docs / "policy.md"
    guide.write_text("# Retention\n\nBlue snapshots last 17 days.")
    args = ["create", "./docs", "--name", "ops", "--index", "--enhance-level", "0", "--json"]
    assert main(args) == 0
    assert json.loads(capsys.readouterr().out)["index"]["sections"] == 1
    skill = tmp_path / "output/ops"
    guide.unlink()
    assert main(args) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["index"] is None and data["warnings"]
    assert not list((skill / "references").rglob("policy.md"))
    assert not (skill / "scripts/search.py").exists()
    assert not (skill / "scripts/index.db").exists()
    assert "scripts/search.py" not in (skill / "SKILL.md").read_text()
    assert main(["context", str(skill), "snapshots", "--json"]) == 0
    assert json.loads(capsys.readouterr().out) == []


def test_local_reindex_uses_the_existing_skill_and_preserves_edits(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    docs = tmp_path / "docs"
    docs.mkdir()
    (docs / "policy.md").write_text("# Retention\n\nKeep for 17 days.")
    args = ["create", "./docs", "--name", "ops", "--enhance-level", "0", "--json"]
    reindex = [*args, "--skip-scrape", "--index"]
    assert main(reindex) == 1
    assert json.loads(capsys.readouterr().out)["skill_dir"] is None
    assert main([*args, "--index"]) == 0
    capsys.readouterr()

    (docs / "policy.md").write_text("# Retention\n\nKeep for 31 days.")
    assert main(args) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["index"] is None and "--index" in result["warnings"][0]
    skill = tmp_path / "output/ops"
    assert main(["context", str(skill), "Retention", "--json"]) == 0
    assert "31 days" in json.loads(capsys.readouterr().out)[0]["content"]

    (skill / "SKILL.md").write_text("# Reviewed procedure\n")
    (docs / "policy.md").write_text("# Unreviewed change")
    assert main(reindex) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["index"]["sections"] == 1 and not result["warnings"]
    assert (skill / "SKILL.md").read_text().startswith("# Reviewed procedure")
    output = subprocess.check_output(
        [sys.executable, skill / "scripts/search.py", "Retention", "--context"], text=True
    )
    assert "31 days" in output


def test_rebuild_preserves_untracked_and_edited_notes_when_sources_change(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    docs = tmp_path / "docs"
    docs.mkdir()
    for name in ("edited", "removed", "updated"):
        (docs / f"{name}.md").write_text(f"# {name}\n\nOriginal.")
    args = ["create", "./docs", "--name", "notes", "--enhance-level", "0"]
    assert main(args) == 0
    folder = tmp_path / "output/notes/references/documentation/overview"
    (folder / "edited.md").write_text("User edited.")
    (folder / "manual.md").write_text("User added.")
    (docs / "edited.md").unlink()
    (docs / "removed.md").unlink()
    (docs / "updated.md").write_text("Updated instructions.")
    assert main(args) == 0
    assert (folder / "manual.md").read_text() == "User added."
    assert (folder / "edited.md").read_text() == "User edited."
    assert not (folder / "removed.md").exists()
    assert (folder / "updated.md").read_text() == "Updated instructions."


def test_dry_run_skips_local_analysis_ai_and_install(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "README.md").write_text("# Local\n\nEvidence")
    assert (
        main(
            [
                "create",
                ".",
                "--name",
                "local",
                "--dry-run",
                "--index",
                "--agent",
                "codex",
                "--install-to",
                "codex",
            ]
        )
        == 0
    )
    assert not (tmp_path / ".agents").exists()
    assert not (tmp_path / "output").exists()


def test_json_result_keeps_completed_build_when_install_is_blocked(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "guide.md").write_text("# Queues\n\nAlways retry timeouts.")
    args = [
        "create",
        ".",
        "--name",
        "Queue_Rules",
        "--enhance-level",
        "0",
        "--index",
        "--install-to",
        "codex",
        "--json",
    ]
    assert main(args) == 0
    built = json.loads(capsys.readouterr().out)
    assert built["ok"] and built["source_type"] == "local"
    assert (tmp_path / built["skill_dir"] / "SKILL.md").is_file()
    assert built["enhanced"] is None
    assert built["index"]["sections"] == 1
    assert (tmp_path / built["index"]["path"]).is_file()
    assert built["installed_dir"] == str(tmp_path / ".agents/skills/queue-rules")
    assert main(args) == 1
    failed = json.loads(capsys.readouterr().out)
    assert not failed["ok"] and failed["installed_dir"] is None
    assert failed["skill_dir"] == built["skill_dir"]
    assert "already installed" in failed["error"]


def test_create_json_preview_and_invalid_input(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    assert main(["create", ".", "--dry-run", "--json"]) == 0
    preview = json.loads(capsys.readouterr().out)
    assert preview["ok"] and preview["dry_run"] and preview["skill_dir"] is None
    assert main(["create", "--config", "absent.json", "--json"]) == 1
    error = json.loads(capsys.readouterr().out)
    assert not error["ok"] and "absent.json" in error["error"]
    assert not list(tmp_path.iterdir())


def test_unified_config_forwards_identity_and_ai_override_once(tmp_path, monkeypatch, capsys):
    from skill_seekers.cli import codebase_scraper

    monkeypatch.chdir(tmp_path)
    docs = tmp_path / "docs"
    docs.mkdir()
    (docs / "guide.md").write_text("# Delivery\n\nShip every Friday.")
    config = {
        "name": "original",
        "description": "The original description",
        "sources": [{"type": "local", "path": "./docs", "enhance_level": 2}],
        "index": True,
    }
    (tmp_path / "config.json").write_text(json.dumps(config))
    analyze = codebase_scraper.analyze_codebase
    calls = []

    def record_analysis(**options):
        print("Progress from converter")
        calls.append((options["enhance_level"], options["agent"]))
        return analyze(**options)

    monkeypatch.setattr(codebase_scraper, "analyze_codebase", record_analysis)
    args = [
        "create",
        "--config",
        "config.json",
        "--name",
        "friday",
        "--description",
        "Consult delivery policies",
        "--enhance-level",
        "0",
        "--agent",
        "codex",
        "--json",
    ]
    assert main(args) == 0
    output = capsys.readouterr()
    result = json.loads(output.out)
    assert "Progress from converter" in output.err
    assert result["ok"] and result["source_type"] == "config"
    assert result["index"]["sections"] == 1
    assert calls == [(0, "codex")]
    assert _metadata(tmp_path / result["skill_dir"]) == {
        "name": "friday",
        "description": "Consult delivery policies",
    }
    assert not (tmp_path / "output/original").exists()


def test_enhancement_agent_is_not_an_install_destination(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "README.md").write_text("# Local\n\nEvidence")
    assert main(["create", ".", "--name", "local", "--enhance-level", "0", "--agent", "codex"]) == 0
    assert not (tmp_path / ".agents").exists()
    assert (tmp_path / "output/local/SKILL.md").exists()


def test_create_help_has_all_options_on_request(capsys):
    with pytest.raises(SystemExit) as exit_info:
        main(["create", "--help"])
    assert exit_info.value.code == 0
    quick = capsys.readouterr().out
    assert "--install-to" in quick and "--help-all" in quick
    assert "--browser" not in quick
    assert main(["create", "--help-web"]) == 0
    assert "--browser" in capsys.readouterr().out
    assert main(["create", "--help-all"]) == 0
    assert "--html-path" in capsys.readouterr().out
    args = create_parser().parse_args(["create", "./docs", "--max-pages", "7"])
    assert args.max_pages == 7


def test_standalone_and_unified_create_accept_the_same_flags():
    for command in (["skill-seekers", "create"], ["skill-seekers-create"]):
        result = subprocess.run(
            [*command, "--help-video"], check=True, capture_output=True, text=True
        )
        assert "--whisper-model" in result.stdout


@pytest.mark.parametrize("fallback", [True, False])
def test_web_sections_are_searchable_and_use_real_reference_links(tmp_path, fallback):
    config = {"name": "sdk", "base_url": "https://example.com/", "version": "2.0.0"}
    converter = DocToSkillConverter(config, dry_run=True)
    converter.skill_dir = str(tmp_path)
    (tmp_path / "references").mkdir()
    html = """<title>SDK setup</title><main><h1>Options</h1><h2>Login</h2>
    <p>Pass the username for the login step.</p><h2>Timeouts</h2>
    <pre><code class="language-python">client.set_timeout(45)</code></pre></main>"""
    if fallback:
        page = converter._extract_html_as_markdown(html, config["base_url"])
    else:
        page = converter.extract_content(parse_html(html), config["base_url"])
    converter.create_reference_file("client", [page])
    converter.create_enhanced_skill_md({"client": [page]}, [])
    md = (tmp_path / "SKILL.md").read_text()
    assert "references/client.md" in md
    assert "getting_started" not in md
    assert _metadata(tmp_path)["metadata"] == {"version": "2.0.0"}
    ref = (tmp_path / "references/client.md").read_text()
    assert ref.index("#### Login") < ref.index("Pass the username") < ref.index("#### Timeouts")
    assert "client.set_timeout" in ref.split("#### Timeouts")[1]


def test_local_reference_previews_cover_the_tree_and_keep_a_hard_budget(tmp_path):
    for name in ("documentation/start.md", "github/issues.md", "pdf/end.md"):
        path = tmp_path / "references" / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("# " + name + "\n" + "content " * 500)
    refs = read_reference_files(tmp_path, max_chars=300, preview_limit=1000)
    assert len(refs) == 3
    assert {meta["source"] for meta in refs.values()} == {"documentation", "github", "pdf"}
    assert all(meta["truncated"] and len(meta["content"]) == 100 for meta in refs.values())
    assert read_reference_files(tmp_path, max_chars=0) == {}


def test_preview_file_cap_samples_across_sorted_paths(tmp_path, monkeypatch):
    monkeypatch.setattr("skill_seekers.cli.utils.MAX_REFERENCE_FILES", 3)
    refs = tmp_path / "references"
    refs.mkdir()
    for i in range(9):
        (refs / f"{i}.md").write_text(f"Guide number {i}")
    sampled = read_reference_files(tmp_path)
    assert list(sampled) == ["0.md", "4.md", "8.md"]


def test_preview_and_local_enhancer_find_nested_guides(tmp_path, capsys):
    (tmp_path / "SKILL.md").write_text("---\nname: project\ndescription: Read the guide\n---\n")
    for name in ("alpha", "zulu"):
        doc = tmp_path / f"references/documentation/{name}/guide.md"
        doc.parent.mkdir(parents=True)
        doc.write_text(f"# {name} guide\n\n" + "content " * 7000)
    assert main(["enhance", str(tmp_path), "--agent", "codex", "--dry-run"]) == 0
    assert "Reference files : 2" in capsys.readouterr().out
    prompt = LocalSkillEnhancer(tmp_path, agent="codex").create_enhancement_prompt()
    assert "references/documentation/alpha/guide.md" in prompt
    assert "references/documentation/zulu/guide.md" in prompt
    assert "description: Read the guide" in prompt
    assert "SKILL.md.backup" in prompt


def test_quality_checks_links_in_prose_and_decodes_paths(tmp_path):
    guide = tmp_path / "references/A B.md"
    guide.parent.mkdir()
    guide.write_text("# Setup")
    entry = tmp_path / "SKILL.md"
    entry.write_text(
        "# Entry\n\n[Guide](references/A%20B.md#setup)\n\n"
        "[Site](https://example.com)\n\n```md\n[Sample](fake.md)\n```\n"
    )
    assert QualityAnalyzer(tmp_path).analyze_accuracy() == 100
    guide.unlink()
    report = SkillQualityChecker(tmp_path).check_all()
    assert len([issue for issue in report.warnings if issue.category == "links"]) == 1
    analyzer = QualityAnalyzer(tmp_path)
    assert analyzer.analyze_accuracy() < 100
    assert "A%20B.md" in analyzer.metrics[-1].suggestions[0]


def test_print_dispatch_routes_to_all_guides_and_keeps_archive_separate(tmp_path, monkeypatch):
    guides = Path(__file__).parent / "fixtures/skill_workflow/guides"
    monkeypatch.chdir(tmp_path)
    assert main(["create", str(guides), "--name", "willow", "--enhance-level", "0"]) == 0
    skill = tmp_path / "output/willow"
    md = (skill / "SKILL.md").read_text()
    assert "references/documentation/archive/september.md" in md
    assert "Architecture" not in md
    report = SkillQualityChecker(skill).check_all()
    assert report.is_excellent
    assert any("6 of 6" in issue.message for issue in report.info)
    metrics = QualityAnalyzer(skill).generate_report()
    assert metrics.statistics["linked_reference_files"] == 6
    assert metrics.overall_score.completeness == 100


def test_checker_parses_yaml_and_scores_useful_links_instead_of_raw_length(tmp_path):
    entry = tmp_path / "SKILL.md"
    refs = tmp_path / "references"
    refs.mkdir()
    (refs / "guide.md").write_text("Check approval.")
    entry.write_text("---\nname: demo\ndescription: invalid: yaml\n---\n\n# Title")
    assert SkillQualityChecker(tmp_path).check_all().has_errors
    header = "---\nname: demo\ndescription: Verify approval\n---\n\n# Approval\n\n"
    entry.write_text(header + "Extra background. " * 70)
    verbose = QualityAnalyzer(tmp_path).generate_report()
    assert verbose.statistics["linked_reference_files"] == 0
    entry.write_text(header + "Read the [approval guide](references/guide.md) before dispatch.")
    short = QualityAnalyzer(tmp_path).generate_report()
    assert short.statistics["linked_reference_files"] == 1
    assert short.overall_score.completeness > verbose.overall_score.completeness
    assert SkillQualityChecker(tmp_path).check_all().is_excellent


def test_checker_distinguishes_purposeful_short_guidance_from_unlabeled_prose(tmp_path):
    entry = tmp_path / "SKILL.md"
    prose = "Ask the release owner for approval before deploying.\n"
    entry.write_text(prose)
    bare = SkillQualityChecker(tmp_path).check_all()
    assert any(issue.category == "enhancement" for issue in bare.warnings)
    entry.write_text("---\nname: review\ndescription: Check release approvals\n---\n\n" + prose)
    described = SkillQualityChecker(tmp_path).check_all()
    assert not any(issue.category == "enhancement" for issue in described.warnings)


def test_duplicate_module_names_keep_their_own_symbols_and_links(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    for package in ("client", "server"):
        path = tmp_path / "src" / package
        path.mkdir(parents=True)
        (path / "entry.py").write_text(f"def start_{package}():\n    return True\n")
    assert main(["create", "./src", "--name", "modules", "--enhance-level", "0"]) == 0
    skill = tmp_path / "output/modules"
    md = (skill / "SKILL.md").read_text(encoding="utf-8")
    matches = re.findall(r"\[(\w+)/entry.py\]\((references/api_reference/[^)]+)\)", md)
    assert len(matches) == 2
    assert len({path for _, path in matches}) == 2
    for package, path in matches:
        assert f"start_{package}" in (skill / path).read_text(encoding="utf-8")
        assert f"start_{package}" in md


def test_docs_with_a_nested_static_site_prioritize_guides(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    docs = tmp_path / "docs"
    site = docs / "diagrams/html"
    (site / "assets/js").mkdir(parents=True)
    (site / "assets/js/vendor.js").write_text("function draw() { return 1; }")
    for name in ("index", *(f"page{i}" for i in range(40))):
        (site / f"{name}.html").write_text("<html>diagram</html>")
    (docs / "README.md").write_text("# Start here")
    for i in range(22):
        (docs / f"background{i}.md").write_text(f"# Topic {i}")
    setup = docs / "getting-started"
    setup.mkdir()
    (setup / "01-install.md").write_text("# Install")
    (setup / "02-first-run.md").write_text("# First run")

    args = ["create", "./docs", "--name", "manual", "--enhance-level", "0"]
    assert main(args) == 0
    entry = tmp_path / "output/manual/SKILL.md"
    body = entry.read_text()
    assert "Codebase" not in body and "vendor.js" not in body
    assert "Start here" in _metadata(entry.parent)["description"]
    assert "Install" in _metadata(entry.parent)["description"]
    assert body.count("](references/documentation/") == 20
    assert "[Start here]" in body and "[Install]" in body and "[First run]" in body
    assert main([*args, "--file-patterns", "*.js"]) == 0
    assert "vendor.js" in entry.read_text()


def test_quick_preset_maps_files_and_respects_explicit_depth(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    src = tmp_path / "src"
    (src / "domain").mkdir(parents=True)
    (src / "domain/pricing.py").write_text("def price():\n    return 42\n")
    args = ["create", "./src", "--preset", "quick", "--name", "store", "--enhance-level", "0"]
    assert main([*args, "--index"]) == 0
    skill = tmp_path / "output/store"
    assert "source_map/files.md" in (skill / "SKILL.md").read_text()
    result = subprocess.run(
        [sys.executable, "-IS", skill / "scripts/search.py", "pricing", "--context"],
        text=True,
        capture_output=True,
        check=True,
    )
    assert "domain/pricing.py" in result.stdout
    assert not (skill / "references/dependencies").exists()
    assert main([*args, "--depth", "deep", "--index"]) == 0
    assert "references/api_reference/pricing.md" in (skill / "SKILL.md").read_text()
    assert not (skill / "references/source_map/files.md").exists()
    assert not (skill / "references/dependencies").exists()


def test_big_codebase_entry_includes_main_and_multiple_folders(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    src = tmp_path / "src"
    (src / "client").mkdir(parents=True)
    (src / "server").mkdir()
    for i in range(15):
        (src / f"client/task{i}.py").write_text("def handle():\n    pass\n")
    (src / "server/run.py").write_text("def serve():\n    pass\n")
    (src / "main.py").write_text("def main():\n    pass\n")
    assert (
        main(["create", "./src", "--preset", "standard", "--name", "app", "--enhance-level", "0"])
        == 0
    )
    md = (tmp_path / "output/app/SKILL.md").read_text()
    assert md.count("](references/api_reference/") == 12
    assert "[main.py]" in md and "[server/run.py]" in md
    assert "5 more modules" in md


def test_read_only_project_leaves_completed_skill_and_retry_command(tmp_path, monkeypatch):
    import errno

    from skill_seekers.cli.install_agent import install_to_agent

    monkeypatch.chdir(tmp_path)
    skill = tmp_path / "built skill"
    skill.mkdir()
    (skill / "SKILL.md").write_text("---\nname: lookup\n---\n")

    def read_only(*_args, **_kwargs):
        raise OSError(errno.EROFS, "Read-only file system")

    monkeypatch.setattr("pathlib.Path.mkdir", read_only)
    success, message = install_to_agent(skill, "codex")
    assert not success and "Read-only file system" in message
    assert "install-agent" in message and "--agent codex" in message
    assert "sudo" not in message and str(skill) in message
    assert (skill / "SKILL.md").exists()


def test_failed_copy_preserves_installed_skill(tmp_path, monkeypatch):
    from skill_seekers.cli.install_agent import install_to_agent

    monkeypatch.chdir(tmp_path)
    source = tmp_path / "demo"
    target = tmp_path / ".agents/skills/demo"
    source.mkdir()
    target.mkdir(parents=True)
    (source / "SKILL.md").write_text("new")
    (target / "SKILL.md").write_text("keep")

    def failed_copy(*_args, **_kwargs):
        raise OSError("copy failed")

    monkeypatch.setattr("shutil.copytree", failed_copy)
    success, message = install_to_agent(source, "codex", force=True)
    assert not success and "copy failed" in message
    assert (target / "SKILL.md").read_text() == "keep"


@pytest.mark.parametrize("restore_fails", [False, True])
def test_failed_swap_keeps_a_recoverable_installation(tmp_path, monkeypatch, restore_fails):
    from skill_seekers.cli.install_agent import install_to_agent

    monkeypatch.chdir(tmp_path)
    source = tmp_path / "demo"
    target = tmp_path / ".agents/skills/demo"
    source.mkdir()
    target.mkdir(parents=True)
    (source / "SKILL.md").write_text("replacement")
    (target / "SKILL.md").write_text("previous")
    rename = Path.rename

    def fail_swap(path, destination):
        if destination == target and (restore_fails or path.name == "skill"):
            raise OSError("swap failed")
        return rename(path, destination)

    monkeypatch.setattr(Path, "rename", fail_swap)
    success, message = install_to_agent(source, "codex", force=True)
    assert not success and "swap failed" in message
    if restore_fails:
        (target,) = target.parent.glob(".skill-seekers-*-previous")
        assert str(target) in message
    assert (target / "SKILL.md").read_text() == "previous"


def test_web_examples_span_topics_and_keep_interactive_transcripts(tmp_path):
    config = {"name": "sdk", "base_url": "https://example.com/"}
    converter = DocToSkillConverter(config, dry_run=True)
    converter.skill_dir = str(tmp_path)
    (tmp_path / "references").mkdir()
    html = """<title>Using the SDK</title><main>
    <h2>Connect</h2><pre>&gt;&gt;&gt; import client</pre>
    <pre>&gt;&gt;&gt; client.connect()</pre>
    <pre>&gt;&gt;&gt; client.connect(timeout=5)</pre>
    <h2>Disconnect</h2><pre>&gt;&gt;&gt; client.close()</pre></main>"""
    page = converter.extract_content(parse_html(html), config["base_url"])
    converter.create_reference_file("sdk", [page])
    converter.create_enhanced_skill_md({"sdk": [page]}, [])
    md = (tmp_path / "SKILL.md").read_text()
    assert "import client" not in md
    assert md.count("```pycon") == 2
    assert "**Connect**" in md and "**Disconnect**" in md
    assert ">>> client.connect()" in md and ">>> client.close()" in md
    reference = (tmp_path / "references/sdk.md").read_text()
    assert "client.connect(timeout=5)" in reference and "import client" in reference


def test_two_create_entry_points_agree_on_config_only_input(tmp_path, monkeypatch):
    config = tmp_path / "site.json"
    config.write_text(
        json.dumps({"base_url": "https://example.com/", "description": "Custom site"})
    )
    seen = {}

    class Preview:
        def run(self):
            return 0

    def get_converter(source_type, settings):
        seen.update(source_type=source_type, **settings)
        return Preview()

    monkeypatch.setattr("skill_seekers.cli.create_command.get_converter", get_converter)
    assert main(["create", "--config", str(config), "--dry-run"]) == 0
    assert seen["source_type"] == "web"
    assert seen["base_url"] == "https://example.com/"
    assert seen["description"] == "Custom site"
