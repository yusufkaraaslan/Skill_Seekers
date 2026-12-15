"""Task-oriented excerpt lookup in local documents and portable skills."""

import json
import sqlite3
import subprocess
import sys
from contextlib import closing

import pytest

from skill_seekers.cli.main import main
from skill_seekers.cli.skill_indexer import index_skill, populate_index
from skill_seekers.cli.skill_search import select_context


def test_local_lookup_quotes_sources_and_follows_edits(tmp_path, capsys):
    doc = tmp_path / "guide.md"
    doc.write_text("# Requests\n\nSet a timeout of 12 seconds.\n")
    assert main(["context", str(tmp_path), "How do I set a timeout?", "--json"]) == 0
    assert json.loads(capsys.readouterr().out) == [
        {
            "file": "guide.md",
            "heading": "Requests",
            "anchor": "requests",
            "content": doc.read_text().strip(),
            "truncated": False,
        }
    ]
    doc.write_text("The new timeout is 20 seconds.")
    assert main(["context", str(doc), "timeout"]) == 0
    assert capsys.readouterr().out == "[guide.md]\nThe new timeout is 20 seconds.\n"
    assert list(tmp_path.iterdir()) == [doc]


def test_skill_lookup_does_not_run_or_trust_installed_code(tmp_path, capsys):
    (tmp_path / "SKILL.md").write_text("# Entry\n\nSummary of retries.")
    refs = tmp_path / "references"
    refs.mkdir()
    assert main(["context", str(tmp_path), "retries"]) == 0
    assert "[SKILL.md#entry]" in capsys.readouterr().out
    (refs / "guide.md").write_text("# Limits\n\nUse five retries.")
    index_skill(tmp_path)
    (tmp_path / "scripts/search.py").write_text("raise RuntimeError('do not run me')")
    (tmp_path / "scripts/index.db").write_bytes(b"no longer a database")
    (refs / "guide.md").write_text("# Limits\n\nUse two retries.")
    assert main(["context", str(tmp_path), "retries"]) == 0
    assert capsys.readouterr().out == "[references/guide.md#limits]\n# Limits\n\nUse two retries.\n"


def test_tree_lookup_skips_ignored_hidden_and_dependency_files(tmp_path, capsys):
    (tmp_path / ".gitignore").write_text("private/\nnotes.md\n")
    for path in ("private/a.md", ".cache/a.md", "node_modules/a.md", ".draft.md", "notes.md"):
        doc = tmp_path / path
        doc.parent.mkdir(exist_ok=True)
        doc.write_text("needle")
    (tmp_path / "good.MD").write_text("needle")
    assert main(["context", str(tmp_path), "needle", "--json"]) == 0
    assert [hit["file"] for hit in json.loads(capsys.readouterr().out)] == ["good.MD"]


def test_tree_lookup_does_not_follow_symlinks(tmp_path, capsys):
    docs = tmp_path / "docs"
    docs.mkdir()
    private = tmp_path / "private"
    private.mkdir()
    (private / "guide.md").write_text("needle")
    try:
        (docs / "alias.md").symlink_to(private / "guide.md")
        (docs / "alias").symlink_to(private, target_is_directory=True)
    except OSError:
        pytest.skip("Symlinks are unavailable on this system")
    assert main(["context", str(docs), "needle", "--json"]) == 0
    assert json.loads(capsys.readouterr().out) == []


@pytest.mark.parametrize("query", ["", "???", "AND the", "Where can I purchase bananas?"])
def test_unmatched_query_returns_empty_json(tmp_path, capsys, query):
    (tmp_path / "index.md").write_text("# Reference\n\nCovers HTTP retries.")
    assert main(["context", str(tmp_path), query, "--json"]) == 0
    assert json.loads(capsys.readouterr().out) == []


@pytest.mark.parametrize("args", [["--limit", "0"], ["--max-chars", "-2"]])
def test_invalid_budget_is_an_error_on_stderr(tmp_path, capsys, args):
    assert main(["context", str(tmp_path), "request", "--json", *args]) == 2
    output = capsys.readouterr()
    assert not output.out
    assert "positive" in output.err


@pytest.mark.parametrize("source", ["missing", "document.txt"])
def test_invalid_source_is_an_error_on_stderr(tmp_path, capsys, source):
    (tmp_path / "document.txt").touch()
    assert main(["context", str(tmp_path / source), "request", "--json"]) == 2
    output = capsys.readouterr()
    assert not output.out
    assert source in output.err


