"""Arguments for looking up local documentation without building a skill."""

from .base import SubcommandParser


class ContextParser(SubcommandParser):
    """Parse an explicit local source and a task or question."""

    name = "context"
    help = "Find cited excerpts in local Markdown or a skill without setup or AI"
    description = (
        "Read matching sections from local files. Example: skill-seekers context ./docs "
        '"How do I enable the search index?"'
    )

    def add_arguments(self, parser):
        from skill_seekers.cli.skill_search import DEFAULT_CONTEXT_LIMIT, DEFAULT_MAX_CHARS

        parser.add_argument(
            "source", help="Markdown file, documentation folder, or skill directory"
        )
        parser.add_argument("query", help="Question or search terms")
        parser.add_argument(
            "--limit",
            type=int,
            default=DEFAULT_CONTEXT_LIMIT,
            help="Maximum excerpts (default %(default)s)",
        )
        parser.add_argument(
            "--max-chars",
            type=int,
            default=DEFAULT_MAX_CHARS,
            help="Total text budget including citations (default %(default)s, excludes JSON formatting)",
        )
        parser.add_argument("--json", action="store_true", help="Print machine-readable excerpts")
