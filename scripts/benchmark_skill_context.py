#!/usr/bin/env python3
"""Compare exact searches and bounded excerpts against known documentation passages.

Run from a checkout with Skill Seekers installed. Uses only local files. This
is a regression set for retrieval, not a measurement of agent task success.
See docs/strategy/SKILL_WORKFLOW_REVIEW.md for inputs and interpretation.
"""

import argparse
import json
import sqlite3
from collections.abc import Iterable
from contextlib import closing
from functools import partial
from pathlib import Path

from skill_seekers.cli.context_command import iter_markdown_documents
from skill_seekers.cli.skill_indexer import populate_index
from skill_seekers.cli.skill_search import search, select_context

# Question, strong hand-selected keywords, source file, evidence marker.
FEATURES = [
    (
        "How do I enable the search index in a unified config?",
        "unified index",
        "SKILL_SEARCH_INDEX.md",
        '"index": true',
    ),
    (
        "What does the search script do when SQLite has no FTS5?",
        "FTS5",
        "SKILL_SEARCH_INDEX.md",
        "occurrence count",
    ),
    (
        "How can I set the PDF chunk size?",
        "PDF chunk size",
        "PDF_CHUNKING.md",
        "--pdf-pages-per-chunk 20",
    ),
    (
        "What confidence is assigned to workflow and config dict examples?",
        "confidence workflow",
        "TEST_EXAMPLE_EXTRACTION.md",
        "0.75",
    ),
    (
        "Which short test examples are removed by automatic filtering?",
        "automatic filtering",
        "TEST_EXAMPLE_EXTRACTION.md",
        "< 20 characters",
    ),
    (
        "How do I run enhancement with Codex?",
        "agent codex",
        "ENHANCEMENT_MODES.md",
        "--agent codex",
    ),
    (
        "How do I watch enhancement status every five seconds?",
        "watch status",
        "ENHANCEMENT_MODES.md",
        "--interval 5",
    ),
    (
        "What is the status check exit code if the status file is missing?",
        "exit codes",
        "ENHANCEMENT_MODES.md",
        "2 = no status file",
    ),
    (
        "Which file should I edit to customize the bootstrap header?",
        "customize header",
        "BOOTSTRAP_SKILL.md",
        "scripts/skill_header.md",
    ),
    (
        "How do I group how-to guides by test name?",
        "test name grouping",
        "HOW_TO_GUIDES.md",
        "--group-by test-name",
    ),
    (
        "What is the cache lifetime for PDF extraction?",
        "cache lifetime",
        "PDF_ADVANCED_FEATURES.md",
        "cleared when process exits",
    ),
    (
        "How severe is a signature mismatch in unified scraping?",
        "signature mismatch",
        "UNIFIED_SCRAPING.md",
        "Medium-High",
    ),
    (
        "How do I scan a directory for design patterns in JSON?",
        "patterns directory json",
        "PATTERN_DETECTION.md",
        "--depth full --json",
    ),
    (
        "Which flag disables force mode for enhancement confirmations?",
        "force confirmations",
        "ENHANCEMENT_MODES.md",
        "--no-force",
    ),
    (
        "What is the command template for a file-based custom agent?",
        "prompt_file",
        "ENHANCEMENT_MODES.md",
        "{prompt_file}",
    ),
]
OFF_TOPIC = [
    "How do I water a cactus?",
    "How many moons orbit Saturn?",
    "I need a focaccia recipe",
    "Where are the pastry shops near me?",
]

GUIDES = [
    ("How many completed jobs does the HUD retain?", "finished jobs", "WEB_UI.md", "latest 100"),
    ("Where do package jobs write the archives?", "package jobs", "WEB_UI.md", "output/_packages/"),
    (
        "How do I restore an archived skill in the HUD?",
        "archived restore",
        "WEB_UI.md",
        "Archived skills",
    ),
    (
        "What port does the MCP HTTP transport use by default?",
        "http port default",
        "HTTP_TRANSPORT.md",
        "8000",
    ),
    (
        "How do I launch the MCP HTTP server with debug logging?",
        "http debug",
        "HTTP_TRANSPORT.md",
        "--log-level DEBUG",
    ),
    (
        "Where do stale configs go after scanning a project again?",
        "stale config",
        "05-scan-a-project.md",
        ".archived/",
    ),
    (
        "How can I cap AI generations on a monorepo scan?",
        "max ai generations",
        "05-scan-a-project.md",
        "--max-ai-generations",
    ),
    (
        "Which flag suppresses the publish prompt in scan?",
        "publish prompt",
        "05-scan-a-project.md",
        "--no-publish-prompt",
    ),
    (
        "What happens when scan probes invalid URLs?",
        "probe urls",
        "05-scan-a-project.md",
        "--probe-urls",
    ),
    (
        "Which files does project scan sample from src?",
        "source samples",
        "05-scan-a-project.md",
        "2 KB",
    ),
]