def test_total_output_budget_includes_citations_and_separators(tmp_path, capsys):
    doc = tmp_path / "a.md"
    body = "# Fast\n\nTimeout\n\n# Slow\n\n" + "x" * 500 + "\nTimeout is 9 seconds.\n" + "y" * 500
    doc.write_text(body)
    args = ["context", str(doc), "timeout", "--max-chars", "140"]
    assert main(args) == 0
    text = capsys.readouterr().out
    assert len(text) <= 140
    assert "[a.md#fast]" in text and "[a.md#slow • excerpt]" in text
    assert "Timeout is 9 seconds" in text
    assert main([*args, "--json"]) == 0
    hits = json.loads(capsys.readouterr().out)
    assert [hit["truncated"] for hit in hits] == [False, True]
    assert all(hit["content"] in body for hit in hits)
    assert main(["context", str(doc), "timeout", "--max-chars", "1", "--json"]) == 0
    assert json.loads(capsys.readouterr().out) == []


def test_short_excerpts_keep_complete_commands_and_drop_partial_neighbors():
    code = "```bash\nrunner --verify -n 12\n```"
    source = "# Jobs\n\n" + "introductory text " * 20 + "\n\n" + code + "\n\n" + "notes " * 50
    with closing(sqlite3.connect(":memory:")) as connection:
        populate_index(connection, [("guide.md", source)])
        hit = select_context(connection, "verify", max_chars=78)[0]
        assert hit["truncated"] and code in hit["content"]
        assert hit["content"] in source
        note = select_context(connection, "notes", max_chars=75)[0]
        assert "```" not in note["content"]


def test_api_lookup_prioritizes_the_public_signature():
    module = """# API Reference: source_detector.py

**Source**: source_detector.py

## _detect_pdf(source)

Detect PDF source.

## detect(source)

Detect source type and determine which parser should handle this input.
"""
    with closing(sqlite3.connect(":memory:")) as connection:
        populate_index(connection, [("references/api_reference/source_detector.md", module)])
        assert (
            select_context(connection, "How can I detect a source type?")[0]["heading"]
            == "detect(source)"
        )


@pytest.mark.parametrize("fts", [False, True])
def test_query_script_works_without_package_and_matches_direct_lookup(
    tmp_path, capsys, monkeypatch, fts
):
    if not fts:
        monkeypatch.setattr("skill_seekers.cli.skill_indexer._create_fts_table", lambda _: False)
    (tmp_path / "SKILL.md").write_text("# Library")
    refs = tmp_path / "references"
    (refs / "tools").mkdir(parents=True)
    (refs / "tools/api.md").write_text("# Jobs\n\nThe HUD retains 200 jobs.")
    (refs / "other.md").write_text("# Legacy\n\nOlder jobs are discarded.")
    result = index_skill(tmp_path)
    if fts:
        assert result.fts_enabled
    question = "How many completed jobs does the HUD retain?"
    assert main(["context", str(tmp_path), question, "--limit", "1", "--json"]) == 0
    direct = json.loads(capsys.readouterr().out)
    assert direct[0]["file"] == "references/tools/api.md"
    assert "200" in direct[0]["content"]
    standalone = subprocess.run(
        [
            sys.executable,
            "-I",
            "-S",
            tmp_path / "scripts/search.py",
            question,
            "--context",
            "--category",
            "tools",
            "--json",
        ],
        capture_output=True,
        text=True,
        check=True,
        cwd=tmp_path.parent,
    )
    assert json.loads(standalone.stdout) == direct


def test_existing_portable_lookup_example_needs_no_extra_instructions(tmp_path):
    entry = tmp_path / "SKILL.md"
    instructions = '## Look up a limit\n\nRun `python scripts/search.py "timeout" --context`.\n'
    entry.write_text(instructions)
    (tmp_path / "references").mkdir()
    (tmp_path / "references/limits.md").write_text("# Timeout\n\nAllow ten seconds.")
    index_skill(tmp_path)
    assert entry.read_text() == instructions
    assert (tmp_path / "scripts/search.py").is_file()


