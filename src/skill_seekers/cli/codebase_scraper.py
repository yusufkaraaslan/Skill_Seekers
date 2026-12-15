#!/usr/bin/env python3
"""
Codebase Scraper CLI Tool

Standalone tool for analyzing local codebases without GitHub API.
Extracts code signatures, comments, and optionally generates API documentation.

Usage:
    codebase-scraper --directory /path/to/repo --output output/codebase/
    codebase-scraper --directory . --depth deep --languages Python,JavaScript
    codebase-scraper --directory /path/to/repo --build-api-reference

Features:
    - File tree walking with .gitignore support
    - Multi-language code analysis (9 languages: Python, JavaScript/TypeScript, C/C++, C#, Go, Rust, Java, Ruby, PHP)
    - API reference generation
    - Comment extraction
    - Dependency graph analysis
    - Configurable depth levels

Credits:
    - Language parsing patterns inspired by official language specifications
    - NetworkX for dependency graph analysis: https://networkx.org/
    - pathspec for .gitignore support: https://pypi.org/project/pathspec/
"""

import hashlib
import json
import logging
import re
import shutil
from collections import Counter
from fnmatch import fnmatch
from itertools import islice, zip_longest
from pathlib import Path
from typing import Any

from skill_seekers.cli.api_reference_builder import APIReferenceBuilder
from skill_seekers.cli.code_analyzer import CodeAnalyzer
from skill_seekers.cli.config_extractor import ConfigExtractor
from skill_seekers.cli.dependency_analyzer import DependencyAnalyzer
from skill_seekers.cli.file_discovery import MARKDOWN_EXTENSIONS, walk_project
from skill_seekers.cli.signal_flow_analyzer import SignalFlowAnalyzer
from skill_seekers.cli.skill_converter import SkillConverter
from skill_seekers.cli.skill_search import is_historical_reference
from skill_seekers.cli.skill_markdown import (
    fenced_code,
    frontmatter,
    reference_link,
    reserve_reference_path,
    skill_slug,
)

# Try to import pathspec for .gitignore support
try:
    import pathspec

    PATHSPEC_AVAILABLE = True
except ImportError:
    PATHSPEC_AVAILABLE = False

logger = logging.getLogger(__name__)


# Language extension mapping
LANGUAGE_EXTENSIONS = {
    ".py": "Python",
    ".js": "JavaScript",
    ".jsx": "JavaScript",
    ".ts": "TypeScript",
    ".tsx": "TypeScript",
    ".cpp": "C++",
    ".cc": "C++",
    ".cxx": "C++",
    ".h": "C++",
    ".hpp": "C++",
    ".hxx": "C++",
    ".c": "C",
    ".cs": "C#",
    ".gd": "GDScript",  # Godot scripting language
    ".tscn": "GodotScene",  # Godot scene files
    ".tres": "GodotResource",  # Godot resource files
    ".gdshader": "GodotShader",  # Godot shader files
    ".go": "Go",
    ".rs": "Rust",
    ".java": "Java",
    ".kt": "Kotlin",
    ".kts": "Kotlin",
    ".rb": "Ruby",
    ".php": "PHP",
}

# Documentation file extensions
RST_EXTENSIONS = {".rst", ".rest"}  # ReStructuredText (Sphinx, Godot docs, etc.)
DOC_EXTENSIONS = MARKDOWN_EXTENSIONS | RST_EXTENSIONS  # All supported doc formats

# Common documentation folders to scan
DOC_FOLDERS = {"docs", "doc", "documentation", "wiki", ".github"}

# Root-level doc files → category mapping
ROOT_DOC_CATEGORIES = {
    "readme": "overview",
    "contributing": "contributing",
    "changelog": "changelog",
    "history": "changelog",
    "license": "license",
    "authors": "authors",
    "code_of_conduct": "community",
    "security": "security",
    "architecture": "architecture",
    "design": "architecture",
}

# Folder name → category mapping
FOLDER_CATEGORIES = {
    "architecture": "architecture",
    "arch": "architecture",
    "design": "architecture",
    "guides": "guides",
    "getting_started": "getting-started",
    "integrations": "integrations",
    "guide": "guides",
    "tutorials": "guides",
    "tutorial": "guides",
    "howto": "guides",
    "how_to": "guides",
    "workflows": "workflows",
    "workflow": "workflows",
    "templates": "templates",
    "template": "templates",
    "api": "api",
    "apis": "api",
    "reference": "api",
    "examples": "examples",
    "example": "examples",
    "specs": "specifications",
    "spec": "specifications",
    "rfcs": "specifications",
    "rfc": "specifications",
    "features": "features",
    "feature": "features",
}

# Default directories to exclude
DEFAULT_EXCLUDED_DIRS = {
    # Python/Node
    "node_modules",
    "venv",
    ".venv",
    "__pycache__",
    ".git",
    ".svn",
    ".hg",
    "build",
    "dist",
    "target",
    ".pytest_cache",
    ".tox",
    ".mypy_cache",
    "htmlcov",
    "coverage",
    ".coverage",
    ".eggs",
    "*.egg-info",
    # IDE
    ".idea",
    ".vscode",
    ".vs",
    "__pypackages__",
    # Unity (critical - contains massive build cache)
    "Library",
    "Temp",
    "Logs",
    "UserSettings",
    "MemoryCaptures",
    "Recordings",
    # Unreal Engine
    "Intermediate",
    "Saved",
    "DerivedDataCache",
    # Godot
    ".godot",
    ".import",
    # Misc
    "tmp",
    ".tmp",
}


def detect_language(file_path: Path) -> str:
    """
    Detect programming language from file extension.

    Args:
        file_path: Path to source file

    Returns:
        Language name or 'Unknown'
    """
    extension = file_path.suffix.lower()
    return LANGUAGE_EXTENSIONS.get(extension, "Unknown")


def load_gitignore(directory: Path) -> pathspec.PathSpec | None:
    """
    Load .gitignore file and create pathspec matcher.

    Args:
        directory: Root directory to search for .gitignore

    Returns:
        PathSpec object if .gitignore found, None otherwise
    """
    if not PATHSPEC_AVAILABLE:
        logger.warning("pathspec not installed - .gitignore support disabled")
        logger.warning("Install with: pip install pathspec")
        return None

    gitignore_path = directory / ".gitignore"
    if not gitignore_path.exists():
        logger.debug(f"No .gitignore found in {directory}")
        return None

    try:
        with open(gitignore_path, encoding="utf-8") as f:
            spec = pathspec.PathSpec.from_lines("gitwildmatch", f)
        logger.info(f"Loaded .gitignore from {gitignore_path}")
        return spec
    except Exception as e:
        logger.warning(f"Failed to load .gitignore: {e}")
        return None


def should_exclude_dir(dir_name: str, excluded_dirs: set) -> bool:
    """
    Check if directory should be excluded from analysis.

    Args:
        dir_name: Directory name
        excluded_dirs: Set of directory names to exclude

    Returns:
        True if directory should be excluded
    """
    return any(fnmatch(dir_name, pattern) for pattern in excluded_dirs)


def walk_directory(
    root: Path,
    patterns: list[str] | None = None,
    gitignore_spec: pathspec.PathSpec | None = None,
    excluded_dirs: set | None = None,
    *,
    output_dir: Path | None = None,
) -> list[Path]:
    """
    Walk directory tree and collect source files.

    Args:
        root: Root directory to walk
        patterns: Optional file patterns to include (e.g., ['*.py', '*.js'])
        gitignore_spec: Optional PathSpec object for .gitignore rules
        excluded_dirs: Set of directory names to exclude
        output_dir: Generated skill directory to prune if inside the source

    Returns:
        List of source file paths
    """
    if excluded_dirs is None:
        excluded_dirs = DEFAULT_EXCLUDED_DIRS

    files = []
    root = Path(root).resolve()

    for current_dir, filenames in walk_project(
        root, excluded_dirs, gitignore_spec, output_dir=output_dir
    ):
        for filename in filenames:
            file_path = current_dir / filename

            # Check .gitignore rules
            if gitignore_spec:
                try:
                    rel_path = file_path.relative_to(root)
                    if gitignore_spec.match_file(str(rel_path)):
                        logger.debug(f"Skipping (gitignore): {rel_path}")
                        continue
                except ValueError:
                    # File is outside root, skip it
                    continue

            # Check file extension
            if file_path.suffix.lower() not in LANGUAGE_EXTENSIONS:
                continue

            # Check file patterns if provided
            if patterns and not any(file_path.match(pattern) for pattern in patterns):
                continue

            files.append(file_path)

    return sorted(files)


def _is_export_script(file: Path, root: Path) -> bool:
    """Recognize support scripts bundled with a nested static HTML export."""
    if file.suffix.lower() != ".js":
        return False
    return any(
        parent.name in {"assets", "_static"}
        and parent.parent != Path(".")
        and (root / parent.parent / "index.html").is_file()
        for parent in file.relative_to(root).parents
    )


