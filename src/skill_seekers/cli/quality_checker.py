#!/usr/bin/env python3
"""
Quality Checker for AI Skills
Validates skill quality, checks links, and generates quality reports.

Usage:
    python3 quality_checker.py output/react/
    python3 quality_checker.py output/godot/ --verbose
"""

import re
import sys
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import unquote

from skill_seekers.cli.skill_markdown import read_frontmatter, split_frontmatter
from skill_seekers.cli.utils import reference_paths

# Fenced code blocks (``` or ~~~) and inline code spans. Stripped before
# completeness pattern matching so code examples don't trigger prose heuristics.
_FENCED_CODE_RE = re.compile(
    r"^ {0,3}(?P<fence>(?P<char>[`~])(?P=char){2,})(?P<info>[^\n]*)\n"
    r".*?(?:^ {0,3}(?P=fence)(?P=char)*[ \t]*\r?$|\Z)",
    re.MULTILINE | re.DOTALL,
)
_INLINE_CODE_RE = re.compile(r"`[^`\n]+`")
_WORD_RE = re.compile(r"\b[\w]+(?:['’-][\w]+)*\b", re.UNICODE)
_SENTENCE_RE = re.compile(r"(?<=[.!?])[\"')\]]*(?=\s|$)")
_READABILITY_LANGUAGE_POLICY = (
    "English-language formulas; may be inaccurate for non-English content"
)
_LONG_SENTENCE_WORDS = 30
_LONG_PARAGRAPH_WORDS = 200


def _strip_code(text: str) -> str:
    """Return ``text`` with fenced code blocks and inline code removed.

    Completeness heuristics (workflow steps, prerequisites, error handling) are
    about the skill's prose guidance, not its code samples — a ``# Step 1:``
    comment inside a ```python block is not a workflow step (#229).
    """
    without_fenced = _FENCED_CODE_RE.sub("", text)
    return _INLINE_CODE_RE.sub("", without_fenced)


def _strip_frontmatter(text: str) -> str:
    """Return ``text`` without a leading YAML frontmatter block."""
    return split_frontmatter(text)[1]


def check_local_links(skill_dir: Path, content: str) -> list[tuple[str, str, bool]]:
    """Check inline Markdown file targets in SKILL.md prose without visiting external URLs.

    Only the file part is checked. Anchor spelling varies between Markdown renderers.
    """
    links = []
    prose = _strip_code(_strip_frontmatter(content))
    for label, target in re.findall(r"\[((?:\\.|[^\]\\])*)\]\(([^)]+)\)", prose):
        target = target.strip()
        if re.match(r"^(?:[a-zA-Z][\w+.-]*:|//|#)", target):
            continue
        path = unquote(target.partition("#")[0].partition("?")[0])
        if not path:
            continue
        try:
            exists = (skill_dir / path).exists()
        except (ValueError, OSError):
            exists = False
        links.append((label, target, exists))
    return links


def linked_references(skill_dir: Path, content: str, references: list[Path]) -> set[Path]:
    """Return distinct reference files directly reachable from the skill entry point."""
    targets = set()
    for _label, target, exists in check_local_links(skill_dir, content):
        if not exists:
            continue
        path = Path(unquote(target.partition("#")[0].partition("?")[0]))
        if path.parts[:1] == ("references",) and ".." not in path.parts:
            targets.add(skill_dir / path)
    return targets.intersection(references)


def _count_syllables(word: str) -> int:
    """Estimate English syllables for the provisional readability metrics."""
    letters = re.sub(r"[^a-z]", "", word.lower())
    if not letters:
        return 1
    if len(letters) <= 3:
        return 1

    syllables = len(re.findall(r"[aeiouy]+", letters))
    if syllables > 1 and letters.endswith(("e", "es", "ed")) and not letters.endswith(("le", "ye")):
        syllables -= 1
    return max(1, syllables)


@dataclass(frozen=True)
class _ReadabilityMetrics:
    """Internal readability values calculated from prose only."""

    reading_ease: float
    grade_level: float
    average_sentence_length: float
    average_paragraph_length: float
    long_sentence_lengths: tuple[int, ...]
    long_paragraph_lengths: tuple[int, ...]


