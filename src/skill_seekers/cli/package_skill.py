#!/usr/bin/env python3
"""
Simple Skill Packager
Packages a skill directory into a .zip file for LLM platforms.

Usage:
    skill-seekers package output/steam-inventory/
    skill-seekers package output/react/
    skill-seekers package output/react/ --no-open  # Don't open folder
"""

import argparse
import os
import shlex
import sys
from pathlib import Path

from skill_seekers.cli.arguments.common import DEFAULT_CHUNK_TOKENS, DEFAULT_CHUNK_OVERLAP_TOKENS

# Import utilities
try:
    from quality_checker import SkillQualityChecker, print_report
    from utils import (
        format_file_size,
        open_folder,
        print_upload_instructions,
        validate_skill_directory,
    )
except ImportError:
    # If running from different directory, add cli to path
    sys.path.insert(0, str(Path(__file__).parent))
    from quality_checker import SkillQualityChecker, print_report
    from utils import (
        format_file_size,
        open_folder,
        print_upload_instructions,
        validate_skill_directory,
    )


def _confirm_packaging(report, assume_yes=False):
    """Decide whether to proceed past the quality-warning gate.

    Packaging only writes a zip, so a non-interactive run (CI, pipes) should
    proceed rather than crash on ``EOFError`` from ``input()``. ``--yes`` forces
    the same. An interactive TTY still gets the y/n prompt.
    """
    print("=" * 60)
    if not (report.has_errors or report.has_warnings):
        return True
    if assume_yes or not sys.stdin.isatty():
        print("\n⚠️  Proceeding with packaging (non-interactive or --yes).")
        return True
    return input("\nContinue with packaging? (y/n): ").strip().lower() == "y"


def package_skill(
    skill_dir,
    open_folder_after=True,
    skip_quality_check=False,
    assume_yes=False,
    target="claude",
    model=None,
    streaming=False,
    chunk_size=4000,
    chunk_overlap=200,
    batch_size=100,
    enable_chunking=False,
    chunk_max_tokens=DEFAULT_CHUNK_TOKENS,
    preserve_code_blocks=True,
    chunk_overlap_tokens=DEFAULT_CHUNK_OVERLAP_TOKENS,
):
    """
    Package a skill directory into platform-specific format

    Args:
        skill_dir: Path to skill directory
        open_folder_after: Whether to open the output folder after packaging
        skip_quality_check: Skip quality checks before packaging
        target: Target LLM platform ('claude', 'gemini', 'openai', 'markdown')
        model: Override the model recorded in package metadata (platform default if None)
        streaming: Use streaming ingestion for large docs
        chunk_size: Maximum characters per chunk (streaming mode)
        chunk_overlap: Overlap between chunks (streaming mode)
        batch_size: Number of chunks per batch (streaming mode)
        enable_chunking: Enable intelligent chunking for RAG platforms
        chunk_max_tokens: Maximum tokens per chunk (default: 512)
        preserve_code_blocks: Preserve code blocks during chunking

    Returns:
        tuple: (success, package_path) where success is bool and package_path is Path or None
    """
    skill_path = Path(skill_dir)

    # Validate skill directory
    is_valid, error_msg = validate_skill_directory(skill_path)
    if not is_valid:
        print(f"❌ Error: {error_msg}")
        return False, None

    # Run quality checks (unless skipped)
    if not skip_quality_check:
        print("\n" + "=" * 60)
        print("QUALITY CHECK")
        print("=" * 60)

        checker = SkillQualityChecker(skill_path)
        report = checker.check_all()

        # Print report
        print_report(report, verbose=False)

        # Confirm past the quality gate (auto-proceeds when non-interactive
        # or --yes; only an interactive TTY with issues gets the prompt).
        if not _confirm_packaging(report, assume_yes=assume_yes):
            print("\n❌ Packaging cancelled by user")
            return False, None
        print()

    # Get platform-specific adaptor
    try:
        from skill_seekers.cli.adaptors import get_adaptor

        adaptor = get_adaptor(target, {"custom_model": model} if model else None)
    except (ImportError, ValueError) as e:
        print(f"❌ Error: {e}")
        return False, None

    # Create package using adaptor
    skill_name = skill_path.name
    output_dir = skill_path.parent

    # Auto-enable chunking for RAG platforms
    RAG_PLATFORMS = [
        "langchain",
        "llama-index",
        "haystack",
        "weaviate",
        "chroma",
        "faiss",
        "qdrant",
        "pinecone",
    ]

    if target in RAG_PLATFORMS and not enable_chunking:
        print(f"ℹ️  Auto-enabling chunking for {target} platform")
        enable_chunking = True

    print(f"📦 Packaging skill: {skill_name}")
    print(f"   Target: {adaptor.PLATFORM_NAME}")
    print(f"   Source: {skill_path}")

    if streaming:
        print(f"   Mode: Streaming (chunk_size={chunk_size}, overlap={chunk_overlap})")
    elif enable_chunking:
        print(
            f"   Chunking: Enabled (max_tokens={chunk_max_tokens}, preserve_code={preserve_code_blocks})"
        )

    try:
        # Use streaming if requested and supported
        if streaming and hasattr(adaptor, "package_streaming"):
            package_path = adaptor.package_streaming(
                skill_path,
                output_dir,
                chunk_size=chunk_size,
                chunk_overlap=chunk_overlap,
                batch_size=batch_size,
            )
        elif streaming:
            print("⚠️  Streaming not supported for this platform, using standard packaging")
            package_path = adaptor.package(
                skill_path,
                output_dir,
                enable_chunking=enable_chunking,
                chunk_max_tokens=chunk_max_tokens,
                preserve_code_blocks=preserve_code_blocks,
                chunk_overlap_tokens=chunk_overlap_tokens,
            )
        else:
            package_path = adaptor.package(
                skill_path,
                output_dir,
                enable_chunking=enable_chunking,
                chunk_max_tokens=chunk_max_tokens,
                preserve_code_blocks=preserve_code_blocks,
                chunk_overlap_tokens=chunk_overlap_tokens,
            )

        print(f"   Output: {package_path}")
    except Exception as e:
        print(f"❌ Error creating package: {e}")
        return False, None

    # Get package size
    package_size = package_path.stat().st_size
    print(f"\n✅ Package created: {package_path}")
    print(f"   Size: {package_size:,} bytes ({format_file_size(package_size)})")

    # Open folder in file browser
    if open_folder_after:
        print(f"\n📂 Opening folder: {package_path.parent}")
        open_folder(package_path.parent)

    # Print next-step instructions
    if target == "claude":
        print_upload_instructions(package_path)
    elif target == "openai":
        print(
            "Use assistant_instructions.txt as Responses API instructions and "
            "vector_store_files/ as the file search knowledge base."
        )
    elif adaptor.supports_upload():
        print(shlex.join(["skill-seekers", "upload", str(package_path), "--target", target]))
    else:
        print()
        print("ℹ️  Local target packaged successfully.")
        print(f"   Install or copy from: {package_path}")

    return True, package_path