def walk_markdown_files(
    root: Path,
    gitignore_spec: pathspec.PathSpec | None = None,
    excluded_dirs: set | None = None,
    *,
    output_dir: Path | None = None,
) -> list[Path]:
    """
    Walk directory tree and collect markdown documentation files.

    Args:
        root: Root directory to walk
        gitignore_spec: Optional PathSpec object for .gitignore rules
        excluded_dirs: Set of directory names to exclude
        output_dir: Generated skill directory to prune if inside the source

    Returns:
        List of markdown file paths
    """
    if excluded_dirs is None:
        excluded_dirs = DEFAULT_EXCLUDED_DIRS

    files = []
    root = Path(root).resolve()

    for current_dir, filenames in walk_project(
        root, excluded_dirs, gitignore_spec, output_dir=output_dir
    ):
        for filename in filenames:
            file_path = current_dir / filename

            # Check .gitignore rules
            if gitignore_spec:
                try:
                    rel_path = file_path.relative_to(root)
                    if gitignore_spec.match_file(str(rel_path)):
                        logger.debug(f"Skipping (gitignore): {rel_path}")
                        continue
                except ValueError:
                    continue

            # Check if documentation file (markdown or RST)
            if file_path.suffix.lower() not in DOC_EXTENSIONS:
                continue

            files.append(file_path)

    return sorted(files)


def categorize_markdown_file(file_path: Path, root: Path) -> str:
    """
    Categorize a markdown file based on its location and filename.

    Args:
        file_path: Path to the markdown file
        root: Root directory of the project

    Returns:
        Category name (e.g., 'overview', 'guides', 'architecture')
    """
    try:
        rel_path = file_path.relative_to(root)
    except ValueError:
        return "other"

    # Check root-level files by filename
    if len(rel_path.parts) == 1:
        filename_lower = file_path.stem.lower().replace("-", "_").replace(" ", "_")
        for key, category in ROOT_DOC_CATEGORIES.items():
            if key in filename_lower:
                return category
        return "overview"  # Default for root .md files

    # Keep retired rules identifiable after flattening. Match whole words
    # so neither "archive" nor "search" lands in the "arch" category.
    if is_historical_reference(rel_path):
        return "archive"
    for part in rel_path.parts[:-1]:
        normalized = part.lower().replace("-", "_").replace(" ", "_")
        for word in (normalized, *normalized.split("_")):
            if word in FOLDER_CATEGORIES:
                return FOLDER_CATEGORIES[word]

    # Default category
    return "other"


def extract_markdown_structure(content: str) -> dict[str, Any]:
    """
    Extract structure from markdown content (headers, code blocks, links).

    Args:
        content: Markdown file content

    Returns:
        Dictionary with extracted structure
    """
    structure = {
        "title": None,
        "headers": [],
        "code_blocks": [],
        "links": [],
        "word_count": len(content.split()),
        "line_count": len(content.split("\n")),
    }

    lines = content.split("\n")

    # Extract headers
    for i, line in enumerate(lines):
        header_match = re.match(r"^(#{1,6})\s+(.+)$", line)
        if header_match:
            level = len(header_match.group(1))
            text = header_match.group(2).strip()
            structure["headers"].append(
                {
                    "level": level,
                    "text": text,
                    "line": i + 1,
                }
            )
            # First h1 is the title
            if level == 1 and structure["title"] is None:
                structure["title"] = text

    # Extract code blocks (fenced)
    code_block_pattern = re.compile(r"```(\w*)\n(.*?)```", re.DOTALL)
    for match in code_block_pattern.finditer(content):
        language = match.group(1) or "text"
        code = match.group(2).strip()
        if len(code) > 0:
            structure["code_blocks"].append(
                {
                    "language": language,
                    "code": code,  # Full code - no truncation
                    "full_length": len(code),
                }
            )

    # Extract links
    link_pattern = re.compile(r"\[([^\]]+)\]\(([^)]+)\)")
    for match in link_pattern.finditer(content):
        structure["links"].append(
            {
                "text": match.group(1),
                "url": match.group(2),
            }
        )

    return structure


def extract_rst_structure(content: str) -> dict[str, Any]:
    """
    Extract structure from ReStructuredText (RST) content.

    Uses the enhanced unified RST parser for comprehensive extraction.

    RST uses underline-style headers:
        Title
        =====

        Section
        -------

        Subsection
        ~~~~~~~~~~

    Args:
        content: RST file content

    Returns:
        Dictionary with extracted structure including:
        - title: Document title
        - headers: List of headers with levels
        - code_blocks: Code blocks with language and content
        - tables: Tables with rows and headers
        - links: External links
        - cross_references: Internal cross-references
        - word_count: Total word count
        - line_count: Total line count
    """
    # Use the enhanced unified RST parser
    try:
        from skill_seekers.cli.parsers.extractors import RstParser

        parser = RstParser()
        result = parser.parse_string(content, "<string>")

        if result.success and result.document:
            doc = result.document

            # Convert to legacy structure format for backward compatibility
            structure = {
                "title": doc.title,
                "headers": [
                    {"level": h.level, "text": h.text, "line": h.source_line} for h in doc.headings
                ],
                "code_blocks": [
                    {
                        "language": cb.language or "text",
                        "code": cb.code,  # Full code - no truncation
                        "full_length": len(cb.code),
                        "quality_score": cb.quality_score,
                    }
                    for cb in doc.code_blocks
                ],
                "tables": [
                    {
                        "caption": t.caption,
                        "headers": t.headers,
                        "rows": t.rows,
                        "row_count": t.num_rows,
                        "col_count": t.num_cols,
                    }
                    for t in doc.tables
                ],
                "links": [
                    {"text": x.text or x.target, "url": x.target} for x in doc.external_links
                ],
                "cross_references": [
                    {"type": x.ref_type.value, "target": x.target} for x in doc.internal_links
                ],
                "word_count": len(content.split()),
                "line_count": len(content.split("\n")),
                # New enhanced fields
                "_enhanced": True,
                "_extraction_stats": {
                    "total_blocks": doc.stats.total_blocks,
                    "code_blocks": len(doc.code_blocks),
                    "tables": len(doc.tables),
                    "headings": len(doc.headings),
                    "cross_references": len(doc.internal_links),
                },
            }
            return structure
    except Exception as e:
        # Fall back to basic extraction if unified parser fails
        logger.warning(f"Enhanced RST parser failed: {e}, using basic parser")

    # Legacy basic extraction (fallback)
    structure = {
        "title": None,
        "headers": [],
        "code_blocks": [],
        "tables": [],
        "links": [],
        "cross_references": [],
        "word_count": len(content.split()),
        "line_count": len(content.split("\n")),
        "_enhanced": False,
    }

    lines = content.split("\n")
    underline_chars = ["=", "-", "~", "^", '"', "'", "`", ":", "."]

    # Extract headers (RST style: text on one line, underline on next)
    for i in range(len(lines) - 1):
        current_line = lines[i].strip()
        next_line = lines[i + 1].strip()

        if (
            current_line
            and next_line
            and len(set(next_line)) == 1
            and next_line[0] in underline_chars
            and len(next_line) >= len(current_line) - 2
        ):
            level = underline_chars.index(next_line[0]) + 1
            text = current_line.strip()
            structure["headers"].append({"level": level, "text": text, "line": i + 1})
            if structure["title"] is None:
                structure["title"] = text

    # Basic code block extraction
    code_block_pattern = re.compile(
        r"\.\.\s+code-block::\s+(\w+)\s*\n\s+(.*?)(?=\n\S|\Z)", re.DOTALL
    )
    for match in code_block_pattern.finditer(content):
        language = match.group(1) or "text"
        code = match.group(2).strip()
        if code:
            structure["code_blocks"].append(
                {
                    "language": language,
                    "code": code,  # Full code - no truncation
                    "full_length": len(code),
                }
            )

    # Basic link extraction
    link_pattern = re.compile(r"`([^<`]+)\s+<([^>]+)>`_")
    for match in link_pattern.finditer(content):
        structure["links"].append({"text": match.group(1).strip(), "url": match.group(2)})

    return structure


def generate_markdown_summary(
    content: str, structure: dict[str, Any], max_length: int = 500
) -> str:
    """
    Generate a summary of markdown content.

    Args:
        content: Full markdown content
        structure: Extracted structure from extract_markdown_structure()
        max_length: Maximum summary length

    Returns:
        Summary string
    """
    # Start with title if available
    summary_parts = []

    if structure.get("title"):
        summary_parts.append(f"**{structure['title']}**")

    # Add header outline (first 5 h2/h3 headers)
    h2_h3 = [h for h in structure.get("headers", []) if h["level"] in (2, 3)][:5]
    if h2_h3:
        sections = [h["text"] for h in h2_h3]
        summary_parts.append(f"Sections: {', '.join(sections)}")

    # Extract first paragraph (skip headers and empty lines)
    lines = content.split("\n")
    first_para = []
    in_para = False
    for line in lines:
        stripped = line.strip()
        if stripped.startswith("#") or stripped.startswith("```"):
            if in_para:
                break
            continue
        if stripped:
            in_para = True
            first_para.append(stripped)
        elif in_para:
            break

    if first_para:
        para_text = " ".join(first_para)
        if len(para_text) > 200:
            para_text = para_text[:200] + "..."
        summary_parts.append(para_text)

    # Add stats
    stats = f"({structure.get('word_count', 0)} words, {len(structure.get('code_blocks', []))} code blocks)"
    summary_parts.append(stats)

    summary = "\n".join(summary_parts)
    if len(summary) > max_length:
        summary = summary[:max_length] + "..."

    return summary