def _calculate_readability(text: str) -> _ReadabilityMetrics | None:
    """Calculate provisional English readability metrics for Markdown prose."""
    prose = _strip_code(_strip_frontmatter(text)).strip()
    if not prose:
        return None

    sentences = [sentence for sentence in _SENTENCE_RE.split(prose) if sentence.strip()]
    sentence_word_counts = [len(_WORD_RE.findall(sentence)) for sentence in sentences]
    sentence_word_counts = [count for count in sentence_word_counts if count]
    if not sentence_word_counts:
        return None

    paragraphs = [paragraph for paragraph in re.split(r"\n\s*\n", prose) if paragraph.strip()]
    paragraph_word_counts = []
    paragraph_sentence_counts = []
    for paragraph in paragraphs:
        word_count = len(_WORD_RE.findall(paragraph))
        if not word_count:
            continue
        paragraph_word_counts.append(word_count)
        paragraph_sentence_counts.append(
            len(
                [
                    sentence
                    for sentence in _SENTENCE_RE.split(paragraph)
                    if _WORD_RE.search(sentence)
                ]
            )
        )
    word_count = sum(sentence_word_counts)
    syllable_count = sum(_count_syllables(word) for word in _WORD_RE.findall(prose))
    sentence_count = len(sentence_word_counts)
    paragraph_count = len(paragraph_word_counts)

    words_per_sentence = word_count / sentence_count
    syllables_per_word = syllable_count / word_count
    reading_ease = 206.835 - (1.015 * words_per_sentence) - (84.6 * syllables_per_word)
    grade_level = (0.39 * words_per_sentence) + (11.8 * syllables_per_word) - 15.59

    return _ReadabilityMetrics(
        reading_ease=reading_ease,
        grade_level=grade_level,
        average_sentence_length=words_per_sentence,
        average_paragraph_length=sum(paragraph_sentence_counts) / paragraph_count,
        long_sentence_lengths=tuple(
            count for count in sentence_word_counts if count > _LONG_SENTENCE_WORDS
        ),
        long_paragraph_lengths=tuple(
            count for count in paragraph_word_counts if count > _LONG_PARAGRAPH_WORDS
        ),
    )


@dataclass
class QualityIssue:
    """Represents a quality issue found during validation."""

    level: str  # 'error', 'warning', 'info'
    category: str  # 'enhancement', 'content', 'links', 'structure'
    message: str
    file: str | None = None
    line: int | None = None


@dataclass
class QualityReport:
    """Complete quality report for a skill."""

    skill_name: str
    skill_path: Path
    errors: list[QualityIssue] = field(default_factory=list)
    warnings: list[QualityIssue] = field(default_factory=list)
    info: list[QualityIssue] = field(default_factory=list)

    def add_error(self, category: str, message: str, file: str = None, line: int = None):
        """Add an error to the report."""
        self.errors.append(QualityIssue("error", category, message, file, line))

    def add_warning(self, category: str, message: str, file: str = None, line: int = None):
        """Add a warning to the report."""
        self.warnings.append(QualityIssue("warning", category, message, file, line))

    def add_info(self, category: str, message: str, file: str = None, line: int = None):
        """Add info to the report."""
        self.info.append(QualityIssue("info", category, message, file, line))

    @property
    def has_errors(self) -> bool:
        """Check if there are any errors."""
        return len(self.errors) > 0

    @property
    def has_warnings(self) -> bool:
        """Check if there are any warnings."""
        return len(self.warnings) > 0

    @property
    def is_excellent(self) -> bool:
        """Check if quality is excellent (no errors, no warnings)."""
        return not self.has_errors and not self.has_warnings

    @property
    def quality_score(self) -> float:
        """Calculate quality score (0-100)."""
        # Start with perfect score
        score = 100.0

        # Deduct points for issues
        score -= len(self.errors) * 15  # -15 per error
        score -= len(self.warnings) * 5  # -5 per warning

        # Never go below 0
        return max(0.0, score)

    @property
    def quality_grade(self) -> str:
        """Get quality grade (A-F)."""
        score = self.quality_score
        if score >= 90:
            return "A"
        elif score >= 80:
            return "B"
        elif score >= 70:
            return "C"
        elif score >= 60:
            return "D"
        else:
            return "F"