def test_index_refresh_retires_only_generated_guidance(tmp_path):
    entry = tmp_path / "SKILL.md"
    entry.write_text("Reviewed instructions.\n")
    (tmp_path / "references").mkdir()
    guide = tmp_path / "references/guide.md"
    guide.write_text("# Setup\n")
    index_skill(tmp_path)
    entry.write_text(entry.read_text() + "\n## Notes\n\nKeep these.\n")
    guide.unlink()
    result = index_skill(tmp_path)
    assert not result.index_path.exists()
    assert not (tmp_path / "scripts/search.py").exists()
    assert entry.read_text() == "Reviewed instructions.\n\n## Notes\n\nKeep these.\n"


def test_index_refresh_preserves_custom_search_and_last_snapshot(tmp_path, monkeypatch):
    (tmp_path / "references").mkdir()
    (tmp_path / "references/guide.md").write_text("# Setup\n")
    result = index_skill(tmp_path)
    original = result.index_path.read_bytes()

    def fail_index(*_args, **_kwargs):
        raise OSError("Out of space")

    monkeypatch.setattr("skill_seekers.cli.skill_indexer.populate_index", fail_index)
    with pytest.raises(OSError, match="Out of space"):
        index_skill(tmp_path)
    assert result.index_path.read_bytes() == original
    script = tmp_path / "scripts/search.py"
    script.write_text("print('manual search')\n")
    with pytest.raises(ValueError, match="custom script"):
        index_skill(tmp_path)
    assert script.read_text() == "print('manual search')\n"
    assert result.index_path.read_bytes() == original


def test_user_index_page_notes_and_fenced_headings(tmp_path):
    refs = tmp_path / "references/documentation/overview"
    refs.mkdir(parents=True)
    (refs.parent / "documentation_index.json").write_text("{}")
    (refs / "index.md").write_text(
        "# Manual\n\n````md\n```\n# Sample\n```\n````\n## Login\n\nCredentials"
    )
    (refs / "intro.markdown").write_text("Notes about sessions.")
    (tmp_path / "SKILL.md").write_text("# Guide")
    result = index_skill(tmp_path)
    assert result.section_count == 3
    with closing(sqlite3.connect(result.index_path)) as connection:
        assert select_context(connection, "sessions")[0]["anchor"] == ""
        hit = select_context(connection, "Sample")[0]
        assert hit["anchor"] == "manual"
        assert "# Sample" in hit["content"]


def test_only_body_evidence_and_stable_duplicate_anchors():
    with closing(sqlite3.connect(":memory:")) as connection:
        populate_index(connection, [("test.md", "# Signal\n## Signal\n\nCheck retries here.")])
        hits = select_context(connection, "signal")
        assert [hit["anchor"] for hit in hits] == ["signal-1"]
        assert select_context(connection, "retries physics entropy") == []


def test_mirrors_do_not_repeat_the_same_excerpt():
    with closing(sqlite3.connect(":memory:")) as connection:
        populate_index(
            connection,
            [
                ("guide.md", "# Retries\n\nUse three retries."),
                ("mirror/guide.md", "# Retries\n\nUse three retries."),
                ("limits.md", "# Retries\n\nAllow five seconds between retries."),
            ],
        )
        hits = select_context(connection, "retries", limit=2)
        assert len({hit["content"] for hit in hits}) == 2


def test_current_instructions_beat_legacy_matches_without_hiding_history():
    with closing(sqlite3.connect(":memory:")) as connection:
        populate_index(
            connection,
            [
                ("archive/legacy/guide.md", "# Run tests\n\nLegacy tests run with nose."),
                ("guides/guide.md", "# Run tests\n\nRun the tests with pytest."),
            ],
        )
        assert select_context(connection, "How do I run tests?")[0]["file"] == "guides/guide.md"
        assert "nose" in select_context(connection, "legacy tests")[0]["content"]
        assert "nose" in select_context(connection, "nose")[0]["content"]


def test_fts_index_still_works_on_a_reader_without_the_fts_module():
    class NoFTSReader(sqlite3.Connection):
        def execute(self, sql, *args):
            if "FROM sections_fts" in sql:
                raise sqlite3.OperationalError("no such module: fts5")
            return super().execute(sql, *args)

    with closing(sqlite3.connect(":memory:", factory=NoFTSReader)) as connection:
        populate_index(connection, [("test.md", "# Retries\n\nSet retries to 5.")])
        assert "retries to 5" in select_context(connection, "retries")[0]["content"]