def process_markdown_docs(
    directory: Path,
    output_dir: Path,
    depth: str = "deep",
    gitignore_spec: pathspec.PathSpec | None = None,
    enhance_with_ai: bool = False,
    ai_mode: str = "none",
    agent: str | None = None,
) -> dict[str, Any]:
    """
    Process all markdown documentation files in a directory.

    Args:
        directory: Root directory to scan
        output_dir: Output directory for processed docs
        depth: Processing depth ('surface', 'deep', 'full')
        gitignore_spec: Optional .gitignore spec
        enhance_with_ai: Whether to use AI enhancement
        ai_mode: AI mode ('none', 'auto', 'api', 'local')

    Returns:
        Dictionary with processed documentation data
    """
    logger.info("Scanning for markdown documentation...")

    # Find all markdown files
    md_files = walk_markdown_files(directory, gitignore_spec, output_dir=output_dir)
    logger.info(f"Found {len(md_files)} markdown files")

    if not md_files:
        return {"files": [], "categories": {}, "total_files": 0}

    # Process each file
    processed_docs = []
    categories = {}

    # Pre-import parsers once outside the loop
    try:
        from skill_seekers.cli.parsers.extractors import RstParser, MarkdownParser
    except ImportError:
        RstParser = None  # type: ignore[assignment,misc]
        MarkdownParser = None  # type: ignore[assignment,misc]
        logger.debug("Unified parsers not available, using legacy parsers")

    for md_path in md_files:
        try:
            content = md_path.read_text(encoding="utf-8", errors="ignore")
            rel_path = str(md_path.relative_to(directory))
            category = categorize_markdown_file(md_path, directory)

            doc_data = {
                "path": rel_path,
                "filename": md_path.name,
                "category": category,
                "size_bytes": len(content.encode("utf-8")),
            }

            # Preserve a title for navigation even when skipping deep parsing.
            if depth == "surface":
                heading = re.search(r"^#\s+(.+)$", content, re.MULTILINE)
                if heading:
                    doc_data["title"] = heading.group(1).strip()
                processed_docs.append(doc_data)
            else:
                # Deep/Full: extract structure and summary using unified parsers
                structure = None
                parsed_doc = None

                try:
                    if RstParser is None or MarkdownParser is None:
                        raise ImportError("Parsers not available")

                    # Use appropriate unified parser based on file extension
                    if md_path.suffix.lower() in RST_EXTENSIONS:
                        parser = RstParser()
                        result = parser.parse_string(content, str(md_path))
                        if result.success:
                            parsed_doc = result.document
                            # Convert to legacy structure format for backward compatibility
                            structure = {
                                "title": parsed_doc.title,
                                "headers": [
                                    {"level": h.level, "text": h.text, "line": h.source_line}
                                    for h in parsed_doc.headings
                                ],
                                "code_blocks": [
                                    {"language": cb.language, "code": cb.code}  # Full code
                                    for cb in parsed_doc.code_blocks
                                ],
                                "tables": len(parsed_doc.tables),
                                "cross_refs": len(parsed_doc.internal_links),
                                "directives": len(
                                    [b for b in parsed_doc.blocks if b.type.value == "admonition"]
                                ),
                                "word_count": parsed_doc.stats.total_blocks
                                if parsed_doc.stats
                                else 0,
                                "line_count": len(content.split("\n")),
                            }
                    else:
                        parser = MarkdownParser()
                        result = parser.parse_string(content, str(md_path))
                        if result.success:
                            parsed_doc = result.document
                            # Convert to legacy structure format
                            structure = {
                                "title": parsed_doc.title,
                                "headers": [
                                    {"level": h.level, "text": h.text, "line": h.source_line}
                                    for h in parsed_doc.headings
                                ],
                                "code_blocks": [
                                    {"language": cb.language, "code": cb.code}  # Full code
                                    for cb in parsed_doc.code_blocks
                                ],
                                "tables": len(parsed_doc.tables),
                                "images": len(parsed_doc.images),
                                "links": len(parsed_doc.external_links),
                                "word_count": parsed_doc.stats.total_blocks
                                if parsed_doc.stats
                                else 0,
                                "line_count": len(content.split("\n")),
                            }
                except ImportError:
                    # Fallback to old parsers if unified parsers not available
                    logger.debug("Unified parsers not available, using legacy parsers")
                    if md_path.suffix.lower() in RST_EXTENSIONS:
                        structure = extract_rst_structure(content)
                    else:
                        structure = extract_markdown_structure(content)

                # Generate summary
                if structure is None:
                    # Fallback if parsing failed
                    if md_path.suffix.lower() in RST_EXTENSIONS:
                        structure = extract_rst_structure(content)
                    else:
                        structure = extract_markdown_structure(content)

                summary = generate_markdown_summary(content, structure)

                doc_data.update(
                    {
                        "title": structure.get("title") or md_path.stem,
                        "structure": structure,
                        "summary": summary,
                        "content": content if depth == "full" else None,
                        "_enhanced": parsed_doc is not None,  # Mark if enhanced parser was used
                    }
                )

                # If we have rich parsed data, save it
                if parsed_doc:
                    doc_data["parsed_data"] = {
                        "tables": len(parsed_doc.tables),
                        "cross_references": len(parsed_doc.internal_links),
                        "code_blocks": len(parsed_doc.code_blocks),
                        "images": len(getattr(parsed_doc, "images", [])),
                        "quality_scores": {
                            "avg_code_quality": sum(
                                cb.quality_score or 0 for cb in parsed_doc.code_blocks
                            )
                            / len(parsed_doc.code_blocks)
                            if parsed_doc.code_blocks
                            else 0,
                        },
                    }

                processed_docs.append(doc_data)

            # Track categories
            if category not in categories:
                categories[category] = []
            categories[category].append(rel_path)

        except Exception as e:
            logger.warning(f"Failed to process {md_path}: {e}")
            continue

    # AI Enhancement (if enabled and enhance_level >= 2)
    if enhance_with_ai and ai_mode != "none" and processed_docs:
        logger.info("🤖 Enhancing documentation analysis with AI...")
        try:
            processed_docs = _enhance_docs_with_ai(processed_docs, ai_mode, agent=agent)
            logger.info("✅ AI documentation enhancement complete")
        except Exception as e:
            logger.warning(f"⚠️  AI enhancement failed: {e}")

    # Save processed docs to output
    docs_output_dir = output_dir / "documentation"
    docs_output_dir.mkdir(parents=True, exist_ok=True)

    # Category folders flatten the source tree. Keep both guides when
    # different subdirectories contain e.g. a README.md.
    used_paths: set[str] = set()
    for doc in processed_docs:
        try:
            src_path = directory / doc["path"]
            category = doc["category"]
            category_dir = docs_output_dir / category
            category_dir.mkdir(parents=True, exist_ok=True)

            # Copy file to category folder
            dest_path = reserve_reference_path(category_dir / doc["filename"], used_paths)
            shutil.copy2(src_path, dest_path)
            doc["reference"] = "references/" + dest_path.relative_to(output_dir).as_posix()
        except OSError as e:
            logger.warning(f"Failed to copy {doc['path']}: {e}")

    # Save documentation index
    index_data = {
        "total_files": len(processed_docs),
        "categories": categories,
        "files": processed_docs,
    }

    index_json = docs_output_dir / "documentation_index.json"
    with open(index_json, "w", encoding="utf-8") as f:
        json.dump(index_data, f, indent=2, default=str)

    # Save extraction summary (tables, cross-refs, etc.)
    enhanced_count = sum(1 for doc in processed_docs if doc.get("_enhanced", False))
    if enhanced_count > 0:
        total_tables = sum(doc.get("parsed_data", {}).get("tables", 0) for doc in processed_docs)
        total_xrefs = sum(
            doc.get("parsed_data", {}).get("cross_references", 0) for doc in processed_docs
        )
        total_code_blocks = sum(
            doc.get("parsed_data", {}).get("code_blocks", 0) for doc in processed_docs
        )

        extraction_summary = {
            "enhanced_files": enhanced_count,
            "total_files": len(processed_docs),
            "extraction_stats": {
                "tables": total_tables,
                "cross_references": total_xrefs,
                "code_blocks": total_code_blocks,
            },
            "parser_version": "unified_v1.0.0",
        }

        summary_json = docs_output_dir / "extraction_summary.json"
        with open(summary_json, "w", encoding="utf-8") as f:
            json.dump(extraction_summary, f, indent=2)

        logger.info(f"📊 Extraction Summary:")
        logger.info(f"   - Enhanced files: {enhanced_count}/{len(processed_docs)}")
        logger.info(f"   - Tables extracted: {total_tables}")
        logger.info(f"   - Cross-references: {total_xrefs}")
        logger.info(f"   - Code blocks: {total_code_blocks}")

    logger.info(
        f"✅ Processed {len(processed_docs)} documentation files in {len(categories)} categories"
    )
    logger.info(f"📁 Saved to: {docs_output_dir}")

    return index_data


