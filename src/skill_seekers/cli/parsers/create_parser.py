"""Unified and standalone create help, with all source flags accepted by default."""

import argparse

from skill_seekers.cli.arguments.create import SOURCE_ARGUMENTS, add_create_arguments

from .base import SubcommandParser


class CreateParser(SubcommandParser):
    """Keep common actions visible and let users request more detail by source."""

    name = "create"
    help = "Create a reusable skill from documentation, code or a document"
    description = """Auto-detects source type. Start with a directory, URL, file or owner/repo.

    skill-seekers create ./docs --name project-guides --enhance-level 0
    skill-seekers create ./docs --name project-guides --enhance-level 0 --index --install-to codex
    skill-seekers create https://docs.example.com --max-pages 10

For one question, try skill-seekers context ./docs "How do I run tests?"
For more options, use --help-all, --help-advanced or --help-<source>
(e.g. --help-web, --help-github, --help-local, --help-pdf, --help-video)."""

    def add_arguments(self, parser: argparse.ArgumentParser) -> None:
        """Register every flag, including the source-specific help shortcuts."""
        parser.formatter_class = argparse.RawDescriptionHelpFormatter
        add_create_arguments(parser, mode="all", concise=True)
        for mode in (*SOURCE_ARGUMENTS, "advanced", "all"):
            parser.add_argument(
                f"--help-{mode}",
                action="store_const",
                const=mode,
                dest="_help_mode",
                help=argparse.SUPPRESS,
            )

    @staticmethod
    def print_mode_help(mode: str) -> None:
        """Print extended help without executing the converter."""
        parser = argparse.ArgumentParser(
            prog="skill-seekers create", description=f"Create a skill — {mode} options"
        )
        add_create_arguments(parser, mode=mode)
        parser.print_help()