def main(args=None):
    from skill_seekers.cli.arguments.package import add_package_arguments

    parser = argparse.ArgumentParser(
        description="Package a skill directory into a .zip file for LLM platforms",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Package skill with quality checks (recommended)
  skill-seekers package output/react/

  # Package skill without opening folder
  skill-seekers package output/react/ --no-open

  # Skip quality checks (faster, but not recommended)
  skill-seekers package output/react/ --skip-quality-check

  # Package and auto-upload to target platform
  skill-seekers package output/react/ --upload

  # Get help
  skill-seekers package --help
        """,
    )

    add_package_arguments(parser)
    if args is None:
        args = parser.parse_args()

    success, package_path = package_skill(
        args.skill_directory,
        open_folder_after=not args.no_open,
        skip_quality_check=args.skip_quality_check,
        assume_yes=args.yes,
        target=args.target,
        model=args.model,
        streaming=args.streaming,
        chunk_size=args.streaming_chunk_chars,
        chunk_overlap=args.streaming_overlap_chars,
        batch_size=args.batch_size,
        enable_chunking=args.chunk_for_rag,
        chunk_max_tokens=args.chunk_tokens,
        preserve_code_blocks=not args.no_preserve_code_blocks,
        chunk_overlap_tokens=args.chunk_overlap_tokens,
    )

    if not success:
        sys.exit(1)

    # Auto-upload if requested
    if args.upload:
        try:
            from skill_seekers.cli.adaptors import get_adaptor

            # Get adaptor for target platform
            adaptor = get_adaptor(args.target, {"custom_model": args.model} if args.model else None)

            # Get API key from environment
            api_key = os.environ.get(adaptor.get_env_var_name(), "").strip()

            if not api_key and adaptor.requires_api_key():
                # No API key - show helpful message but DON'T fail
                print("\n" + "=" * 60)
                print("💡 Automatic Upload")
                print("=" * 60)
                print()
                print(f"To enable automatic upload to {adaptor.PLATFORM_NAME}:")
                print("  1. Get API key from the platform")
                print(f"  2. Set: export {adaptor.get_env_var_name()}=...")
                print("  3. Run package command with --upload flag")
                print()
                print(f"Package saved at {package_path}")
                print("=" * 60)
                # Exit successfully - packaging worked!
                sys.exit(0)

            # API key exists - try upload
            print("\n" + "=" * 60)
            print(f"📤 Uploading to {adaptor.PLATFORM_NAME}...")
            print("=" * 60)

            result = adaptor.upload(package_path, api_key)

            if result["success"]:
                print(f"\n✅ {result['message']}")
                if result["url"]:
                    print(f"   View at: {result['url']}")
                print("=" * 60)
                sys.exit(0)
            else:
                print(f"\n❌ Upload failed: {result['message']}")
                print()
                print(f"Package saved at {package_path}")
                print("=" * 60)
                # An explicitly requested upload is part of the command.
                sys.exit(1)

        except ImportError as e:
            print(f"\n❌ Error: {e}")
            print("Install required dependencies for this platform")
            sys.exit(1)
        except Exception as e:
            print(f"\n❌ Upload error: {e}")
            sys.exit(1)

    # Publish to marketplace if requested
    marketplace_name = getattr(args, "marketplace", None)
    if marketplace_name:
        try:
            from skill_seekers.mcp.marketplace_publisher import MarketplacePublisher

            publisher = MarketplacePublisher()
            pub_result = publisher.publish(
                skill_dir=args.skill_directory,
                marketplace_name=marketplace_name,
                category=getattr(args, "marketplace_category", "development"),
                create_branch=getattr(args, "create_branch", False),
                force=True,
            )
            if pub_result["success"]:
                print(f"\n✅ {pub_result['message']}")
                print(f"   Plugin: {pub_result['plugin_path']}")
                print(f"   Branch: {pub_result['branch']}")
                print(f"   Commit: {pub_result['commit_sha']}")
            else:
                print(f"\n⚠️  Marketplace publish failed: {pub_result['message']}")
        except Exception as e:
            print(f"\n⚠️  Marketplace publish failed: {e}")
            print("   Packaging was successful — publish manually later.")

    sys.exit(0)


if __name__ == "__main__":
    main()