def _enhance_docs_with_ai(docs: list[dict], ai_mode: str, agent: str | None = None) -> list[dict]:
    """
    Enhance documentation analysis with AI via AgentClient.

    Args:
        docs: List of processed document dictionaries
        ai_mode: AI mode ('api', 'local', or 'auto')
        agent: Local CLI agent name (e.g., "kimi", "claude")

    Returns:
        Enhanced document list
    """
    from skill_seekers.cli.agent_client import AgentClient

    client = AgentClient(mode=ai_mode, agent=agent)

    if not client.is_available():
        logger.warning("⚠️  No AI agent available for documentation enhancement")
        return docs

    # Batch documents for efficiency
    batch_size = 10
    docs_with_summary = [d for d in docs if d.get("summary")]
    if not docs_with_summary:
        return docs

    for i in range(0, len(docs_with_summary), batch_size):
        batch = docs_with_summary[i : i + batch_size]

        docs_text = "\n\n".join(
            [
                f"## {d.get('title', d['filename'])}\nCategory: {d['category']}\nSummary: {d.get('summary', 'N/A')}"
                for d in batch
            ]
        )

        if not docs_text:
            continue

        prompt = f"""Analyze these documentation files and provide:
1. A brief description of what each document covers
2. Key topics/concepts mentioned
3. How they relate to each other

Documents:
{docs_text}

Return JSON with format:
{{"enhancements": [{{"filename": "...", "description": "...", "key_topics": [...], "related_to": [...]}}]}}"""

        try:
            response = client.call(prompt, max_tokens=2000)
            if response:
                json_match = re.search(r"\{.*\}", response, re.DOTALL)
                if json_match:
                    enhancements = json.loads(json_match.group())
                    for enh in enhancements.get("enhancements", []):
                        for doc in batch:
                            if doc["filename"] == enh.get("filename"):
                                doc["ai_description"] = enh.get("description")
                                doc["ai_topics"] = enh.get("key_topics", [])
                                doc["ai_related"] = enh.get("related_to", [])
        except Exception as e:
            logger.warning(f"AI enhancement batch failed: {e}")

    return docs


