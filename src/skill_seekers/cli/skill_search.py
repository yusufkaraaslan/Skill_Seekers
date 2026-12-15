#!/usr/bin/env python3
"""Portable search and excerpt selection, also shipped as scripts/search.py.

Keep this module stdlib-only. A generated skill can be used on a different
machine without installing Skill Seekers or any other package.
"""

from __future__ import annotations

import argparse
import heapq
import json
import re
import sqlite3
import sys
from collections.abc import Iterable
from pathlib import Path
from typing import NamedTuple

DEFAULT_MAX_CHARS = 3000
DEFAULT_CONTEXT_LIMIT = 3


class Passage(NamedTuple):
    """One source section, from rendered Markdown or the portable index."""

    file: str
    heading: str
    anchor: str
    content: str


_WORD = re.compile(r"[^\W_]+")
_FENCE_LINE = re.compile(r"^ {0,3}(```+|~~~+)(.*)$", re.MULTILINE)
_FILLER = frozenset(
    "a an and are as at be by can do does explain for from give how i if in is it its "  # noqa: SIM905
    "make many me must my need of on or should the this to use want what when where "
    "which with would you your".split()
)
_PREFIX_LENGTH = 5
_HISTORICAL_DIRS = frozenset({"archive", "archives", "archived", "legacy", "deprecated"})


def is_historical_reference(path: Path) -> bool:
    """Identify source folders explicitly reserved for older guidance."""
    return any(part.casefold() in _HISTORICAL_DIRS for part in path.parent.parts)


def _words(text: str) -> set[str]:
    return set(_WORD.findall(text.casefold()))


def _matches(text: str, terms: set[str]) -> set[str]:
    """Match whole words and longer prefixes, e.g. 'sample' in 'sampled'."""
    words = _words(text)
    hits = terms & words
    for term in terms - hits:
        if len(term) >= _PREFIX_LENGTH and any(word.startswith(term) for word in words):
            hits.add(term)
    return hits


def _code_blocks(text: str) -> Iterable[tuple[int, int, int, int]]:
    """Yield outer and inner boundaries of fenced examples, including nested fences."""
    opening = None
    for marker in _FENCE_LINE.finditer(text):
        if opening is None:
            opening = marker
        elif marker[1].startswith(opening[1]) and not marker[2].strip():
            yield opening.start(), opening.end(), marker.start(), marker.end()
            opening = None


