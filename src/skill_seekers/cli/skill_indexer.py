"""Build a lightweight, portable search index for generated skills.

The generated query script deliberately depends only on :mod:`sqlite3`, so an
agent can search a skill without having Skill Seekers installed.  The feature
is opt-in because SQLite database bytes are not stable across SQLite versions.
"""

from __future__ import annotations

import logging
import re
import sqlite3
from collections.abc import Iterable
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path
from tempfile import TemporaryDirectory

from skill_seekers.cli.utils import reference_paths

logger = logging.getLogger(__name__)

_HEADING_RE = re.compile(r"^(#{1,6})\s+(.+?)(?:\s+#+)?\s*$")
_FENCE_RE = re.compile(r"^\s{0,3}(`{3,}|~{3,})\s*([^\s`]*)")
_SEARCH_INSTRUCTION = (
    "\n\n## Search reference documentation\n\n"
    "For a known topic, open its linked guide. For a question spanning large files, "
    "run this from the directory containing this SKILL.md for short cited excerpts.\n\n"
    '```bash\npython scripts/search.py "your question" --context\n```\n\n'
    "Check the source section when an excerpt is incomplete. Use short keywords without "
    "`--context` for exact search, `--category` to narrow results, or `--json` for tools.\n"
)


def indexable_reference(path: Path) -> bool:
    """Skip generated tables of contents while retaining authored index pages."""
    if path.name != "index.md":
        return True
    if path.parent.name == "api_reference":
        return True
    docs = path.parent.parent
    return docs.name == "documentation" and (docs / "documentation_index.json").is_file()


@dataclass(frozen=True)
class IndexBuildResult:
    """Stable facts about one completed index build."""

    index_path: Path
    section_count: int
    fts_enabled: bool


def build_index(skill_dir: Path) -> IndexBuildResult:
    """Build ``scripts/index.db`` from the skill's rendered references.

    Reference files are processed in sorted order and sections retain their
    source order.  Consumers needing reproducibility should compare table rows,
    not raw database bytes, because SQLite file layout varies by library build.
    """
    skill_dir = Path(skill_dir)
    scripts_dir = skill_dir / "scripts"
    if scripts_dir.is_symlink():
        raise ValueError(f"Cannot write a search index through a linked directory: {scripts_dir}")
    scripts_dir.mkdir(parents=True, exist_ok=True)
    index_path = scripts_dir / "index.db"
    if index_path.is_symlink():
        raise ValueError(f"Cannot replace a linked search index: {index_path}")

    documents = (
        (
            path.relative_to(skill_dir).as_posix(),
            path.read_text(encoding="utf-8-sig", errors="replace"),
        )
        for path in reference_paths(skill_dir)
        if indexable_reference(path)
    )
    # An interrupted rebuild must leave the last usable snapshot in place.
    with TemporaryDirectory(dir=scripts_dir) as directory:
        pending = Path(directory) / "index.db"
        with closing(sqlite3.connect(pending)) as connection:
            section_count, fts_enabled = populate_index(connection, documents, include_intro=True)
            connection.commit()
        pending.replace(index_path)

    return IndexBuildResult(index_path, section_count, fts_enabled)