def analyze_codebase(
    directory: Path,
    output_dir: Path,
    depth: str = "deep",
    languages: list[str] | None = None,
    file_patterns: list[str] | None = None,
    build_api_reference: bool = True,
    extract_comments: bool = True,
    build_dependency_graph: bool = True,
    detect_patterns: bool = True,
    extract_test_examples: bool = True,
    build_how_to_guides: bool = True,
    extract_config_patterns: bool = True,
    extract_docs: bool = True,
    enhance_level: int = 0,
    skill_name: str | None = None,
    skill_description: str | None = None,
    doc_version: str = "",
    agent: str | None = None,
    agent_cmd: str | None = None,
) -> dict[str, Any]:
    """
    Analyze local codebase and extract code knowledge.

    Args:
        directory: Directory to analyze
        output_dir: Output directory for results
        depth: Analysis depth (surface, deep, full)
        languages: Optional list of languages to analyze
        file_patterns: Optional file patterns to include
        build_api_reference: Generate API reference markdown
        extract_comments: Extract inline comments
        build_dependency_graph: Generate dependency graph and detect circular dependencies
        detect_patterns: Detect design patterns (Singleton, Factory, Observer, etc.)
        extract_test_examples: Extract usage examples from test files
        build_how_to_guides: Build how-to guides from workflow examples (C3.3)
        extract_config_patterns: Extract configuration patterns from config files (C3.4)
        extract_docs: Extract and process markdown documentation files (default: True)
        enhance_level: AI enhancement level (0=off, 1=SKILL.md only, 2=+config+arch+docs, 3=full)
        skill_name: Optional override for skill name (default: directory name)
        skill_description: Optional override for skill description

    Returns:
        Analysis results dictionary
    """
    # Determine AI enhancement settings based on level
    # Level 0: No AI enhancement
    # Level 1: SKILL.md only (handled in main.py)
    # Level 2: Architecture + Config AI enhancement
    # Level 3: Full AI enhancement (patterns, tests, config, architecture)
    enhance_patterns = enhance_level >= 3
    enhance_tests = enhance_level >= 3
    enhance_config = enhance_level >= 2
    enhance_architecture = enhance_level >= 2
    ai_mode = "auto" if enhance_level > 0 else "none"

    if enhance_level > 0:
        level_names = {1: "SKILL.md only", 2: "SKILL.md+Architecture+Config", 3: "full"}
        logger.info(
            f"🤖 AI Enhancement Level: {enhance_level} ({level_names.get(enhance_level, 'unknown')})"
        )
    # Resolve directory to absolute path to avoid relative_to() errors
    directory = Path(directory).resolve()

    logger.info(f"Analyzing codebase: {directory}")
    logger.info(f"Depth: {depth}")

    # Create output directory
    output_dir = Path(output_dir)
    if directory.is_relative_to(output_dir.resolve()):
        raise ValueError(
            f"Output {output_dir} contains the source {directory}. "
            "Choose a separate build folder such as --output output/project-guides."
        )
    output_dir.mkdir(parents=True, exist_ok=True)

    # Load .gitignore
    gitignore_spec = load_gitignore(directory)

    # Walk directory tree
    logger.info("Scanning directory tree...")
    files = walk_directory(
        directory, patterns=file_patterns, gitignore_spec=gitignore_spec, output_dir=output_dir
    )
    # A Markdown collection can include a rendered site. Avoid turning it
    # into a JavaScript API skill when all code is part of that export.
    if (
        files
        and extract_docs
        and not (languages or file_patterns)
        and all(_is_export_script(file, directory) for file in files)
        and any(
            p.suffix.lower() in MARKDOWN_EXTENSIONS and p.is_file() for p in directory.iterdir()
        )
    ):
        logger.info("Skipping %d bundled scripts in the documentation export", len(files))
        files = []

    logger.info(f"Found {len(files)} source files")

    # Filter by language if specified
    if languages:
        language_set = set(languages)
        files = [f for f in files if detect_language(f) in language_set]
        logger.info(f"Filtered to {len(files)} files for languages: {', '.join(languages)}")

    # Initialize code analyzer
    analyzer = CodeAnalyzer(depth=depth)

    # Analyze each file
    results: dict[str, Any] = {"files": []}
    analyzed_count = 0

    # Surface analysis maps paths. Avoid reading each source file only to
    # have CodeAnalyzer return an empty result.
    analysis_files = [] if depth == "surface" else files
    for file_path in analysis_files:
        try:
            content = file_path.read_text(encoding="utf-8", errors="ignore")
            language = detect_language(file_path)

            if language == "Unknown":
                continue

            # Analyze file
            analysis = analyzer.analyze_file(str(file_path), content, language)

            # Only include files with actual analysis results
            # Check for any meaningful content (classes, functions, imports, nodes, properties, etc.)
            # IMPORTANT: Include files with imports for framework detection (fixes #239)
            has_content = (
                analysis.get("classes")
                or analysis.get("functions")
                or analysis.get("imports")  # Include import-only files (fixes #239)
                or analysis.get("nodes")  # Godot scenes
                or analysis.get("properties")  # Godot resources
                or analysis.get("uniforms")  # Godot shaders
                or analysis.get("signals")  # GDScript signals
                or analysis.get("exports")  # GDScript exports
            )

            if analysis and has_content:
                results["files"].append(
                    {
                        "file": str(file_path.relative_to(directory)),
                        "language": language,
                        **analysis,
                    }
                )
                analyzed_count += 1

                if analyzed_count % 10 == 0:
                    logger.info(f"Analyzed {analyzed_count}/{len(files)} files...")

        except Exception as e:
            logger.warning(f"Error analyzing {file_path}: {e}")
            continue

    if depth == "surface" and files:
        paths = sorted(
            (path.relative_to(directory) for path in files),
            key=lambda path: (path.parent, path.name),
        )
        results["source_files"] = [path.as_posix() for path in paths]
        folder = output_dir / "source_map"
        folder.mkdir(exist_ok=True)
        with (folder / "files.md").open("w", encoding="utf-8") as guide:
            guide.write("# Source files\n")
            previous = None
            for path in paths:
                if path.parent != previous:
                    guide.write(
                        f"\n## {path.parent.as_posix() if path.parent.parts else 'Project root'}\n\n"
                    )
                    previous = path.parent
                guide.write(f"- `{path.as_posix()}`\n")
        logger.info("Mapped %d source files. Use --depth deep to extract signatures.", len(paths))
    else:
        logger.info(f"✅ Successfully analyzed {analyzed_count} files")

    # Save results
    output_json = output_dir / "code_analysis.json"
    with open(output_json, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2)

    logger.info(f"📁 Saved analysis to: {output_json}")

    # Build API reference if requested
    generated_files: dict[str, Path] = {}
    if build_api_reference and results["files"]:
        logger.info("Building API reference documentation...")
        builder = APIReferenceBuilder(results)
        api_output_dir = output_dir / "api_reference"
        generated_files = builder.build_reference(api_output_dir)
        logger.info(f"✅ Generated {len(generated_files)} API reference files")
        logger.info(f"📁 API reference: {api_output_dir}")

    # Build dependency graph if requested (C2.6)
    import_counts: dict[str, int] = {}
    if build_dependency_graph and files:
        logger.info("Building dependency graph...")
        dep_analyzer = DependencyAnalyzer()

        # Analyze dependencies for all files
        for file_path in files:
            try:
                content = file_path.read_text(encoding="utf-8", errors="ignore")
                language = detect_language(file_path)

                if language != "Unknown":
                    # Use relative path from directory for better graph
                    # readability. as_posix() keeps node keys '/'-separated on
                    # Windows too — import resolution matches on '/' suffixes,
                    # so backslash keys would silently produce zero edges (#425).
                    rel_path = file_path.relative_to(directory).as_posix()
                    dep_analyzer.analyze_file(rel_path, content, language)
            except Exception as e:
                logger.warning(f"Error analyzing dependencies for {file_path}: {e}")
                continue

        # Build the graph
        graph = dep_analyzer.build_graph()
        import_counts = dict(graph.in_degree())

        # An empty edge set on a multi-file codebase usually means import
        # RESOLUTION failed (imports were extracted but none mapped to a file
        # node), not that the code has no internal dependencies. A relative
        # import is internal by definition, so "relative imports extracted but
        # zero edges" is proof of breakage; without one, stay neutral — a
        # directory of independent scripts legitimately has no edges (#425).
        all_deps = [d for deps in dep_analyzer.file_dependencies.values() for d in deps]
        if graph.number_of_nodes() > 1 and graph.number_of_edges() == 0 and all_deps:
            if any(d.is_relative for d in all_deps):
                logger.warning(
                    "⚠️  Dependency graph has %d files but 0 edges even though "
                    "relative (internal) imports were extracted — import "
                    "resolution failed. Please report this with your OS and "
                    "project layout: "
                    "https://github.com/yusufkaraaslan/Skill_Seekers/issues",
                    graph.number_of_nodes(),
                )
            else:
                logger.warning(
                    "⚠️  Dependency graph has %d files but 0 edges (%d imports "
                    "extracted, none resolved to project files). If this "
                    "project's modules import each other, resolution failed — "
                    "please report it.",
                    graph.number_of_nodes(),
                    len(all_deps),
                )

        # Detect circular dependencies
        cycles = dep_analyzer.detect_cycles()
        if cycles:
            logger.warning(
                "⚠️  Found %s%d circular dependencies:",
                "at least " if dep_analyzer.cycles_truncated else "",
                len(cycles),
            )
            for i, cycle in enumerate(cycles[:5], 1):  # Show first 5
                cycle_str = " → ".join(cycle) + f" → {cycle[0]}"
                logger.warning(f"  {i}. {cycle_str}")
            if len(cycles) > 5:
                logger.warning(f"  ... and {len(cycles) - 5} more")
        else:
            logger.info("✅ No circular dependencies found")

        # Save dependency graph data
        dep_output_dir = output_dir / "dependencies"
        dep_output_dir.mkdir(parents=True, exist_ok=True)

        # Export as JSON
        dep_json = dep_output_dir / "dependency_graph.json"
        with open(dep_json, "w", encoding="utf-8") as f:
            json.dump(dep_analyzer.export_json(), f, indent=2)
        logger.info(f"📁 Saved dependency graph: {dep_json}")

        # Export as Mermaid diagram
        mermaid_file = dep_output_dir / "dependency_graph.mmd"
        mermaid_file.write_text(dep_analyzer.export_mermaid())
        logger.info(f"📁 Saved Mermaid diagram: {mermaid_file}")

        # Save statistics
        stats = dep_analyzer.get_statistics()
        stats_file = dep_output_dir / "statistics.json"
        with open(stats_file, "w", encoding="utf-8") as f:
            json.dump(stats, f, indent=2)
        logger.info(
            f"📊 Statistics: {stats['total_files']} files, "
            f"{stats['total_dependencies']} dependencies, "
            f"{stats['circular_dependencies']} cycles"
        )

        # Try to export as DOT (requires pydot)
        try:
            dot_file = dep_output_dir / "dependency_graph.dot"
            dep_analyzer.export_dot(str(dot_file))
        except Exception:
            pass  # pydot not installed, skip DOT export

    # Detect design patterns if requested (C3.1)
    if detect_patterns and files:
        logger.info("Detecting design patterns...")
        from skill_seekers.cli.pattern_recognizer import PatternRecognizer

        # Step 1: Detect patterns WITHOUT enhancement (collect all first)
        pattern_recognizer = PatternRecognizer(depth=depth, enhance_with_ai=False)
        pattern_results = []

        for file_path in files:
            try:
                content = file_path.read_text(encoding="utf-8", errors="ignore")
                language = detect_language(file_path)

                if language != "Unknown":
                    report = pattern_recognizer.analyze_file(str(file_path), content, language)

                    if report.patterns:
                        pattern_results.append(report.to_dict())
            except Exception as e:
                logger.warning(f"Pattern detection failed for {file_path}: {e}")
                continue

        # Step 2: Enhance ALL patterns at once (batched across all files)
        if enhance_patterns and pattern_results:
            logger.info("🤖 Enhancing patterns with AI (batched)...")
            from skill_seekers.cli.ai_enhancer import PatternEnhancer

            enhancer = PatternEnhancer()

            # Flatten all patterns from all files
            all_patterns = []
            pattern_map = []  # Track (report_idx, pattern_idx) for each pattern

            for report_idx, report in enumerate(pattern_results):
                for pattern_idx, pattern in enumerate(report.get("patterns", [])):
                    all_patterns.append(pattern)
                    pattern_map.append((report_idx, pattern_idx))

            if all_patterns:
                # Enhance all patterns in batches (this is where batching happens!)
                enhanced_patterns = enhancer.enhance_patterns(all_patterns)

                # Map enhanced patterns back to their reports
                for i, (report_idx, pattern_idx) in enumerate(pattern_map):
                    if i < len(enhanced_patterns):
                        pattern_results[report_idx]["patterns"][pattern_idx] = enhanced_patterns[i]

        # Save pattern results with multi-level filtering (Issue #240)
        if pattern_results:
            pattern_output = output_dir / "patterns"
            pattern_output.mkdir(parents=True, exist_ok=True)

            # Import filtering utilities
            from skill_seekers.cli.pattern_recognizer import create_multi_level_report

            # Create multi-level report
            multi_level = create_multi_level_report(pattern_results)
            stats = multi_level["statistics"]

            # Save all patterns (unfiltered)
            all_patterns_json = pattern_output / "all_patterns.json"
            with open(all_patterns_json, "w", encoding="utf-8") as f:
                json.dump(pattern_results, f, indent=2)

            # Save high-confidence patterns (>= 0.70) for detailed analysis
            high_confidence_json = pattern_output / "high_confidence_patterns.json"
            with open(high_confidence_json, "w", encoding="utf-8") as f:
                json.dump(multi_level["high_confidence"], f, indent=2)

            # Save critical patterns (>= 0.80) for ARCHITECTURE.md
            critical_json = pattern_output / "critical_patterns.json"
            with open(critical_json, "w", encoding="utf-8") as f:
                json.dump(multi_level["critical"], f, indent=2)

            # Save summary statistics
            summary_json = pattern_output / "summary.json"
            with open(summary_json, "w", encoding="utf-8") as f:
                json.dump(
                    {
                        "statistics": stats,
                        "thresholds": multi_level["thresholds"],
                        "files_analyzed": len(pattern_results),
                    },
                    f,
                    indent=2,
                )

            # Log results with breakdown by confidence
            logger.info(f"✅ Detected {stats['total']} patterns in {len(pattern_results)} files")
            logger.info(f"   🔴 Critical (≥0.80): {stats['critical_count']} patterns")
            logger.info(f"   🟠 High (≥0.70): {stats['high_confidence_count']} patterns")
            logger.info(f"   🟡 Medium (≥0.60): {stats['medium_count']} patterns")
            logger.info(f"   ⚪ Low (<0.60): {stats['low_count']} patterns")
            logger.info(f"📁 Saved to: {pattern_output}/")
        else:
            logger.info("No design patterns detected")

    # Extract test examples if requested (C3.2)
    if extract_test_examples and files:
        logger.info("Extracting usage examples from test files...")
        from skill_seekers.cli.test_example_extractor import TestExampleExtractor

        # Create extractor
        test_extractor = TestExampleExtractor(
            min_confidence=0.5,
            max_per_file=10,
            languages=languages,
            enhance_with_ai=enhance_tests,
        )

        # Extract examples from directory
        try:
            example_report = test_extractor.extract_from_directory(directory, recursive=True)

            if example_report.total_examples > 0:
                # Save results
                examples_output = output_dir / "test_examples"
                examples_output.mkdir(parents=True, exist_ok=True)

                # Save as JSON
                examples_json = examples_output / "test_examples.json"
                with open(examples_json, "w", encoding="utf-8") as f:
                    json.dump(example_report.to_dict(), f, indent=2)

                # Save as Markdown
                examples_md = examples_output / "test_examples.md"
                examples_md.write_text(example_report.to_markdown(), encoding="utf-8")

                logger.info(
                    f"✅ Extracted {example_report.total_examples} test examples "
                    f"({example_report.high_value_count} high-value)"
                )
                logger.info(f"📁 Saved to: {examples_output}")
            else:
                logger.info("No test examples extracted")

        except Exception as e:
            logger.warning(f"Test example extraction failed: {e}")
            example_report = None

    # Build how-to guides from workflow examples (C3.3)
    if build_how_to_guides and extract_test_examples and files:
        logger.info("Building how-to guides from workflow examples...")
        try:
            from skill_seekers.cli.how_to_guide_builder import HowToGuideBuilder

            # Create guide builder (uses same enhance level as test examples)
            guide_builder = HowToGuideBuilder(enhance_with_ai=enhance_tests)

            # Build guides from workflow examples
            tutorials_dir = output_dir / "tutorials"

            # Get workflow examples from the example_report if available
            if (
                "example_report" in locals()
                and example_report
                and example_report.total_examples > 0
            ):
                # Convert example_report to list of dicts for processing
                examples_list = example_report.to_dict().get("examples", [])

                guide_collection = guide_builder.build_guides_from_examples(
                    examples_list,
                    grouping_strategy="ai-tutorial-group",
                    output_dir=tutorials_dir,
                    enhance_with_ai=enhance_tests,
                    ai_mode=ai_mode,
                )

                if guide_collection and guide_collection.total_guides > 0:
                    # Save collection summary
                    collection_json = tutorials_dir / "guide_collection.json"
                    with open(collection_json, "w", encoding="utf-8") as f:
                        json.dump(guide_collection.to_dict(), f, indent=2)

                    logger.info(f"✅ Built {guide_collection.total_guides} how-to guides")
                    logger.info(f"📁 Saved to: {tutorials_dir}")
                else:
                    logger.info("No how-to guides generated (insufficient workflow examples)")
            else:
                logger.info("No workflow examples available for guide generation")

        except Exception as e:
            logger.warning(f"How-to guide building failed: {e}")

    # Extract configuration patterns (C3.4)
    if extract_config_patterns:
        logger.info("Extracting configuration patterns...")
        try:
            config_extractor = ConfigExtractor(output_dir=output_dir)

            # Extract config patterns from directory
            extraction_result = config_extractor.extract_from_directory(directory)

            if extraction_result.config_files:
                # Convert to dict for enhancement
                result_dict = config_extractor.to_dict(extraction_result)

                # AI Enhancement (if enabled - level 2+)
                if enhance_config and ai_mode != "none":
                    try:
                        from skill_seekers.cli.config_enhancer import ConfigEnhancer

                        logger.info(f"🤖 Enhancing config analysis with AI (mode: {ai_mode})...")
                        enhancer = ConfigEnhancer(mode=ai_mode, agent=agent)
                        result_dict = enhancer.enhance_config_result(result_dict)
                        logger.info("✅ AI enhancement complete")
                    except Exception as e:
                        logger.warning(f"⚠️  Config AI enhancement failed: {e}")

                # Save results
                config_output = output_dir / "config_patterns"
                config_output.mkdir(parents=True, exist_ok=True)

                # Save as JSON
                config_json = config_output / "config_patterns.json"
                with open(config_json, "w", encoding="utf-8") as f:
                    json.dump(result_dict, f, indent=2)

                # Save as Markdown (basic - AI enhancements in JSON only for now)
                config_md = config_output / "config_patterns.md"
                config_md.write_text(extraction_result.to_markdown(), encoding="utf-8")

                # Count total settings across all files
                total_settings = sum(len(cf.settings) for cf in extraction_result.config_files)
                total_patterns = sum(len(cf.patterns) for cf in extraction_result.config_files)

                logger.info(
                    f"✅ Extracted {len(extraction_result.config_files)} config files "
                    f"with {total_settings} settings and {total_patterns} detected patterns"
                )

                if "ai_enhancements" in result_dict:
                    insights = result_dict["ai_enhancements"].get("overall_insights", {})
                    if insights.get("security_issues_found"):
                        logger.info(
                            f"🔐 Security issues found: {insights['security_issues_found']}"
                        )

                logger.info(f"📁 Saved to: {config_output}")
            else:
                logger.info("No configuration files found")

        except Exception as e:
            logger.warning(f"Config pattern extraction failed: {e}")

    # Detect architectural patterns (C3.7)
    # Always run this - it provides high-level overview
    logger.info("Analyzing architectural patterns...")
    from skill_seekers.cli.architectural_pattern_detector import ArchitecturalPatternDetector

    arch_detector = ArchitecturalPatternDetector(enhance_with_ai=enhance_architecture, agent=agent)
    arch_report = arch_detector.analyze(directory, results["files"], output_dir=output_dir)

    # Save architecture analysis if we have patterns OR frameworks (fixes #239)
    if arch_report.patterns or arch_report.frameworks_detected:
        arch_output = output_dir / "architecture"
        arch_output.mkdir(parents=True, exist_ok=True)

        # Save as JSON
        arch_json = arch_output / "architectural_patterns.json"
        with open(arch_json, "w", encoding="utf-8") as f:
            json.dump(arch_report.to_dict(), f, indent=2)

        if arch_report.patterns:
            logger.info(f"🏗️  Detected {len(arch_report.patterns)} architectural patterns")
            for pattern in arch_report.patterns:
                logger.info(f"   - {pattern.pattern_name} (confidence: {pattern.confidence:.2f})")
        else:
            logger.info("No clear architectural patterns detected")

        if arch_report.frameworks_detected:
            logger.info(f"📦 Detected {len(arch_report.frameworks_detected)} frameworks")

        logger.info(f"📁 Saved to: {arch_json}")
    else:
        logger.info("No architectural patterns or frameworks detected")

    # Analyze signal flow patterns (C3.10) - Godot projects only
    signal_analysis = None
    has_godot_files = any(
        f.get("language") in ("GDScript", "GodotScene", "GodotResource", "GodotShader")
        for f in results.get("files", [])
    )

    if has_godot_files:
        logger.info("Analyzing signal flow patterns (Godot)...")
        try:
            signal_analyzer = SignalFlowAnalyzer(results)
            signal_output = signal_analyzer.save_analysis(output_dir, ai_mode)
            signal_analysis = signal_analyzer.analyze()

            stats = signal_analysis["statistics"]
            logger.info(f"📡 Signal Analysis Complete:")
            logger.info(f"   - {stats['total_signals']} signal declarations")
            logger.info(f"   - {stats['total_connections']} signal connections")
            logger.info(f"   - {stats['total_emissions']} signal emissions")
            logger.info(f"   - {len(signal_analysis['patterns'])} patterns detected")
            logger.info(f"📁 Saved to: {signal_output}")
        except Exception as e:
            logger.warning(f"Signal flow analysis failed: {e}")

    # Extract markdown documentation (C3.9)
    docs_data = None
    if extract_docs:
        logger.info("Extracting project documentation...")
        try:
            # Determine AI enhancement for docs (level 2+)
            enhance_docs_ai = enhance_level >= 2
            docs_data = process_markdown_docs(
                directory=directory,
                output_dir=output_dir,
                depth=depth,
                gitignore_spec=gitignore_spec,
                enhance_with_ai=enhance_docs_ai,
                ai_mode=ai_mode,
                agent=agent,
            )

            if docs_data and docs_data.get("total_files", 0) > 0:
                logger.info(
                    f"✅ Extracted {docs_data['total_files']} documentation files "
                    f"in {len(docs_data.get('categories', {}))} categories"
                )
            else:
                logger.info("No markdown documentation files found")
        except Exception as e:
            logger.warning(f"Documentation extraction failed: {e}")
            docs_data = None

    # Generate SKILL.md and references/ directory
    logger.info("Generating SKILL.md and references...")
    _generate_skill_md(
        output_dir=output_dir,
        directory=directory,
        results=results,
        depth=depth,
        api_files=generated_files,
        import_counts=import_counts,
        build_dependency_graph=build_dependency_graph,
        detect_patterns=detect_patterns,
        extract_test_examples=extract_test_examples,
        extract_config_patterns=extract_config_patterns,
        extract_docs=extract_docs,
        docs_data=docs_data,
        docs_only=not files and bool(docs_data and docs_data.get("files")),
        skill_name=skill_name,
        skill_description=skill_description,
        doc_version=doc_version,
    )

    return results