def _window(text: str, terms: set[str], size: int) -> str:
    """Keep a contiguous excerpt around the line with the most matching terms."""
    if len(text) <= size:
        return text
    best, center, offset = 0, 0, 0
    for line in text.splitlines(keepends=True):
        hits = _matches(line, terms)
        if len(hits) > best:
            best = len(hits)
            folded = line.casefold()
            center = offset + min(folded.index(term) for term in hits)
        offset += len(line)
    start = max(0, min(center - size // 3, len(text) - size))
    end = start + size
    # Keep a matched example whole if it fits. Drop incomplete neighboring
    # examples. For a very large example quote just its relevant lines.
    for left, inner, closing, right in _code_blocks(text):
        if right <= start or end <= left or (start <= left and right <= end):
            continue
        if center < left:
            end = left
        elif center >= right:
            start = right
        elif right - left <= size:
            return text[left:right]
        else:
            start, end = max(start, inner), min(end, closing)
    # Don't turn a complete command or filename into a misleading fragment
    # when we can retain the matched line and drop partial neighbors instead.
    if start and text[start - 1] != "\n":
        boundary = text.find("\n", start, center)
        if boundary >= 0:
            start = boundary + 1
    if end < len(text) and text[end] != "\n":
        boundary = text.rfind("\n", center, end)
        if boundary > center:
            end = boundary
    return text[start:end].strip("\n")


def _citation(file: str, anchor: str, truncated: bool) -> str:
    location = f"{file}#{anchor}" if anchor else file
    return f"[{location}{' • excerpt' if truncated else ''}]\n"


def select_context(
    connection: sqlite3.Connection,
    query: str,
    limit: int = DEFAULT_CONTEXT_LIMIT,
    max_chars: int = DEFAULT_MAX_CHARS,
    category: str | None = None,
) -> list[dict]:
    """Select cited source text for a task, bounded across all results."""
    if limit < 1 or max_chars < 1:
        raise ValueError("--limit and --max-chars must be positive")
    terms = _words(query) - _FILLER
    if not terms:
        return []

    best_score = 0.0
    results: list[dict] = []
    remaining = max_chars - 1  # Final newline in the plain text output.
    # Repeated sections in mirrors or merged sources should not spend the
    # budget twice. Keep one alternate per slot without retaining the corpus.
    seen: set[str] = set()
    best = heapq.nlargest(
        2 * limit, _candidates(connection, terms, category), key=lambda hit: hit[0]
    )
    for score, passage in best:
        if score < best_score / 2:
            break
        if passage.content in seen:
            continue
        best_score = max(best_score, score)
        # Include the citation and separator in the plain text budget.
        available = remaining - (2 if results else 0)
        size = available - len(_citation(passage.file, passage.anchor, False))
        truncated = len(passage.content) > size
        if truncated:
            size = available - len(_citation(passage.file, passage.anchor, True))
        if size < 1:
            continue
        excerpt = _window(passage.content, terms, size)
        if not excerpt.strip():
            continue
        seen.add(passage.content)
        results.append(
            {
                "file": passage.file,
                "heading": passage.heading,
                "anchor": passage.anchor,
                "content": excerpt,
                "truncated": truncated,
            }
        )
        remaining = size - len(excerpt)
        if len(results) == limit or not remaining:
            break
    return results


def print_context(results: list[dict], as_json: bool) -> None:
    """Write clean JSON or a bounded block of cited evidence."""
    if as_json:
        print(json.dumps(results, ensure_ascii=False))
    elif results:
        print(
            "\n\n".join(
                _citation(hit["file"], hit["anchor"], hit["truncated"]) + hit["content"]
                for hit in results
            )
        )
    else:
        print("No excerpts found. Try specific terms or a larger --max-chars.", file=sys.stderr)


def _candidates(
    connection: sqlite3.Connection, terms: set[str], category: str | None
) -> Iterable[tuple[float, Passage]]:
    """Use OR for questions, then reward coverage of the task and any named guide."""
    if _has_fts(connection):
        clause = "AND s.category = ?" if category else ""
        query = " OR ".join(
            f'"{term}"' + ("*" if len(term) >= _PREFIX_LENGTH else "") for term in sorted(terms)
        )
        rows = connection.execute(
            f"""SELECT -bm25(sections_fts), s.file, s.heading, s.anchor, sections_fts.content
                FROM sections_fts JOIN sections s ON s.id = sections_fts.rowid
                WHERE sections_fts MATCH ? {clause}""",
            (query, category) if category else (query,),
        )
    else:
        clause = "WHERE s.category = ?" if category else ""
        rows = connection.execute(
            f"""SELECT NULL, s.file, s.heading, s.anchor, c.content
                FROM sections s JOIN section_content c ON c.id = s.id
                {clause} ORDER BY s.id""",
            (category,) if category else (),
        )
    for score, file, heading, anchor, content in rows:
        if heading and "\n" not in content:
            continue  # A heading without a body is not evidence.
        matches = _matches(content, terms)
        path = Path(file)
        name_hits = terms & _words(path.stem)
        covered = len(matches | name_hits)
        if not matches or (len(terms) >= 3 and covered < 2):
            continue
        if score is None:
            score = len(matches) + 0.75 * len(_matches(heading, terms))
        else:
            # Short fragments repeating a few terms can outrank a complete
            # answer under BM25. Reward coverage of the whole question.
            score *= 1 + covered / len(terms)
        # A question naming a guide may include words that occur only in
        # its filename. Credit these once if the section adds relevant detail.
        if len(name_hits) >= 2 and matches - name_hits:
            score *= 1 + len(name_hits - matches)
        if "api_reference" in path.parts and "(" in heading:
            # A public callable matching the task is more useful than the
            # same terms in another signature's parameter list. Private
            # helpers and test cases remain searchable without this bonus.
            symbol = heading.partition("(")[0]
            keywords = _words(symbol) - _FILLER
            if keywords and not symbol.startswith(("_", "test_")):
                score *= 1 + len(terms & keywords) / len(keywords)
        # Archived instructions can have exactly the same vocabulary as
        # the current guide. Prefer active guides on an otherwise close
        # match, but keep history discoverable when requested or unique.
        if terms.isdisjoint(_HISTORICAL_DIRS) and is_historical_reference(path):
            score *= 0.5
        yield score, Passage(file, heading, anchor, content)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Search indexed skill reference markdown")
    parser.add_argument("query", help="Words to search for")
    parser.add_argument("--category", help="Restrict results to a reference directory")
    parser.add_argument("--limit", type=int, help="Maximum results (5 for search, 3 for context)")
    parser.add_argument("--context", action="store_true", help="Return cited excerpts for a task")
    parser.add_argument(
        "--max-chars", type=int, help="Character budget for --context (default 3000)"
    )
    parser.add_argument("--json", action="store_true", dest="as_json", help="Emit JSON results")
    args = parser.parse_args()
    if args.max_chars is not None and (not args.context or args.max_chars < 1):
        parser.error("--max-chars requires --context and a positive number")
    if args.limit is None:
        args.limit = DEFAULT_CONTEXT_LIMIT if args.context else 5
    return args


def main() -> int:
    args = parse_args()
    if args.limit < 1:
        print("--limit must be at least 1", file=sys.stderr)
        return 2

    database = Path(__file__).with_name("index.db")
    if not database.exists():
        print("Search index not found. Rebuild this skill with --index.", file=sys.stderr)
        return 1

    connection = sqlite3.connect(database.resolve().as_uri() + "?mode=ro", uri=True)
    connection.row_factory = sqlite3.Row
    try:
        if args.context:
            results = select_context(
                connection,
                args.query,
                args.limit,
                args.max_chars or DEFAULT_MAX_CHARS,
                args.category,
            )
            print_context(results, args.as_json)
            return 0
        results = search(connection, args.query, args.category, args.limit)
    finally:
        connection.close()

    if args.as_json:
        print(json.dumps(results, ensure_ascii=False, indent=2))
        return 0
    for result in results:
        location = result["file"]
        if result["anchor"]:
            location += "#" + result["anchor"]
        print(f"{location}  (score {result['score']:.2f})")
        print(f"  {result['snippet']}")
    return 0


def search(
    connection: sqlite3.Connection, query: str, category: str | None, limit: int
) -> list[dict]:
    tokens = re.findall(r"[\w]+", query, flags=re.UNICODE)
    if not tokens:
        return []
    if _has_fts(connection):
        return _fts_search(connection, tokens, category, limit)
    return _like_search(connection, tokens, category, limit)


def _has_fts(connection: sqlite3.Connection) -> bool:
    """Check the saved index and the SQLite runtime on the consuming machine."""
    try:
        connection.execute("SELECT rowid FROM sections_fts LIMIT 0")
    except sqlite3.OperationalError as exc:
        if "no such table" in str(exc) or "no such module" in str(exc):
            return False
        raise
    return True


def _fts_search(
    connection: sqlite3.Connection, tokens: list[str], category: str | None, limit: int
) -> list[dict]:
    # Each token is a quoted phrase: bare NOT / OR / AND / NEAR are FTS5
    # operators and would be a syntax error, silently degrading ranking.
    match_query = " AND ".join('"' + token.replace('"', '""') + '"' for token in tokens)
    category_clause = " AND sections.category = ?" if category else ""
    parameters: list[object] = [match_query]
    if category:
        parameters.append(category)
    parameters.append(limit)
    rows = connection.execute(
        f"""
        SELECT sections.file, sections.anchor, sections.heading, sections.category,
               -bm25(sections_fts) AS score,
               snippet(sections_fts, 1, '[', ']', '…', 16) AS snippet
        FROM sections_fts
        JOIN sections ON sections.id = sections_fts.rowid
        WHERE sections_fts MATCH ?{category_clause}
        ORDER BY score DESC, sections.file, sections.id
        LIMIT ?
        """,
        parameters,
    ).fetchall()
    return [dict(row) for row in rows]


def _like_search(
    connection: sqlite3.Connection, tokens: list[str], category: str | None, limit: int
) -> list[dict]:
    """Portable fallback for SQLite builds without FTS5.

    Matching is done in Python with str.casefold(): SQL LIKE treats ``_`` as
    a wildcard (``get_node`` would match ``get-node``) and SQLite's lower() is
    ASCII-only, so neither gives the FTS path's semantics.
    """
    category_clause = " WHERE sections.category = ?" if category else ""
    rows = connection.execute(
        f"""
        SELECT sections.file, sections.anchor, sections.heading, sections.category,
               section_content.content
        FROM sections
        JOIN section_content ON section_content.id = sections.id{category_clause}
        ORDER BY sections.file, sections.id
        """,
        [category] if category else [],
    ).fetchall()
    folded_tokens = [token.casefold() for token in tokens]
    results = []
    for row in rows:
        content = row["content"]
        folded = content.casefold()
        if not all(token in folded for token in folded_tokens):
            continue
        score = sum(folded.count(token) for token in folded_tokens)
        results.append(
            {
                "file": row["file"],
                "anchor": row["anchor"],
                "heading": row["heading"],
                "category": row["category"],
                "score": float(score),
                "snippet": _snippet(content, tokens),
            }
        )
    return sorted(results, key=lambda result: (-result["score"], result["file"], result["anchor"]))[
        :limit
    ]


def _snippet(content: str, tokens: list[str]) -> str:
    match = re.search("|".join(re.escape(token) for token in tokens), content, flags=re.IGNORECASE)
    start = max(0, (match.start() if match else 0) - 60)
    excerpt = " ".join(content[start : start + 180].split())
    return re.sub(
        "(" + "|".join(re.escape(token) for token in tokens) + ")",
        r"[\1]",
        excerpt,
        flags=re.IGNORECASE,
    )


if __name__ == "__main__":
    raise SystemExit(main())
