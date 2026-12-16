"""Unified create command - single entry point for skill creation.

Auto-detects source type (web, GitHub, local, PDF, config) and routes
to appropriate converter via get_converter().
"""

import argparse
import json
import logging
import sys
from contextlib import redirect_stdout
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from skill_seekers.cli.source_detector import (
    SourceDetector,
    SourceInfo,
    SourceValidationError,
)
from skill_seekers.cli.execution_context import ExecutionContext
from skill_seekers.cli.skill_converter import get_converter
from skill_seekers.cli.arguments.create import (
    get_compatible_arguments,
    get_create_defaults,
    get_universal_argument_names,
)

logger = logging.getLogger(__name__)


@dataclass
class CreateResult:
    """Completed steps of one build, including usable output after a failed installation."""

    source_type: str | None = None
    dry_run: bool = False
    skill_dir: str | None = None
    enhanced: bool | None = None
    index: dict | None = None
    installed_dir: str | None = None
    warnings: list[str] = field(default_factory=list)
    error: str | None = None


class CreateCommand:
    """Unified create command implementation."""

    def __init__(self, args: argparse.Namespace, parser_defaults: dict[str, Any] | None = None):
        """Initialize create command.

        Args:
            args: Parsed command-line arguments
            parser_defaults: Default values from the argument parser. Used by
                _is_explicitly_set() to detect which args the user actually
                provided on the command line vs. which are just defaults.
        """
        self.args = args
        self.source_info: SourceInfo | None = None
        self.result = CreateResult()
        self._parser_defaults = (
            parser_defaults if parser_defaults is not None else get_create_defaults()
        )

    def execute(self) -> int:
        """Run creation and optionally emit a single machine-readable result."""
        self.result = CreateResult()
        if not getattr(self.args, "json", False):
            return self._create()

        # Some converters and local agents still use print() for progress.
        with redirect_stdout(sys.stderr):
            try:
                code = self._create()
            except (OSError, ValueError, RuntimeError, ImportError) as exc:
                self.result.error = str(exc)
                code = 1
        print(json.dumps({"ok": code == 0, **asdict(self.result)}, ensure_ascii=False))
        return code

    def _create(self) -> int:
        """Execute the conversion and requested post-processing steps."""
        log_level = logging.INFO
        if getattr(self.args, "verbose", False):
            log_level = logging.DEBUG
        elif getattr(self.args, "quiet", False) or getattr(self.args, "json", False):
            log_level = logging.WARNING
        logging.basicConfig(level=log_level, format="%(levelname)s: %(message)s")

        # 1-2. Detect source type, honour --html-path, validate accessibility.
        # One shared stage (SourceDetector.resolve) so `skill-seekers detect`
        # reports exactly what create would do with the same input.
        try:
            detection_input = self._resolve_detection_input()
            self.source_info = SourceDetector.resolve(
                detection_input, html_path=getattr(self.args, "html_path", None)
            )
            self.result.source_type = self.source_info.type
            logger.info(f"Detected source type: {self.source_info.type}")
            logger.debug(f"Parsed info: {self.source_info.parsed}")
        except SourceValidationError as e:
            self.result.error = f"Source validation failed: {e}"
            logger.error("%s", self.result.error)
            return 1
        except ValueError as e:
            self.result.error = str(e)
            logger.error(str(e))
            return 1

        # 3. Initialize ExecutionContext with source info
        # This provides a single source of truth for all configuration
        # Resolve config path from args or source detection
        config_path = getattr(self.args, "config", None) or (
            self.source_info.parsed.get("config_path") if self.source_info else None
        )
        # Reset first so a 2nd in-process create() rebuilds the context instead
        # of silently reusing the previous invocation's name/output/settings
        # (initialize() is a no-op guard once initialized).
        ExecutionContext.reset()
        ExecutionContext.initialize(
            args=self.args,
            config_path=config_path,
            source_info=self.source_info,
        )

        # 4. Validate and warn about incompatible arguments
        self._validate_arguments()
        ctx = ExecutionContext.get()
        self.result.dry_run = ctx.output.dry_run or bool(
            getattr(self.args, "workflow_dry_run", False)
        )

        # A workflow preview must precede scraping and normal enhancement too.
        if getattr(self.args, "workflow_dry_run", False):
            if not self._run_workflows():
                self.result.error = "Workflow preview failed"
                return 1
            return 0

        # 5. Route to appropriate converter
        logger.info(f"Routing to {self.source_info.type} converter...")
        result = self._route_to_scraper()
        if result != 0:
            self.result.error = "Source conversion failed"
            return result

        # 6. Centralized enhancement (runs after converter, not inside each scraper)
        # --dry-run must gate steps 6/7 too: enhancement makes real AI calls
        # (and rewrites any leftover SKILL.md from a prior run) and workflows
        # execute LLM stages — neither belongs in a preview.
        install_to = getattr(self.args, "install_to", None)
        if ctx.output.dry_run:
            if install_to:
                from skill_seekers.cli.install_agent import get_agent_path

                logger.info("Would install the skill under %s", get_agent_path(install_to))
            logger.info("Dry run — skipping enhancement and workflows.")
            return 0
        skill_dir = self._resolve_skill_dir(ctx)
        if (skill_dir / "SKILL.md").is_file():
            self.result.skill_dir = str(skill_dir)
        if ctx.enhancement.enabled and ctx.enhancement.level > 0:
            enhanced = self._run_enhancement(ctx)
            self.result.enhanced = enhanced
            if not enhanced and ctx.enhancement.mode == "api":
                self.result.error = "API enhancement did not complete"
                return 1
            if not enhanced:
                self.result.warnings.append("Local enhancement did not complete")

        # 7. Centralized workflows
        if not self._run_workflows():
            self.result.error = "Workflow execution failed"
            return 1

        # 8. Optional structured index. This runs after enhancement and
        # workflows so indexed sections always reflect the final markdown.
        if ctx.output.index:
            self.result.index, warning = self._build_index(ctx)
            if warning:
                self.result.warnings.append(warning)
        elif (skill_dir / "scripts/index.db").is_file() and (
            skill_dir / "scripts/search.py"
        ).is_file():
            warning = (
                "This build did not refresh the existing search index. "
                "Use --index to rebuild it or use skill-seekers context to read the current files."
            )
            logger.warning(warning)
            self.result.warnings.append(warning)

        # Reuse the same destination and overwrite checks as install-agent.
        # This is an explicit CLI operation, never inferred from --agent or a config.
        if install_to:
            from skill_seekers.cli.install_agent import (
                get_agent_path,
                get_skill_name,
                install_to_agent,
            )

            installed, message = install_to_agent(skill_dir, install_to)
            if not installed:
                self.result.error = message
                logger.error("%s", message)
                return 1
            self.result.installed_dir = str(get_agent_path(install_to) / get_skill_name(skill_dir))
            logger.info("%s", message)

        return 0

    def _validate_arguments(self) -> None:
        """Validate arguments and warn about incompatible ones."""
        if self.source_info is None:
            raise RuntimeError("Source detection must precede argument validation")
        if getattr(self.args, "preset", None) and self.source_info.type != "local":
            warning = "--preset controls local directory analysis and is ignored for this source"
            logger.warning(warning)
            self.result.warnings.append(warning)
        # Get compatible arguments for this source type
        compatible = set(get_compatible_arguments(self.source_info.type))
        universal = get_universal_argument_names()

        # Check all provided arguments
        for arg_name, arg_value in vars(self.args).items():
            # Skip if not explicitly set (has default value)
            if not self._is_explicitly_set(arg_name, arg_value):
                continue

            # Skip if compatible
            if arg_name in compatible:
                continue

            # Skip internal arguments
            if arg_name in ["source", "func", "subcommand", "command"]:
                continue

            # Warn about incompatible argument
            if arg_name not in universal:
                warning = (
                    f"--{arg_name.replace('_', '-')} is not applicable for "
                    f"{self.source_info.type} sources and will be ignored"
                )
                logger.warning(warning)
                self.result.warnings.append(warning)

    def _resolve_detection_input(self) -> str:
        """Resolve which input string to pass to SourceDetector.

        Normally this is the positional ``source`` argument, but ``--html-path``
        is a long-standing explicit override for the HTML scraper. When the
        positional source is missing, ``--html-path`` substitutes for it so
        ``skill-seekers create --html-path PATH`` works without a positional.

        Returns:
            String to pass to ``SourceDetector.detect()``.

        Raises:
            ValueError: If neither a positional source nor --html-path is set.
        """
        source = getattr(self.args, "source", None)
        if source:
            return source
        html_path = getattr(self.args, "html_path", None)
        if html_path:
            return html_path
        config_path = getattr(self.args, "config", None)
        if config_path:
            try:
                config = json.loads(Path(config_path).read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError) as exc:
                raise ValueError(f"Cannot read config {config_path}: {exc}") from exc
            if isinstance(config, dict) and "sources" in config:
                return config_path
            if isinstance(config, dict) and config.get("base_url"):
                return config["base_url"]
            raise ValueError("Config file must contain 'sources' (unified) or 'base_url' (web)")
        raise ValueError(
            "No source provided. Pass a URL, path, or repo as the positional "
            "argument (e.g., 'skill-seekers create ./docs')."
        )

    def _is_explicitly_set(self, arg_name: str, arg_value: Any) -> bool:
        """Check if an argument was explicitly set by the user.

        Compares the current value against the parser's registered default.
        This avoids hardcoding default values that can drift out of sync.

        Args:
            arg_name: Argument destination name
            arg_value: Current argument value

        Returns:
            True if user explicitly set this argument
        """
        if arg_value is None:
            return False

        # Boolean flags: True means explicitly set (store_true defaults to False)
        if isinstance(arg_value, bool):
            return arg_value

        # Compare against parser default if available
        if arg_name in self._parser_defaults:
            return arg_value != self._parser_defaults[arg_name]

        # No registered default and non-None → user must have set it
        return True

    def _route_to_scraper(self) -> int:
        """Route to appropriate converter based on source type.

        Builds a config dict from ExecutionContext + source_info, then
        calls converter.run() directly — no sys.argv swap needed.

        Returns:
            Exit code from converter
        """
        if self.source_info is None:
            raise RuntimeError("A source must be detected before choosing a converter")
        source_type = self.source_info.type
        ctx = ExecutionContext.get()

        # UnifiedScraper consumes the factory-shaped dict (config_path +
        # merge_mode/output_dir/dry_run overrides) rather than a built config.
        if source_type == "config":
            converter = get_converter(
                "config",
                {
                    "config_path": self.source_info.parsed["config_path"],
                    "merge_mode": getattr(self.args, "merge_mode", None),
                    "name": getattr(self.args, "name", None),
                    "description": getattr(self.args, "description", None),
                    # Forward analysis settings without handing the inner
                    # runner the CLI workflow list a second time.
                    "enhance_level": getattr(self.args, "enhance_level", None)
                    if ctx.enhancement.enabled
                    else 0,
                    "agent": ctx.enhancement.agent,
                    "agent_cmd": ctx.enhancement.agent_cmd,
                    # Same contract as every other source type: --output and
                    # --dry-run must reach the converter.
                    "output_dir": ctx.output.output_dir,
                    "dry_run": bool(ctx.output.dry_run),
                },
            )
            if ctx.scraping.skip_scrape:
                converter.skip_scrape = True
            return converter.run(enhance_skill=False)

        config = self._build_config(source_type, ctx)
        # Local analysis writes files (and may run AI) inside extract() itself.
        if source_type == "local" and ctx.output.dry_run:
            logger.info(
                "Dry run — would analyze %s and write %s/SKILL.md",
                config["directory"],
                config["output_dir"],
            )
            return 0
        converter = get_converter(source_type, config)
        # Promote --skip-scrape onto the instance: SkillConverter.run() reads
        # the attribute (the same contract the MCP scraping tools use), not the
        # config dict, so leaving it only in config made the flag a silent no-op.
        if config.get("skip_scrape"):
            converter.skip_scrape = True
        return converter.run()

    def _build_config(self, source_type: str, ctx: ExecutionContext) -> dict[str, Any]:
        """Build a config dict for the converter from ExecutionContext.

        Each converter reads specific keys from the config dict passed to
        its __init__. This method constructs that dict from the centralized
        ExecutionContext, which already holds all CLI args + config file values.

        Args:
            source_type: Detected source type (web, github, pdf, etc.)
            ctx: Initialized ExecutionContext

        Returns:
            Config dict suitable for the converter's __init__.
        """
        if self.source_info is None:
            raise RuntimeError(
                "A source must be detected before building a converter configuration"
            )
        parsed = self.source_info.parsed
        name = ctx.output.name or self.source_info.suggested_name

        # Common keys shared by all converters
        config: dict[str, Any] = {
            "name": name,
            "description": getattr(self.args, "description", None)
            or f"Use when working with {name}",
            # Pass --output through to EVERY source type (not just local), so the
            # converter writes to the requested directory and the enhancement
            # step targets the same place.
            "output_dir": ctx.output.output_dir or f"output/{name}",
            # --dry-run is held on the context; pass it so converters that
            # support a preview mode (e.g. web) actually honor it.
            "dry_run": ctx.output.dry_run,
        }

        if source_type == "web":
            # Let a configured description or the actual page titles describe
            # the skill when the user did not supply a CLI description.
            if not getattr(self.args, "description", None):
                config.pop("description")
            url = parsed.get("url", parsed.get("base_url", self.source_info.raw_input))
            config.update(
                {
                    "base_url": url,
                    "doc_version": ctx.output.doc_version,
                    "max_pages": ctx.scraping.max_pages,
                    "rate_limit": ctx.scraping.rate_limit,
                    "browser": ctx.scraping.browser,
                    "browser_wait_until": ctx.scraping.browser_wait_until,
                    "browser_extra_wait": ctx.scraping.browser_extra_wait,
                    "workers": ctx.scraping.workers,
                    "async_mode": ctx.scraping.async_mode,
                    "resume": ctx.scraping.resume,
                    "fresh": ctx.scraping.fresh,
                    "skip_scrape": ctx.scraping.skip_scrape,
                }
            )
            # Load from config file if provided. `selectors`/`url_patterns` have
            # no CLI flag, so apply the hardcoded defaults only AFTER the merge —
            # otherwise `_merge_json_config` (which only fills missing keys) would
            # let the hardcoded values shadow the user's config-file values.
            config_path = getattr(self.args, "config", None)
            if config_path:
                self._merge_json_config(config, config_path)
            config.setdefault("selectors", {"title": "title"})
            config.setdefault("url_patterns", {"include": [], "exclude": []})

        elif source_type == "github":
            repo = parsed.get("repo", self.source_info.raw_input)
            config.update(
                {
                    "repo": repo,
                    "local_repo_path": getattr(self.args, "local_repo_path", None),
                    # The parser registers NEGATIVE flags (--no-issues/--no-changelog/
                    # --no-releases); read those and invert. Reading the positive
                    # include_* keys (which never exist on the namespace) made the
                    # opt-outs dead — they always defaulted to True.
                    "include_issues": not getattr(self.args, "no_issues", False),
                    "max_issues": getattr(self.args, "max_issues", 100),
                    "max_comments": getattr(self.args, "max_comments", 0),
                    "per_issue_files": getattr(self.args, "per_issue_files", False),
                    "issue_labels": (
                        [lab.strip() for lab in self.args.issue_labels.split(",") if lab.strip()]
                        if getattr(self.args, "issue_labels", None)
                        else []
                    ),
                    "issue_state": getattr(self.args, "issue_state", None) or "all",
                    "issue_since": getattr(self.args, "since", None),
                    "include_changelog": not getattr(self.args, "no_changelog", False),
                    "include_releases": not getattr(self.args, "no_releases", False),
                    # No --no-code flag exists; code analysis is always on for github.
                    "include_code": True,
                }
            )
            config_path = getattr(self.args, "config", None)
            if config_path:
                self._merge_json_config(config, config_path)

        elif source_type == "local":
            from skill_seekers.cli.presets import ANALYZE_PRESETS

            directory = parsed.get("directory", self.source_info.raw_input)
            preset = ANALYZE_PRESETS.get(getattr(self.args, "preset", None) or "")

            def enabled(feature: str) -> bool:
                # Explicit skips take precedence. Presets never select an
                # AI provider or override the user's enhancement level.
                if getattr(ctx.analysis, f"skip_{feature}"):
                    return False
                return preset is None or preset.features.get(feature, True)

            config.update(
                {
                    "directory": directory,
                    "skip_scrape": ctx.scraping.skip_scrape,
                    # A bare create still gets signatures. Explicit depth wins.
                    "depth": getattr(self.args, "depth", None)
                    or (preset.depth if preset else "deep"),
                    "output_dir": ctx.output.output_dir or f"output/{name}",
                    "languages": ctx.scraping.languages or None,
                    "file_patterns": ctx.analysis.file_patterns,
                    "detect_patterns": enabled("patterns"),
                    "extract_test_examples": enabled("test_examples"),
                    "build_how_to_guides": enabled("how_to_guides"),
                    "extract_config_patterns": enabled("config_patterns"),
                    "build_api_reference": enabled("api_reference"),
                    "build_dependency_graph": enabled("dependency_graph"),
                    "extract_docs": enabled("docs"),
                    "extract_comments": not ctx.analysis.no_comments,
                    "enhance_level": ctx.enhancement.level if ctx.enhancement.enabled else 0,
                    "agent": ctx.enhancement.agent,
                    "agent_cmd": ctx.enhancement.agent_cmd,
                    "skill_name": name,
                    "skill_description": getattr(self.args, "description", None),
                    "doc_version": ctx.output.doc_version,
                }
            )

        elif source_type == "pdf":
            config.update(
                {
                    "pdf_path": parsed.get("file_path", self.source_info.raw_input),
                    "extract_options": {
                        "chunk_size": 10,
                        "min_quality": 5.0,
                        "extract_images": True,
                        "min_image_size": 100,
                    },
                }
            )

        elif source_type == "word":
            config["docx_path"] = parsed.get("file_path", self.source_info.raw_input)

        elif source_type == "epub":
            config["epub_path"] = parsed.get("file_path", self.source_info.raw_input)

        elif source_type == "video":
            config.update(
                {
                    "languages": getattr(self.args, "video_languages", "en"),
                    "visual": getattr(self.args, "visual", False),
                    "whisper_model": getattr(self.args, "whisper_model", "base"),
                    "visual_interval": getattr(self.args, "visual_interval", 0.7),
                    "visual_min_gap": getattr(self.args, "visual_min_gap", 0.5),
                    "visual_similarity": getattr(self.args, "visual_similarity", 3.0),
                }
            )
            # Video source can be URL, playlist, or file
            if parsed.get("source_kind") == "file":
                config["video_file"] = parsed["file_path"]
            elif parsed.get("url"):
                url = parsed["url"]
                if "playlist" in url.lower():
                    config["playlist"] = url
                else:
                    config["url"] = url
            else:
                # Fallback: treat raw input as URL
                config["url"] = self.source_info.raw_input

        elif source_type == "jupyter":
            config["notebook_path"] = parsed.get("file_path", self.source_info.raw_input)

        elif source_type == "html":
            # --html-path explicitly overrides the positional source path.
            html_path = getattr(self.args, "html_path", None) or parsed.get(
                "file_path", self.source_info.raw_input
            )
            config["html_path"] = html_path

        elif source_type == "openapi":
            file_path = parsed.get("file_path", self.source_info.raw_input)
            if file_path.startswith(("http://", "https://")):
                config["spec_url"] = file_path
            else:
                config["spec_path"] = file_path

        elif source_type == "asciidoc":
            config["asciidoc_path"] = parsed.get("file_path", self.source_info.raw_input)

        elif source_type == "pptx":
            config["pptx_path"] = parsed.get("file_path", self.source_info.raw_input)

        elif source_type == "rss":
            file_path = parsed.get("file_path", self.source_info.raw_input)
            if file_path.startswith(("http://", "https://")):
                config["feed_url"] = file_path
            else:
                config["feed_path"] = file_path
            config["follow_links"] = getattr(self.args, "follow_links", True)
            config["max_articles"] = getattr(self.args, "max_articles", 50)

        elif source_type == "manpage":
            file_path = parsed.get("file_path", "")
            if file_path:
                config["man_path"] = file_path
            man_names = parsed.get("man_names", [])
            if man_names:
                config["man_names"] = man_names

        elif source_type == "confluence":
            config.update(
                {
                    "export_path": parsed.get("file_path", ""),
                    "base_url": getattr(self.args, "confluence_url", ""),
                    "space_key": getattr(self.args, "space_key", ""),
                    "username": getattr(self.args, "username", ""),
                    "token": getattr(self.args, "token", ""),
                    "max_pages": ctx.scraping.max_pages,
                }
            )

        elif source_type == "notion":
            config.update(
                {
                    "export_path": parsed.get("file_path"),
                    "database_id": getattr(self.args, "database_id", None),
                    "page_id": getattr(self.args, "page_id", None),
                    "token": getattr(self.args, "notion_token", None),
                    "max_pages": ctx.scraping.max_pages,
                }
            )

        elif source_type == "chat":
            config.update(
                {
                    "export_path": parsed.get("file_path", ""),
                    "platform": getattr(self.args, "platform", "slack"),
                    "token": getattr(self.args, "token", ""),
                    "channel": getattr(self.args, "channel", ""),
                    "max_messages": getattr(self.args, "max_messages", 1000),
                }
            )

        return config

    @staticmethod
    def _merge_json_config(config: dict[str, Any], config_path: str) -> None:
        """Merge a JSON config file into the config dict.

        Config file values are used as defaults — CLI args (already in config) take precedence.
        """
        import json

        try:
            with open(config_path, encoding="utf-8") as f:
                file_config = json.load(f)
            # Only set keys that aren't already in config
            for key, value in file_config.items():
                if key not in config:
                    config[key] = value
        except (FileNotFoundError, json.JSONDecodeError) as e:
            logger.warning(f"Could not load config file {config_path}: {e}")

    def _run_enhancement(self, ctx: ExecutionContext) -> bool:
        """Run centralized AI enhancement after converter completes."""
        from pathlib import Path

        skill_dir = str(self._resolve_skill_dir(ctx))

        logger.info("\n" + "=" * 60)
        logger.info(f"Enhancing SKILL.md (level {ctx.enhancement.level})")
        logger.info("=" * 60)

        try:
            from skill_seekers.cli.agent_client import AgentClient

            client = AgentClient(
                mode=ctx.enhancement.mode,
                agent=ctx.enhancement.agent,
                api_key=ctx.enhancement.api_key,
            )

            if client.mode == "api" and client.client:
                from skill_seekers.cli.adaptors import get_adaptor
                from skill_seekers.cli.agent_client import PROVIDER_TARGET_MAP

                api_key = ctx.enhancement.api_key or client.api_key
                if api_key:
                    target = PROVIDER_TARGET_MAP.get(client.provider or "", "claude")
                    adaptor = get_adaptor(target)
                    if adaptor.supports_enhancement():
                        success = adaptor.enhance(Path(skill_dir), api_key)
                        if success:
                            logger.info("API enhancement complete! (%s)", adaptor.PLATFORM_NAME)
                        else:
                            logger.warning("API enhancement did not complete")
                        return success
                    else:
                        logger.warning("%s does not support AI enhancement", adaptor.PLATFORM_NAME)
                else:
                    logger.warning("No API key available for enhancement")
            elif ctx.enhancement.mode == "api":
                logger.error("API enhancement requires a configured provider key and SDK.")
            else:
                from skill_seekers.cli.enhance_skill_local import LocalSkillEnhancer

                enhancer = LocalSkillEnhancer(
                    Path(skill_dir),
                    agent=ctx.enhancement.agent,
                    agent_cmd=ctx.enhancement.agent_cmd,
                )
                success = enhancer.run(headless=True, timeout=ctx.enhancement.timeout)
                if success:
                    agent_name = ctx.enhancement.agent or "claude"
                    logger.info(f"Local enhancement complete! (via {agent_name})")
                else:
                    logger.warning("Local enhancement did not complete")
                return success
        except Exception as e:
            logger.warning(f"Enhancement failed: {e}")
        return False

    def _run_workflows(self) -> bool:
        """Run enhancement workflows if configured."""
        try:
            from skill_seekers.cli.workflow_runner import run_workflows

            # Unified configs already executed their config-file "workflows"
            # list inside UnifiedScraper.run() (Phase 5); the ExecutionContext
            # fallback here would run the same workflows a second time. Keep
            # the fallback for every other source type, where this call is the
            # only executor of config-declared workflows.
            is_unified = bool(self.source_info and self.source_info.type == "config")

            skill_dir = self._resolve_skill_dir(ExecutionContext.get()).resolve()
            run_workflows(
                self.args,
                use_context_fallback=not is_unified
                or bool(getattr(self.args, "workflow_dry_run", False)),
                context={"skill_dir": str(skill_dir)},
                raise_on_failure=True,
            )
        except (ImportError, RuntimeError, ValueError, OSError) as e:
            logger.error(f"Workflow execution failed: {e}")
            return False
        return True

    def _resolve_skill_dir(self, ctx: ExecutionContext) -> Path:
        """Where the converter wrote the skill — shared by every post-step.

        Same rule as ``SkillConverter.resolve_skill_dir`` (config/CLI
        ``output_dir`` verbatim minus trailing separators, else
        ``output/<name>``) so enhancement and indexing can never target a
        different directory than the scraper used.
        """
        from skill_seekers.cli.skill_converter import SkillConverter

        name = ctx.output.name or (
            self.source_info.suggested_name if self.source_info else "unnamed"
        )
        return Path(SkillConverter.resolve_skill_dir({"output_dir": ctx.output.output_dir}, name))

    def _build_index(self, ctx: ExecutionContext) -> tuple[dict | None, str | None]:
        """Build the opt-in, script-queryable index for a completed skill.

        Return the index details or a warning. Failure here leaves the
        completed Markdown available for use.
        """
        from skill_seekers.cli.skill_indexer import index_skill

        skill_dir = self._resolve_skill_dir(ctx)
        try:
            result = index_skill(skill_dir)
        except Exception as e:
            logger.warning(f"Search index build failed (skill is still complete): {e}")
            return None, f"Search index build failed: {e}"
        if not result.section_count:
            return None, "No indexable reference sections"
        logger.info(
            "Built optional search index with %d sections: %s",
            result.section_count,
            result.index_path,
        )
        return {
            "path": str(result.index_path),
            "sections": result.section_count,
            "fts5": result.fts_enabled,
        }, None


def main() -> int:
    """Run the standalone executable with the same parser as the main CLI."""
    from skill_seekers.cli.main import main as cli_main

    return cli_main(["create", *sys.argv[1:]])


if __name__ == "__main__":
    sys.exit(main())