class SkillQualityChecker:
    """Validates skill quality and generates reports."""

    def __init__(self, skill_dir: Path):
        """Initialize quality checker.

        Args:
            skill_dir: Path to skill directory
        """
        self.skill_dir = Path(skill_dir)
        self.skill_md_path = self.skill_dir / "SKILL.md"
        self.references_dir = self.skill_dir / "references"
        self.report = QualityReport(skill_name=self.skill_dir.name, skill_path=self.skill_dir)

    def check_all(self) -> QualityReport:
        """Run all quality checks and return report.

        Returns:
            QualityReport: Complete quality report
        """
        # Basic structure checks
        self._check_skill_structure()

        # Enhancement verification
        self._check_enhancement_quality()

        # Content quality checks
        self._check_content_quality()

        # Provisional English readability checks
        self._check_readability()

        # Link validation
        self._check_links()

        # Completeness checks
        self._check_skill_completeness()

        return self.report

    def _check_skill_structure(self):
        """Check basic skill structure."""
        # Check SKILL.md exists
        if not self.skill_md_path.exists():
            self.report.add_error("structure", "SKILL.md file not found", str(self.skill_md_path))
            return

        # Check references directory exists
        if not self.references_dir.exists():
            self.report.add_warning(
                "structure",
                "references/ directory not found - skill may be incomplete",
                str(self.references_dir),
            )
        elif not reference_paths(self.skill_dir):
            self.report.add_warning(
                "structure",
                "references/ directory is empty - no reference documentation found",
                str(self.references_dir),
            )

    def _check_enhancement_quality(self):
        """Check if SKILL.md was properly enhanced."""
        if not self.skill_md_path.exists():
            return

        raw = self.skill_md_path.read_text(encoding="utf-8")
        body = _strip_frontmatter(raw)
        # Ignore placeholders inside examples taken from a source.
        content = _strip_code(body)
        # Leftover template fields are actionable regardless of whether AI ran.
        template_indicators = [
            "TODO:",
            "[Add description]",
            "[Framework specific tips]",
            "coming soon",
        ]

        for indicator in template_indicators:
            if indicator.lower() in content.lower():
                self.report.add_warning(
                    "enhancement",
                    f'Replace the template placeholder "{indicator}" with verified guidance.',
                    "SKILL.md",
                )

        if not any(line.strip() and not line.startswith("#") for line in content.splitlines()):
            self.report.add_warning(
                "enhancement",
                "Add instructions or links that explain how to use this skill.",
                "SKILL.md",
            )
        elif not read_frontmatter(raw).get("description") and not (
            _FENCED_CODE_RE.search(body)
            or re.search(r"(?m)^(?:#{1,6}\s|[-*+]\s|\d+[.)]\s)|\]\(", content)
        ):
            # Plain text without a task description, steps, examples or
            # links gives an agent little guidance on when to apply it.
            self.report.add_warning(
                "enhancement",
                "Show a usage example or describe the task this text helps complete.",
                "SKILL.md",
            )

    def _check_content_quality(self):
        """Check discoverability and the paths an agent would follow."""
        if not self.skill_md_path.exists():
            return

        content = self.skill_md_path.read_text(encoding="utf-8")
        fields = read_frontmatter(content)
        if not fields:
            self.report.add_error(
                "content", "Missing or invalid YAML frontmatter in SKILL.md", "SKILL.md", 1
            )
        else:
            name = fields.get("name")
            if not isinstance(name, str) or not name.strip():
                self.report.add_error(
                    "content", "Missing skill name in YAML frontmatter", "SKILL.md", 2
                )
            description = fields.get("description")
            if not isinstance(description, str) or not description.strip():
                self.report.add_warning(
                    "content",
                    "Describe when to use this skill in the YAML description.",
                    "SKILL.md",
                )
            elif len(description) > 1024:
                self.report.add_warning(
                    "content", "Shorten the description to 1024 characters.", "SKILL.md"
                )
            else:
                self.report.add_info(
                    "content", "✓ YAML frontmatter includes description", "SKILL.md"
                )

        # Check code block language tags
        code_blocks_without_lang = sum(
            1 for block in _FENCED_CODE_RE.finditer(content) if not block["info"].strip()
        )
        if code_blocks_without_lang:
            self.report.add_warning(
                "content",
                f"Found {code_blocks_without_lang} code blocks without language tags",
                "SKILL.md",
            )

        # A routing guide can be useful with no code and only one section.
        refs = reference_paths(self.skill_dir)
        if refs:
            linked = linked_references(self.skill_dir, content, refs)
            self.report.add_info(
                "content",
                f"Direct links to {len(linked)} of {len(refs)} reference files",
                "SKILL.md",
            )
            if not linked and not (
                "scripts/search.py" in content
                and (self.skill_dir / "scripts/search.py").is_file()
                and (self.skill_dir / "scripts/index.db").is_file()
            ):
                self.report.add_warning(
                    "content",
                    "Link the main tasks to their reference files in SKILL.md.",
                    "SKILL.md",
                )

    def _check_readability(self):
        """Report provisional English readability metrics for SKILL.md prose.

        Deliberately info-only. ``quality_score`` deducts 5 points per warning and
        ``quality --threshold`` exits non-zero in CI, so emitting readability as
        warnings would drop scores by up to 10 points and fail existing quality
        gates on skills that had not changed. Readability is advisory, unlike a
        missing section, so it reports without affecting the score.
        """
        if not self.skill_md_path.exists():
            return

        metrics = _calculate_readability(self.skill_md_path.read_text(encoding="utf-8"))
        if metrics is None:
            return

        self.report.add_info(
            "readability",
            (
                f"Readability ({_READABILITY_LANGUAGE_POLICY}): "
                f"Flesch Reading Ease {metrics.reading_ease:.1f}; "
                f"Flesch-Kincaid Grade Level {metrics.grade_level:.1f}; "
                f"average sentence length {metrics.average_sentence_length:.1f} words; "
                f"average paragraph length {metrics.average_paragraph_length:.1f} sentences"
            ),
            "SKILL.md",
        )

        if metrics.long_sentence_lengths:
            self.report.add_info(
                "readability",
                (
                    f"Readability: {len(metrics.long_sentence_lengths)} sentence(s) exceed "
                    f"{_LONG_SENTENCE_WORDS} words; longest is "
                    f"{max(metrics.long_sentence_lengths)} words"
                ),
                "SKILL.md",
            )

        if metrics.long_paragraph_lengths:
            self.report.add_info(
                "readability",
                (
                    f"Readability: {len(metrics.long_paragraph_lengths)} paragraph(s) exceed "
                    f"{_LONG_PARAGRAPH_WORDS} words; longest is "
                    f"{max(metrics.long_paragraph_lengths)} words"
                ),
                "SKILL.md",
            )

    def _check_links(self):
        """Check internal markdown links."""
        if not self.skill_md_path.exists():
            return

        content = self.skill_md_path.read_text(encoding="utf-8")

        links = check_local_links(self.skill_dir, content)
        broken = [(text, link) for text, link, exists in links if not exists]
        for text, link in broken:
            self.report.add_warning("links", f"Broken link: [{text}]({link})", "SKILL.md")
        if links and not broken:
            self.report.add_info(
                "links", f"✓ All {len(links)} internal link targets exist", "SKILL.md"
            )

    def _check_skill_completeness(self):
        """Check skill completeness based on best practices.

        Validates that skills include verification/prerequisites sections,
        error handling guidance, and clear workflow steps.

        Pattern matching runs against prose only (fenced code blocks and inline
        code are stripped first) so a ``# Step 1:`` comment inside a code
        example is not mistaken for real workflow guidance (#229).
        """
        if not self.skill_md_path.exists():
            return

        raw = self.skill_md_path.read_text(encoding="utf-8")
        content = _strip_code(raw)

        # Check for grounding/verification section (prerequisites)
        grounding_patterns = [
            r"before\s+(executing|running|proceeding|you\s+start)",
            r"verify\s+that",
            r"prerequisites?",
            r"requirements?:",
            r"make\s+sure\s+you\s+have",
        ]
        has_grounding = any(
            re.search(pattern, content, re.IGNORECASE) for pattern in grounding_patterns
        )
        if has_grounding:
            self.report.add_info(
                "completeness", "✓ Found verification/prerequisites section", "SKILL.md"
            )
        else:
            self.report.add_info(
                "completeness",
                "Consider adding prerequisites section - helps the LLM verify conditions first",
                "SKILL.md",
            )

        # Check for error handling/troubleshooting guidance
        error_patterns = [
            r"if\s+.*\s+(fails?|errors?)",
            r"troubleshoot",
            r"common\s+(issues?|problems?)",
            r"error\s+handling",
            r"when\s+things\s+go\s+wrong",
        ]
        has_error_handling = any(
            re.search(pattern, content, re.IGNORECASE) for pattern in error_patterns
        )
        if has_error_handling:
            self.report.add_info(
                "completeness", "✓ Found error handling/troubleshooting guidance", "SKILL.md"
            )
        else:
            self.report.add_info(
                "completeness",
                "Consider adding troubleshooting section for common issues",
                "SKILL.md",
            )

        # Check for workflow steps (numbered or sequential indicators)
        step_patterns = [
            r"step\s+\d",
            r"##\s+\d\.",
            r"first,?\s+",
            r"then,?\s+",
            r"finally,?\s+",
            r"next,?\s+",
        ]
        steps_found = sum(
            1 for pattern in step_patterns if re.search(pattern, content, re.IGNORECASE)
        )
        if steps_found >= 3:
            self.report.add_info(
                "completeness",
                f"✓ Found clear workflow indicators ({steps_found} step markers)",
                "SKILL.md",
            )
        elif steps_found > 0:
            self.report.add_info(
                "completeness",
                f"Some workflow guidance found ({steps_found} markers) - consider adding numbered steps for clarity",
                "SKILL.md",
            )