CLICK_OPTIONS = [
    ("How do I count verbose flags in Click?", "count verbose", "other.md", "count=True"),
    (
        "Can nargs use a negative length for multiple values?",
        "nargs multiple values",
        "other.md",
        "not -1",
    ),
    (
        "How do I pass a different type for each item in a tuple option?",
        "tuple nargs",
        "other.md",
        "click.Tuple",
    ),
    (
        "How do I allow the message option to be specified repeatedly?",
        "message multiple",
        "other.md",
        "multiple=True",
    ),
    (
        "When a list is passed as envvar which environment variable wins?",
        "envvar list",
        "other.md",
        "first environment variable",
    ),
    (
        "Does Click support combining multi-character short option names?",
        "multi character short",
        "other.md",
        "-dbg",
    ),
    (
        "Can I use a plus sign as the option prefix?",
        "prefix characters",
        "other.md",
        "including / and +",
    ),
    (
        "Which attribute automatically makes this option a flag when given a specific value?",
        "flag_value is_flag",
        "other.md",
        "is_flag=True",
    ),
]

CLI_API = [
    (
        "How can I detect a source type?",
        "detect source type",
        "source_detector.md",
        "detect(cls, source:",
    ),
    (
        "How do I validate a detected source before creating a skill?",
        "validate_source",
        "source_detector.md",
        "validate_source(cls",
    ),
    (
        "How can I build a dependency graph?",
        "build_graph",
        "dependency_analyzer.md",
        "build_graph(self)",
    ),
    (
        "How can I build the skill search index?",
        "index_skill",
        "skill_indexer.md",
        "index_skill(skill_dir",
    ),
    (
        "How do I read reference files from a skill?",
        "read_reference_files",
        "utils.md",
        "read_reference_files(skill_dir",
    ),
    (
        "How can I validate a unified config file?",
        "validate_config",
        "config_validator.md",
        "validate_config(config_path",
    ),
    (
        "How do I install a skill into an agent directory?",
        "install_to_agent",
        "install_agent.md",
        "install_to_agent(skill_dir",
    ),
    (
        "How does the quality checker validate a skill?",
        "check_all",
        "quality_checker.md",
        "check_all(self)",
    ),
    ("How do I list available platforms?", "list_platforms", "__init__.md", "list_platforms()"),
]

# Additional questions written after choosing the ranking rules. These test
# retrieval of the documented examples, independent of today's API versions.
INTEGRATIONS = [
    (
        "How do I persist Chroma data to disk across restarts?",
        "PersistentClient chroma_db",
        "CHROMA.md",
        "PersistentClient(",
    ),
    (
        "How do I save a FAISS index locally with LangChain?",
        "save_local faiss",
        "FAISS.md",
        "save_local(",
    ),
    (
        "Which Haystack retriever supports BM25 in memory?",
        "InMemoryBM25Retriever",
        "HAYSTACK.md",
        "InMemoryBM25Retriever",
    ),
    (
        "Where do I import text nodes from in Llama Index?",
        "import TextNode",
        "LLAMA_INDEX.md",
        "from llama_index.core.schema import TextNode",
    ),
    (
        "How does Weaviate generate a UUID for document content?",
        "generate_uuid5 content",
        "WEAVIATE.md",
        "generate_uuid5(",
    ),
    (
        "Which port does the local Qdrant Docker container expose?",
        "docker qdrant 6333",
        "QDRANT.md",
        "6333:6333",
    ),
    (
        "Which environment variable holds my Pinecone API key?",
        "PINECONE_API_KEY",
        "PINECONE.md",
        "PINECONE_API_KEY",
    ),
    (
        "How do I copy the Django rules into a single Cursor project?",
        "cursor django cursorrules",
        "CURSOR.md",
        "project/.cursorrules",
    ),
    (
        "Where do I put project-specific rules for FastAPI in Windsurf?",
        "windsurf fastapi rules",
        "WINDSURF.md",
        ".windsurf/rules/fastapi.md",
    ),
    (
        "Which config file should I edit for Continue?",
        "continue config.json",
        "CONTINUE_DEV.md",
        "~/.continue/config.json",
    ),
]