def populate_index(
    connection: sqlite3.Connection,
    documents: Iterable[tuple[str, str]],
    *,
    include_intro: bool = False,
) -> tuple[int, bool]:
    """Index (relative path, Markdown) pairs for a saved skill or a single in-memory lookup."""
    _create_schema(connection)
    fts_enabled = _create_fts_table(connection)
    section_count = 0
    for relative_path, text in documents:
        for section in _split_sections(relative_path, text, include_intro=include_intro):
            cursor = connection.execute(
                """
                INSERT INTO sections(file, heading, anchor, category, kind, code_langs)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    section.file,
                    section.heading,
                    section.anchor,
                    section.category,
                    section.kind,
                    section.code_langs,
                ),
            )
            section_id = cursor.lastrowid
            connection.execute(
                "INSERT INTO section_content(id, heading, content) VALUES (?, ?, ?)",
                (section_id, section.heading, section.content),
            )
            if fts_enabled:
                connection.execute(
                    "INSERT INTO sections_fts(rowid, heading, content) VALUES (?, ?, ?)",
                    (section_id, section.heading, section.content),
                )
            section_count += 1
    return section_count, fts_enabled


def index_skill(skill_dir: Path) -> IndexBuildResult:
    """Build the index, install the query script and the SKILL.md guidance.

    The single entry point ``create --index`` uses. When nothing was indexable
    (no non-empty references) the empty database is removed and
    neither the script nor the search-first instruction is installed — pointing
    an agent at an index that can never return a hit only costs tool calls.
    """
    _check_search_paths(skill_dir)
    result = build_index(skill_dir)
    if result.section_count == 0:
        logger.warning(
            "No indexable reference sections under %s; skipping search index.", skill_dir
        )
        result.index_path.unlink(missing_ok=True)
        # A previous successful build can leave a script pointing to a
        # database that no longer exists. Leave hand-written tools alone.
        script = result.index_path.with_name("search.py")
        if script.is_file() and not script.is_symlink() and script.read_bytes() == _search_source():
            script.unlink()
        entry = Path(skill_dir) / "SKILL.md"
        if entry.is_file():
            content = entry.read_text(encoding="utf-8")
            if _SEARCH_INSTRUCTION in content:
                entry.write_text(content.replace(_SEARCH_INSTRUCTION, "\n", 1), encoding="utf-8")
        return result
    write_search_script(skill_dir)
    return result


def append_search_instruction(skill_dir: Path) -> None:
    """Append opt-in lookup guidance to a generated ``SKILL.md``."""
    skill_path = Path(skill_dir) / "SKILL.md"
    if not skill_path.exists():
        return

    content = skill_path.read_text(encoding="utf-8", errors="replace")
    # An enhanced or hand-written entry point may already show the command
    # under a heading of its own. A mere mention of the file is insufficient.
    if "## Search reference documentation" in content or re.search(
        r"\bpython3?\s+(?:\./)?scripts/search\.py\b[^\n`]*--context\b", content
    ):
        return
    skill_path.write_text(content.rstrip() + _SEARCH_INSTRUCTION, encoding="utf-8")


def _check_search_paths(skill_dir: Path) -> None:
    """Keep an existing skill's linked or unrelated scripts out of the generated output."""
    scripts = Path(skill_dir) / "scripts"
    script = scripts / "search.py"
    if scripts.is_symlink() or script.is_symlink() or (Path(skill_dir) / "SKILL.md").is_symlink():
        raise ValueError(f"Cannot install a search tool through linked files in {skill_dir}")
    if not script.is_file():
        return
    with script.open("rb") as stream:
        header = stream.read(128).replace(b"\r\n", b"\n")
    if not header.startswith(
        (
            b'#!/usr/bin/env python3\n"""Portable search and excerpt selection,',
            b'#!/usr/bin/env python3\n"""Search the generated Skill Seekers reference index',
        )
    ):
        raise ValueError(f"Move the existing custom script before enabling --index: {script}")


def write_search_script(skill_dir: Path) -> Path:
    """Write the self-contained, stdlib-only query script into ``scripts/``."""
    skill_dir = Path(skill_dir)
    _check_search_paths(skill_dir)
    scripts_dir = skill_dir / "scripts"
    scripts_dir.mkdir(parents=True, exist_ok=True)
    script_path = scripts_dir / "search.py"
    script_path.write_bytes(_search_source())
    append_search_instruction(skill_dir)
    return script_path


def _search_source() -> bytes:
    """Ship the same stdlib-only query implementation the CLI uses."""
    return Path(__file__).with_name("skill_search.py").read_bytes()


def _create_schema(connection: sqlite3.Connection) -> None:
    """Create stable metadata and content tables used by both search modes."""
    connection.executescript(
        """
        CREATE TABLE sections (
            id INTEGER PRIMARY KEY,
            file TEXT NOT NULL,
            heading TEXT NOT NULL,
            anchor TEXT NOT NULL,
            category TEXT NOT NULL,
            kind TEXT NOT NULL,
            code_langs TEXT NOT NULL
        );
        CREATE TABLE section_content (
            id INTEGER PRIMARY KEY REFERENCES sections(id),
            heading TEXT NOT NULL,
            content TEXT NOT NULL
        );
        """
    )


def _create_fts_table(connection: sqlite3.Connection) -> bool:
    """Create the FTS5 table, retaining Python search if unavailable."""
    try:
        connection.execute("CREATE VIRTUAL TABLE sections_fts USING fts5(heading, content)")
    except sqlite3.OperationalError:
        return False
    return True


@dataclass(frozen=True)
class _Section:
    file: str
    heading: str
    anchor: str
    category: str
    kind: str
    code_langs: str
    content: str


def _split_sections(
    relative_path: str, text: str, *, include_intro: bool = False
) -> list[_Section]:
    """Split one rendered markdown file on headings and preserve valid anchors.

    Fenced code blocks are tracked line by line so a ``# comment`` inside a
    ```` ```bash ```` or ```` ```python ```` block never becomes a section:
    generated references are full of such lines, and a bogus section would
    both truncate the real one and emit an anchor that does not exist.
    """
    reference_path = Path(relative_path)
    if reference_path.parts[0] == "references":
        reference_path = reference_path.relative_to("references")
    category = reference_path.parent.as_posix() if reference_path.parent != Path(".") else "general"
    kind = Path(relative_path).stem

    lines = text.splitlines()
    heading_lines: list[tuple[int, str]] = []
    fence: str | None = None
    for number, line in enumerate(lines):
        fence_match = _FENCE_RE.match(line)
        if fence_match:
            marker = fence_match.group(1)
            if fence is None:
                fence = marker
            elif marker.startswith(fence) and not line.strip().strip(fence[0]):
                fence = None
            continue
        if fence is None:
            heading_match = _HEADING_RE.match(line)
            if heading_match:
                heading_lines.append((number, heading_match.group(2).strip()))
    sections: list[_Section] = []
    # Standalone notes need not contain a heading.
    # No anchor is more useful than a made-up anchor for the introductory text.
    if include_intro:
        intro = "\n".join(lines[: heading_lines[0][0]] if heading_lines else lines).strip()
        if intro:
            sections.append(_Section(relative_path, "", "", category, kind, "", intro))

    seen_anchors: dict[str, int] = {}
    for index, (line_number, heading) in enumerate(heading_lines):
        base_anchor = _anchor_for(heading)
        count = seen_anchors.get(base_anchor, 0)
        seen_anchors[base_anchor] = count + 1
        anchor = base_anchor if count == 0 else f"{base_anchor}-{count}"
        end_line = heading_lines[index + 1][0] if index + 1 < len(heading_lines) else len(lines)
        content = "\n".join(lines[line_number:end_line]).strip()
        languages = sorted({m.group(2).lower() for m in _iter_fences(content) if m.group(2)})
        sections.append(
            _Section(
                file=relative_path,
                heading=heading,
                anchor=anchor,
                category=category,
                kind=kind,
                code_langs=",".join(languages),
                content=content,
            )
        )
    return sections


def _iter_fences(content: str):
    """Yield the opening fence of each code block in ``content`` (for code_langs)."""
    fence: str | None = None
    for line in content.splitlines():
        match = _FENCE_RE.match(line)
        if not match:
            continue
        marker = match.group(1)
        if fence is None:
            fence = marker
            yield match
        elif marker.startswith(fence) and not line.strip().strip(fence[0]):
            fence = None


def _anchor_for(heading: str) -> str:
    """Return the anchor GitHub-style renderers generate for ``heading``.

    Lowercase, drop punctuation other than ``-`` and ``_``, and map *each*
    whitespace character to one hyphen. Runs are deliberately not collapsed:
    ``Foo -- Bar`` renders as ``#foo----bar``, and a pointer that collapses it
    to ``#foo-bar`` jumps nowhere.
    """
    normalized = heading.strip().lower()
    normalized = re.sub(r"[^\w\s-]", "", normalized, flags=re.UNICODE)
    normalized = re.sub(r"\s", "-", normalized, flags=re.UNICODE)
    return normalized or "section"
