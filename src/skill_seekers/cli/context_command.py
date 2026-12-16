"""Read cited Markdown excerpts directly, without scraping, persisting an index or calling AI."""

from __future__ import annotations

import sqlite3
import sys
from collections.abc import Iterator
from contextlib import closing
from pathlib import Path

from pathspec import GitIgnoreSpec

from skill_seekers.cli.exit_codes import EXIT_SUCCESS, EXIT_VALIDATION
from skill_seekers.cli.file_discovery import MARKDOWN_EXTENSIONS, walk_project
from skill_seekers.cli.skill_indexer import populate_index
from skill_seekers.cli.skill_search import print_context, select_context


def _markdown_files(source: Path) -> Iterator[Path]:
    """Walk only the selected tree. Never follow discovered symlinks or run a skill's scripts."""
    if source.is_file():
        if source.suffix.lower() not in MARKDOWN_EXTENSIONS:
            raise ValueError(f"Expected a Markdown file or directory: {source}")
        yield source
        return
    if not source.is_dir():
        raise ValueError(f"Local path not found: {source}")

    root = source
    entry = source / "SKILL.md"
    if entry.is_file() and not entry.is_symlink():
        root = source / "references"
        if not root.is_dir() or root.is_symlink():
            yield entry
            return

    ignore_file = root / ".gitignore"
    ignore = None
    if ignore_file.is_file() and not ignore_file.is_symlink():
        ignore = GitIgnoreSpec.from_lines(ignore_file.read_text(encoding="utf-8").splitlines())
    found = False
    for directory, names in walk_project(root, {".*"}, ignore):
        for name in sorted(names):
            path = directory / name
            if name.startswith(".") or path.suffix.lower() not in MARKDOWN_EXTENSIONS:
                continue
            if ignore and ignore.match_file(path.relative_to(root).as_posix()):
                continue
            if not path.is_symlink() and path.is_file():
                found = True
                yield path
    if not found and root != source:
        yield entry


def iter_markdown_documents(source: Path) -> Iterator[tuple[str, str]]:
    """Read fresh Markdown so edits are visible even if the skill has a stale index."""
    source = source.resolve()
    for path in _markdown_files(source):
        label = path.name if path == source else path.relative_to(source).as_posix()
        text = path.read_text(encoding="utf-8-sig", errors="replace")
        yield label, text


class ContextCommand:
    """Return task-specific evidence from an explicit local source."""

    def __init__(self, args):
        self.args = args

    def execute(self) -> int:
        """Print cited text or JSON, keeping errors on stderr."""
        args = self.args
        try:
            if args.limit < 1 or args.max_chars < 1:
                raise ValueError("--limit and --max-chars must be positive")
            with closing(sqlite3.connect(":memory:")) as connection:
                populate_index(
                    connection,
                    iter_markdown_documents(Path(args.source).expanduser()),
                    include_intro=True,
                )
                results = select_context(connection, args.query, args.limit, args.max_chars)
        except (ValueError, OSError) as exc:
            print(f"Error: {exc}", file=sys.stderr)
            return EXIT_VALIDATION
        print_context(results, args.json)
        return EXIT_SUCCESS