MODES = ("exact_question", "exact_keywords", "context")


def evaluate(
    documents: Iterable[tuple[str, str]],
    cases: list[tuple[str, str, str, str]],
    *,
    use_fts: bool = True,
) -> dict:
    """Report the rank of the first matching passage in a three-result list."""
    with closing(sqlite3.connect(":memory:")) as db:
        db.row_factory = sqlite3.Row
        count, fts = populate_index(db, documents, include_intro=True)
        if fts and not use_fts:
            # Exercise the reader's real fallback on the same sections. This
            # database is private to the benchmark and lives only in memory.
            db.execute("DROP TABLE sections_fts")
            fts = False
        # Give exact search credit for the full section reachable from its
        # pointer. Context must put the evidence inside the excerpt itself.
        sections = {
            (file, anchor): content
            for file, anchor, content in db.execute(
                "SELECT file, anchor, content FROM sections JOIN section_content USING(id)"
            )
        }
        rows = []
        for question, terms, filename, marker in cases:
            ranks = {}
            for mode in MODES:
                if mode == "context":
                    hits = select_context(db, question)
                else:
                    query = terms if mode == "exact_keywords" else question
                    hits = search(db, query, category=None, limit=3)
                ranks[mode] = next(
                    (
                        i
                        for i, hit in enumerate(hits, 1)
                        if Path(hit["file"]).name == filename
                        and marker in hit.get("content", sections[hit["file"], hit["anchor"]])
                    ),
                    None,
                )
            rows.append({"question": question, "ranks": ranks})
        unrelated_matches = [q for q in OFF_TOPIC if select_context(db, q)]
    return {
        "fts5": fts,
        "sections": count,
        "questions": len(rows),
        "top1": {mode: sum(row["ranks"][mode] == 1 for row in rows) for mode in MODES},
        "top3": {mode: sum(row["ranks"][mode] is not None for row in rows) for mode in MODES},
        "unrelated_matches": unrelated_matches,
        "details": rows,
    }


def main() -> None:
    """Score repository docs and optionally local skills for the CLI and Click Options."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--docs", type=Path, default=Path(__file__).resolve().parents[1] / "docs")
    parser.add_argument(
        "--all-docs", action="store_true", help="Repeat feature and guide questions across all docs"
    )
    parser.add_argument(
        "--no-fts5", action="store_true", help="Exercise the Python search fallback"
    )
    parser.add_argument(
        "--code-skill",
        type=Path,
        help="Skill built from src/skill_seekers/cli with --preset standard",
    )
    parser.add_argument("--click-skill", type=Path, help="One-page Click Options skill directory")
    parser.add_argument("--json", action="store_true", help="Include the rank for each question")
    args = parser.parse_args()
    score = partial(evaluate, use_fts=not args.no_fts5)
    guides = (
        (f"{folder}/{name}", content)
        for folder in ("getting-started", "guides")
        for name, content in iter_markdown_documents(args.docs / folder)
    )
    results = {
        "features": score(iter_markdown_documents(args.docs / "features"), FEATURES),
        "guides": score(guides, GUIDES),
        "integrations": score(iter_markdown_documents(args.docs / "integrations"), INTEGRATIONS),
    }
    if args.all_docs:
        results["all_docs"] = score(iter_markdown_documents(args.docs), FEATURES + GUIDES)
    if args.code_skill:
        results["cli_api"] = score(iter_markdown_documents(args.code_skill), CLI_API)
    if args.click_skill:
        page = args.click_skill / "references/other.md"
        results["click"] = score(iter_markdown_documents(page), CLICK_OPTIONS)
    if args.json:
        print(json.dumps(results, indent=2))
        return
    for name, data in results.items():
        print(
            f"{name} ({data['questions']} questions, {data['sections']} sections, FTS5={data['fts5']})"
        )
        print(f"  {'method':18}  first  top 3")
        for mode in MODES:
            print(f"  {mode:18}  {data['top1'][mode]:5}  {data['top3'][mode]:5}")
        print(
            f"  Unrelated queries with matches   {len(data['unrelated_matches'])}/{len(OFF_TOPIC)}"
        )
        for row in data["details"]:
            if row["ranks"]["context"] != 1:
                print(f"  Missed at rank 1    {row['question']}")


if __name__ == "__main__":
    main()