def _generate_skill_md(
    output_dir: Path,
    directory: Path,
    results: dict[str, Any],
    depth: str,
    api_files: dict[str, Path],
    build_dependency_graph: bool,
    detect_patterns: bool,
    extract_test_examples: bool,
    extract_config_patterns: bool,
    extract_docs: bool = True,
    docs_data: dict[str, Any] | None = None,
    skill_name: str | None = None,
    skill_description: str | None = None,
    doc_version: str = "",
    docs_only: bool = False,
    import_counts: dict[str, int] | None = None,
):
    """Generate the local skill entry point from the available analysis and guides."""
    repo_name = directory.name
    skill_name = skill_slug(skill_name or repo_name)
    categories, selected = _select_guides(docs_data or {})
    description = skill_description
    if not description:
        if docs_only and selected:
            titles = list(dict.fromkeys(_doc_title(doc) for doc in selected))
            description = f"Use {skill_name} to find guidance in {', '.join(titles[:3])}."
        else:
            description = f"Use when changing or reviewing {skill_name} code, APIs and tests."

    skill_content = frontmatter(skill_name, description, doc_version=doc_version)
    if docs_only:
        skill_content += f"# {skill_name} documentation\n\n"
        skill_content += (
            "Open the guide for the task and cite the relevant section. "
            "Check any version-specific examples against the target version.\n\n"
        )
    else:
        skill_content += f"# {repo_name} Codebase\n\n"
        skill_content += (
            "Find the relevant module, then check its implementation and tests before changing "
            "behavior. Treat inferred patterns as leads to verify against the source.\n\n"
        )
        languages = _get_language_stats(results["files"])
        if languages:
            scope = ", ".join(f"{lang} ({count})" for lang, count in languages.items())
            skill_content += f"Analyzed files by language at `{depth}` depth — {scope}.\n\n"
        if api_files:
            skill_content += _format_api_section(api_files, results["files"], import_counts or {})
        elif results.get("source_files"):
            skill_content += (
                "## Find a module\n\n"
                "Open the [source file map](references/source_map/files.md) and inspect the "
                "matching project file for signatures and behavior.\n\n"
            )

    if extract_docs and selected:
        skill_content += _format_documentation_section(categories, selected)
    if extract_test_examples:
        skill_content += _format_examples_section(output_dir)
    if detect_patterns:
        skill_content += _format_patterns_section(output_dir)
    skill_content += _format_architecture_section(output_dir)
    if extract_config_patterns:
        skill_content += _format_config_section(output_dir)
    skill_content += _format_signal_flow_section(output_dir, results)

    # Point to files the converter produced instead of listing enabled flags.
    if build_dependency_graph and (output_dir / "dependencies/dependency_graph.json").is_file():
        skill_content += (
            "For cross-module changes, inspect the "
            "[dependency graph](references/dependencies/dependency_graph.json).\n\n"
        )
    if (output_dir / "tutorials").is_dir():
        skill_content += "For worked examples, see `references/tutorials/`.\n\n"

    # Write SKILL.md
    skill_path = output_dir / "SKILL.md"
    skill_path.write_text(skill_content, encoding="utf-8")

    line_count = len(skill_content.split("\n"))
    logger.info(f"✅ Generated SKILL.md: {skill_path} ({line_count} lines)")

    # Generate references/ directory structure
    _generate_references(output_dir)