def print_report(report: QualityReport, verbose: bool = False):
    """Print quality report to console.

    Args:
        report: Quality report to print
        verbose: Show all info messages
    """
    print("\n" + "=" * 60)
    print(f"QUALITY REPORT: {report.skill_name}")
    print("=" * 60)
    print()

    # Quality score
    print(f"Quality Score: {report.quality_score:.1f}/100 (Grade: {report.quality_grade})")
    print()

    # Errors
    if report.errors:
        print(f"❌ ERRORS ({len(report.errors)}):")
        for issue in report.errors:
            location = (
                f" ({issue.file}:{issue.line})"
                if issue.file and issue.line
                else f" ({issue.file})"
                if issue.file
                else ""
            )
            print(f"   [{issue.category}] {issue.message}{location}")
        print()

    # Warnings
    if report.warnings:
        print(f"⚠️  WARNINGS ({len(report.warnings)}):")
        for issue in report.warnings:
            location = (
                f" ({issue.file}:{issue.line})"
                if issue.file and issue.line
                else f" ({issue.file})"
                if issue.file
                else ""
            )
            print(f"   [{issue.category}] {issue.message}{location}")
        print()

    # Info (only in verbose mode)
    if verbose and report.info:
        print(f"ℹ️  INFO ({len(report.info)}):")
        for issue in report.info:
            location = f" ({issue.file})" if issue.file else ""
            print(f"   [{issue.category}] {issue.message}{location}")
        print()

    # Summary
    if report.is_excellent:
        print("✅ EXCELLENT! No issues found.")
    elif not report.has_errors:
        print("✓ GOOD! No errors, but some warnings to review.")
    else:
        print("❌ NEEDS IMPROVEMENT! Please fix errors before packaging.")

    print()


def main():
    """Main entry point."""
    import argparse

    parser = argparse.ArgumentParser(
        description="Check skill quality and generate report",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Basic quality check
  python3 quality_checker.py output/react/

  # Verbose mode (show all info)
  python3 quality_checker.py output/godot/ --verbose

  # Exit with error code if issues found
  python3 quality_checker.py output/django/ --strict
""",
    )

    parser.add_argument("skill_directory", help="Path to skill directory (e.g., output/react/)")

    parser.add_argument("--verbose", "-v", action="store_true", help="Show all info messages")

    parser.add_argument(
        "--strict", action="store_true", help="Exit with error code if any warnings or errors found"
    )

    args = parser.parse_args()

    # Check if directory exists
    skill_dir = Path(args.skill_directory)
    if not skill_dir.exists():
        print(f"❌ Directory not found: {skill_dir}")
        sys.exit(1)

    # Run quality checks
    checker = SkillQualityChecker(skill_dir)
    report = checker.check_all()

    # Print report
    print_report(report, verbose=args.verbose)

    # Exit code
    if args.strict and (report.has_errors or report.has_warnings) or report.has_errors:
        sys.exit(1)
    else:
        sys.exit(0)


if __name__ == "__main__":
    main()