def _get_language_stats(files: list[dict]) -> dict[str, int]:
    """Count files by language from analysis results."""
    stats = {}
    for file_data in files:
        # files is a list of dicts with 'language' key
        lang = file_data.get("language", "Unknown")
        if lang != "Unknown":
            stats[lang] = stats.get(lang, 0) + 1
    return stats


def _format_patterns_section(output_dir: Path) -> str:
    """Format design patterns section from patterns/all_patterns.json."""
    patterns_file = output_dir / "patterns" / "all_patterns.json"
    if not patterns_file.exists():
        return ""

    try:
        with open(patterns_file, encoding="utf-8") as f:
            patterns_data = json.load(f)
    except Exception:
        return ""

    if not patterns_data:
        return ""

    # Count patterns by type (deduplicate by class, keep highest confidence)
    pattern_counts = {}
    by_class = {}

    for pattern_file in patterns_data:
        for pattern in pattern_file.get("patterns", []):
            ptype = pattern.get("pattern_type", "Unknown")
            cls = pattern.get("class_name", "")
            confidence = pattern.get("confidence", 0)

            # Skip low confidence
            if confidence < 0.7:
                continue

            # Deduplicate by class
            key = f"{cls}:{ptype}"
            if key not in by_class or by_class[key]["confidence"] < confidence:
                by_class[key] = pattern

            # Count by type
            pattern_counts[ptype] = pattern_counts.get(ptype, 0) + 1

    if not pattern_counts:
        return ""

    content = "## Inferred design patterns (confidence ≥ 0.7)\n\n"

    # Top 5 pattern types
    for ptype, count in sorted(pattern_counts.items(), key=lambda x: x[1], reverse=True)[:5]:
        content += f"- **{ptype}**: {count} instances\n"

    content += f"\n*Total: {len(by_class)} high-confidence patterns*\n\n"
    content += "*See `references/patterns/` for complete pattern analysis*\n\n"
    return content


def _format_examples_section(output_dir: Path) -> str:
    """Format code examples section from test_examples/test_examples.json."""
    examples_file = output_dir / "test_examples" / "test_examples.json"
    if not examples_file.exists():
        return ""

    try:
        with open(examples_file, encoding="utf-8") as f:
            examples_data = json.load(f)
    except Exception:
        return ""

    examples = examples_data.get("examples", [])
    if not examples:
        return ""

    content = "## Examples from tests\n\n"
    # Short, complete examples are safer than truncating a long code block.
    previews = [ex for ex in examples if 0 < len(ex.get("code", "")) <= 600]
    for ex in sorted(previews, key=lambda x: x.get("complexity_score", 0), reverse=True)[:2]:
        lang = ex.get("language", "python").lower()
        code = ex["code"]
        content += f"{ex.get('description', 'Example')}\n\n"
        content += fenced_code(code, lang) + "\n\n"
    content += "[All extracted examples](references/test_examples/test_examples.md)\n\n"
    return content


def _format_api_section(
    api_files: dict[str, Path], files: list[dict[str, Any]], import_counts: dict[str, int]
) -> str:
    """Link module names and public symbols to actual files emitted by APIReferenceBuilder."""
    content = "## API reference\n\n"
    entries = [item for item in files if item["file"] in api_files]
    if len(entries) > 12:
        # Prefer conventional entry points and widely imported modules, then
        # give each folder a turn before showing a second file from any one.
        def priority(item: dict) -> tuple:
            path = Path(item["file"])
            entry = path.stem in {"main", "__main__", "cli", "index", "app", "lib"}
            return (not entry, -import_counts.get(item["file"], 0), len(path.parts), path)

        first_in_folder = {}
        remaining = []
        for item in sorted(entries, key=priority):
            folder = Path(item["file"]).parent
            if folder in first_in_folder:
                remaining.append(item)
            else:
                first_in_folder[folder] = item
        entries = [*first_in_folder.values(), *remaining]
    for item in entries[:12]:
        source = item["file"]
        filename = api_files[source].name
        link = reference_link(Path(source).as_posix(), f"references/api_reference/{filename}")
        symbols = [
            symbol["name"]
            for kind in ("classes", "functions")
            for symbol in item.get(kind, [])
            if symbol.get("name") and not symbol["name"].startswith("_")
        ]
        content += f"- {link}"
        if symbols:
            content += " — " + ", ".join(f"`{name}`" for name in symbols[:4])
        content += "\n"
    if len(entries) > 12:
        content += f"- {len(entries) - 12} more modules in `references/api_reference/`\n"
    return content + "\n"


def _format_architecture_section(output_dir: Path) -> str:
    """Format architecture section from architecture/architectural_patterns.json."""
    arch_file = output_dir / "architecture" / "architectural_patterns.json"
    if not arch_file.exists():
        return ""

    try:
        with open(arch_file, encoding="utf-8") as f:
            arch_data = json.load(f)
    except Exception:
        return ""

    patterns = arch_data.get("patterns", [])
    if not patterns:
        return ""

    content = "## 🏗️ Architecture Overview\n\n"

    content += "**Detected Architectural Patterns:**\n\n"
    for pattern in patterns[:5]:
        name = pattern.get("pattern_name", "Unknown")
        confidence = pattern.get("confidence", 0)
        indicators = pattern.get("indicators", [])

        content += f"- **{name}** (confidence: {confidence:.2f})\n"
        if indicators:
            content += f"  - Indicators: {', '.join(indicators[:3])}\n"

    content += f"\n*Total: {len(patterns)} architectural patterns detected*\n\n"
    content += "*See `references/architecture/` for complete architectural analysis*\n\n"
    return content


def _format_config_section(output_dir: Path) -> str:
    """Format configuration patterns section."""
    config_file = output_dir / "config_patterns" / "config_patterns.json"
    if not config_file.exists():
        return ""

    try:
        with open(config_file, encoding="utf-8") as f:
            config_data = json.load(f)
    except Exception:
        return ""

    config_files = config_data.get("config_files", [])
    if not config_files:
        return ""

    total_settings = sum(len(cf.get("settings", [])) for cf in config_files)
    total_patterns = sum(len(cf.get("patterns", [])) for cf in config_files)

    content = "## ⚙️ Configuration Patterns\n\n"
    content += f"**Configuration Files Analyzed:** {len(config_files)}\n"
    content += f"**Total Settings:** {total_settings}\n"
    content += f"**Patterns Detected:** {total_patterns}\n\n"

    # List config file types found
    file_types = {}
    for cf in config_files:
        ctype = cf.get("config_type", "unknown")
        file_types[ctype] = file_types.get(ctype, 0) + 1

    if file_types:
        content += "**Configuration Types:**\n"
        for ctype, count in sorted(file_types.items(), key=lambda x: x[1], reverse=True):
            content += f"- {ctype}: {count} files\n"
        content += "\n"

    content += "*See `references/config_patterns/` for detailed configuration analysis*\n\n"
    return content


def _format_signal_flow_section(output_dir: Path, results: dict[str, Any]) -> str:
    """Format signal flow analysis section (C3.10 - Godot projects)."""
    signal_file = output_dir / "signals" / "signal_flow.json"
    if not signal_file.exists():
        return ""

    try:
        with open(signal_file, encoding="utf-8") as f:
            signal_data = json.load(f)
    except Exception:
        return ""

    stats = signal_data.get("statistics", {})
    patterns = signal_data.get("patterns", {})

    # Only show section if there are signals
    if stats.get("total_signals", 0) == 0:
        return ""

    content = "## 📡 Signal Flow Analysis\n\n"
    content += "*From C3.10 signal flow analysis (Godot Event System)*\n\n"

    # Statistics
    content += "**Signal Statistics:**\n"
    content += f"- **Total Signals**: {stats.get('total_signals', 0)}\n"
    content += f"- **Signal Connections**: {stats.get('total_connections', 0)}\n"
    content += f"- **Signal Emissions**: {stats.get('total_emissions', 0)}\n"
    content += f"- **Signal Density**: {stats.get('signal_density', 0):.2f} signals per file\n\n"

    # Most connected signals
    most_connected = stats.get("most_connected_signals", [])
    if most_connected:
        content += "**Most Connected Signals:**\n"
        for sig in most_connected[:5]:
            content += f"- `{sig['signal']}`: {sig['connection_count']} connections\n"
        content += "\n"

    # Detected patterns
    if patterns:
        content += "**Detected Event Patterns:**\n"
        for pattern_name, pattern_data in patterns.items():
            if pattern_data.get("detected"):
                confidence = pattern_data.get("confidence", 0)
                description = pattern_data.get("description", "")
                content += f"- **{pattern_name}** (confidence: {confidence:.2f})\n"
                content += f"  - {description}\n"
        content += "\n"

    # Test framework detection
    test_files = [f for f in results.get("files", []) if f.get("test_framework")]

    if test_files:
        frameworks = {}
        total_tests = 0
        for f in test_files:
            fw = f.get("test_framework")
            test_count = len(f.get("test_functions", []))
            frameworks[fw] = frameworks.get(fw, 0) + 1
            total_tests += test_count

        content += "**Test Framework Detection:**\n"
        for fw, count in frameworks.items():
            content += f"- **{fw}**: {count} test files, {total_tests} test cases\n"
        content += "\n"

    content += "*See `references/signals/` for complete signal flow analysis*\n\n"
    return content


def _doc_title(doc: dict[str, Any]) -> str:
    """Keep source headings on one line, even in the discovery metadata."""
    title = doc.get("title") or doc["filename"]
    return " ".join(title.split())[:120]


def _select_guides(docs_data: dict[str, Any]) -> tuple[dict[str, list[dict]], list[dict]]:
    """Share the same sample of reachable guides between metadata and navigation."""
    files = [doc for doc in docs_data.get("files", []) if doc.get("reference")]
    # Keep small collections fully navigable. For large ones show several
    # categories before spending the remaining space on individual guides.
    by_category: dict[str, list[dict[str, Any]]] = {}
    for doc in files:
        by_category.setdefault(doc["category"], []).append(doc)

    # Take one guide from each category per round so a large first folder
    # cannot push setup and workflow guides off the entry point.
    priority = {"overview": 0, "getting-started": 1, "guides": 2, "other": 4, "archive": 5}
    categories = sorted(by_category, key=lambda category: priority.get(category, 3))
    for guides in by_category.values():
        guides.sort(key=lambda doc: Path(doc["filename"]).stem.lower() not in {"readme", "index"})
    rounds = zip_longest(*(by_category[category] for category in categories))
    selected = islice((doc for batch in rounds for doc in batch if doc), 20)
    return {category: by_category[category] for category in categories}, list(selected)


def _format_documentation_section(by_category: dict[str, list[dict]], selected: list[dict]) -> str:
    """Link to the files actually copied into the skill, with a bounded directory map."""
    content = "## Project documentation\n\n"
    counts = Counter(doc["category"] for doc in selected)
    for category, guides in by_category.items():
        count = counts[category]
        if len(by_category) > 1:
            label = "API" if category == "api" else category.replace("-", " ").title()
            content += f"### {label}\n\n"
        for doc in guides[:count]:
            content += "- " + reference_link(_doc_title(doc), doc["reference"])
            if doc.get("ai_description"):
                content += " — " + " ".join(doc["ai_description"].split())[:150]
            content += "\n"
        if len(guides) > count:
            content += f"- {len(guides) - count} more in `references/documentation/{category}/`\n"
        content += "\n"

    # AI-enhanced topics if available
    all_topics = [
        topic
        for guides in by_category.values()
        for doc in guides
        for topic in doc.get("ai_topics", [])
    ]

    if all_topics:
        # Deduplicate and count
        topic_counts = Counter(all_topics)
        top_topics = [t for t, _ in topic_counts.most_common(10)]
        content += f"**Key Topics:** {', '.join(top_topics)}\n\n"

    return content


def _reference_hash(path: Path) -> str:
    """Fingerprint one rendered file without loading a large analysis twice."""
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _generate_references(output_dir: Path) -> None:
    """Move this run's output into references and retire unchanged stale copies.

    Keep a local inventory outside references so copied skills need no extra
    state. Never use a path from the inventory as a deletion target. Walk the
    generated folders and compare both the path and previous content hash.
    """
    references_dir = output_dir / "references"
    inventory = output_dir / ".skill-seekers-references.json"
    if references_dir.is_symlink() or inventory.is_symlink():
        raise ValueError(f"Cannot refresh linked skill output under {output_dir}")
    references_dir.mkdir(exist_ok=True)
    previous = {}
    if inventory.is_file():
        try:
            data = json.loads(inventory.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                previous = data
        except (ValueError, OSError) as exc:
            logger.warning("Cannot read reference history, retaining old files: %s", exc)

    current = {}
    for name in (
        "api_reference",
        "source_map",
        "dependencies",
        "patterns",
        "test_examples",
        "tutorials",
        "config_patterns",
        "architecture",
        "documentation",
    ):
        source = output_dir / name
        target = references_dir / name
        if target.is_symlink() or source.is_symlink():
            raise ValueError(f"Cannot refresh linked reference directory: {name}")
        if source.is_dir():
            # Merge into the existing directory. A wholesale replacement
            # would erase any user notes alongside the generated guides.
            target.mkdir(exist_ok=True)
            for item in sorted(source.rglob("*")):
                relative = item.relative_to(output_dir)
                destination = references_dir / relative
                if item.is_symlink() or destination.is_symlink():
                    raise ValueError(f"Cannot refresh linked reference: {relative}")
                if item.is_dir():
                    destination.mkdir(exist_ok=True)
                    continue
                shutil.copy2(item, destination)
                current[relative.as_posix()] = _reference_hash(destination)
            shutil.rmtree(source)

        if previous and target.is_dir():
            for path in target.rglob("*"):
                key = path.relative_to(references_dir).as_posix()
                if key in current or key not in previous or path.is_symlink() or not path.is_file():
                    continue
                if _reference_hash(path) == previous[key]:
                    path.unlink()
                else:
                    logger.warning("Keeping locally edited reference %s", key)

    inventory.write_text(json.dumps(current, sort_keys=True), encoding="utf-8")
    logger.info("✅ Generated references directory: %s", references_dir)


class CodebaseAnalyzer(SkillConverter):
    """SkillConverter wrapper around the analyze_codebase / _generate_skill_md functions."""

    SOURCE_TYPE = "local"

    def __init__(self, config: dict[str, Any]):
        super().__init__(config)
        self.directory = Path(config.get("directory", ".")).resolve()
        self.output_dir = Path(config.get("output_dir", f"output/{self.name}"))
        self.depth = config.get("depth", "deep")
        self.languages = config.get("languages")
        self.file_patterns = config.get("file_patterns")
        self.build_api_reference = config.get("build_api_reference", True)
        self.extract_comments = config.get("extract_comments", True)
        self.build_dependency_graph = config.get("build_dependency_graph", True)
        self.detect_patterns = config.get("detect_patterns", True)
        self.extract_test_examples = config.get("extract_test_examples", True)
        self.build_how_to_guides = config.get("build_how_to_guides", True)
        self.extract_config_patterns = config.get("extract_config_patterns", True)
        self.extract_docs = config.get("extract_docs", True)
        self.enhance_level = config.get("enhance_level", 0)
        self.skill_name = config.get("skill_name") or self.name
        self.skill_description = config.get("skill_description")
        self.doc_version = config.get("doc_version", "")
        self._results: dict[str, Any] | None = None

    def _load_cached_data(self) -> None:
        """Local analysis builds the skill during extraction, so reuse requires an existing build."""
        entry = self.output_dir / "SKILL.md"
        if not entry.is_file():
            raise FileNotFoundError(
                f"No local skill at {entry}. Run once without --skip-scrape to build it."
            )

    def extract(self):
        """SkillConverter interface — delegates to analyze_codebase()."""
        self._results = analyze_codebase(
            directory=self.directory,
            output_dir=self.output_dir,
            depth=self.depth,
            languages=self.languages,
            file_patterns=self.file_patterns,
            build_api_reference=self.build_api_reference,
            extract_comments=self.extract_comments,
            build_dependency_graph=self.build_dependency_graph,
            detect_patterns=self.detect_patterns,
            extract_test_examples=self.extract_test_examples,
            build_how_to_guides=self.build_how_to_guides,
            extract_config_patterns=self.extract_config_patterns,
            extract_docs=self.extract_docs,
            enhance_level=self.enhance_level,
            agent=self.config.get("agent"),
            agent_cmd=self.config.get("agent_cmd"),
            skill_name=self.skill_name,
            skill_description=self.skill_description,
            doc_version=self.doc_version,
        )

    def build_skill(self):
        """SkillConverter interface — no-op because analyze_codebase() already calls _generate_skill_md()."""
        # analyze_codebase() generates SKILL.md internally via _generate_skill_md(),
        # so there is nothing additional to do here.
        pass
