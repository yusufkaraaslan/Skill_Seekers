# Contributing to Skill Seeker

First off, thank you for considering contributing to Skill Seeker! It's people like you that make Skill Seeker such a great tool.

## Table of Contents

- [Branch Workflow](#branch-workflow)
- [Code of Conduct](#code-of-conduct)
- [How Can I Contribute?](#how-can-i-contribute)
- [Development Setup](#development-setup)
- [Pull Request Process](#pull-request-process)
- [Coding Standards](#coding-standards)
- [Testing](#testing)
- [Documentation](#documentation)

---

## Branch Workflow

**⚠️ IMPORTANT:** Skill Seekers uses a two-branch workflow.

### Branch Structure

```
main (production)
  ↑
  │ (only maintainer merges)
  │
development (integration) ← default branch for PRs
  ↑
  │ (all contributor PRs go here)
  │
feature branches
```

### Branches

- **`main`** - Production branch
  - Always stable
  - Only receives merges from `development` by maintainers
  - Protected: requires tests + 1 review

- **`development`** - Integration branch
  - **Default branch for all PRs**
  - Active development happens here
  - Protected: requires tests to pass
  - Gets merged to `main` by maintainers

- **Feature branches** - Your work
  - Created from `development`
  - Named descriptively (e.g., `feature/123-add-github-scraping`)
  - Merged back to `development` via PR

### Workflow Example

```bash
# 1. Fork and clone
git clone https://github.com/YOUR_USERNAME/Skill_Seekers.git
cd Skill_Seekers

# 2. Add upstream
git remote add upstream https://github.com/yusufkaraaslan/Skill_Seekers.git

# 3. Create feature branch from development
git checkout development
git pull upstream development
git checkout -b my-feature

# 4. Make changes, commit, push
git add .
git commit -m "Add my feature"
git push origin my-feature

# 5. Create PR targeting 'development' branch
```

---

## Related Repositories

Skill Seekers spans multiple repositories. Make sure you're contributing to the right one:

| What you want to work on | Repository |
|--------------------------|-----------|
| Core CLI, scrapers, MCP tools, adaptors | [Skill_Seekers](https://github.com/yusufkaraaslan/Skill_Seekers) (this repo) |
| Website, docs, UI/UX | [skillseekersweb](https://github.com/yusufkaraaslan/skillseekersweb) |
| Preset configs, community configs | [skill-seekers-configs](https://github.com/yusufkaraaslan/skill-seekers-configs) |
| GitHub Action integration | [skill-seekers-action](https://github.com/yusufkaraaslan/skill-seekers-action) |
| Claude Code plugin | [skill-seekers-plugin](https://github.com/yusufkaraaslan/skill-seekers-plugin) |
| Homebrew formula | [homebrew-skill-seekers](https://github.com/yusufkaraaslan/homebrew-skill-seekers) |

---

## Code of Conduct

This project and everyone participating in it is governed by our commitment to fostering an open and welcoming environment. Please be respectful and constructive in all interactions.

---

## How Can I Contribute?

### Reporting Bugs

Before creating bug reports, please check the [existing issues](https://github.com/yusufkaraaslan/Skill_Seekers/issues) to avoid duplicates.

When creating a bug report, include:
- **Clear title and description**
- **Steps to reproduce** the issue
- **Expected behavior** vs actual behavior
- **Screenshots** if applicable
- **Environment details** (OS, Python version, etc.)
- **Error messages** and stack traces

**Example:**
```markdown
**Bug:** MCP tool fails when config has no categories

**Steps to Reproduce:**
1. Create config with empty categories: `"categories": {}`
2. Run `skill-seekers create --config configs/test.json`
3. See error

**Expected:** Should use auto-inferred categories
**Actual:** Crashes with KeyError

**Environment:**
- OS: Ubuntu 22.04
- Python: 3.10.5
- Version: 1.0.0
```

### Suggesting Enhancements

Enhancement suggestions are tracked as [GitHub issues](https://github.com/yusufkaraaslan/Skill_Seekers/issues).

Include:
- **Clear title** describing the enhancement
- **Detailed description** of the proposed functionality
- **Use cases** that would benefit from this enhancement
- **Examples** of how it would work
- **Alternatives considered**

### Adding New Framework Configs

We welcome new framework configurations! To add one:

1. Create a config file in `configs/`
2. Test it thoroughly with different page counts
3. Submit a PR with:
   - The config file
   - Brief description of the framework
   - Test results (number of pages scraped, categories found)

**Example PR:**
```markdown
**Add Svelte Documentation Config**

Adds configuration for Svelte documentation (https://svelte.dev/docs).

- Config: `configs/svelte.json`
- Tested with max_pages: 100
- Successfully categorized: getting_started, components, api, advanced
- Total pages available: ~150
```

### Pull Requests

We actively welcome your pull requests!

**⚠️ IMPORTANT:** All PRs must target the `development` branch, not `main`.

1. Fork the repo and create your branch from `development`
2. If you've added code, add tests
3. If you've changed APIs, update the documentation
4. Ensure the test suite passes
5. Make sure your code follows our coding standards
6. Issue that pull request to `development` branch!

---

## Development Setup

### Prerequisites

- Python 3.10 or higher (required for MCP integration)
- Git

### Setup Steps

1. **Fork and clone the repository**
   ```bash
   git clone https://github.com/YOUR_USERNAME/Skill_Seekers.git
   cd Skill_Seekers
   ```

2. **Install dependencies**
   ```bash
   pip install -e .
   pip install -e ".[dev]"
   pip install -e ".[all]"
   ```

3. **Create a feature branch from development**
   ```bash
   git checkout development
   git pull upstream development
   git checkout -b feature/my-awesome-feature
   ```

4. **Make your changes**
   ```bash
   # Edit files...
   ```

5. **Run tests**
   ```bash
   python -m pytest tests/ -v
   ```

6. **Commit your changes**
   ```bash
   git add .
   git commit -m "Add awesome feature"
   ```

7. **Push to your fork**
   ```bash
   git push origin feature/my-awesome-feature
   ```

8. **Create a Pull Request**

---

## Pull Request Process

### Before Submitting

- [ ] Tests pass locally (`python -m pytest tests/ -v`)
- [ ] Code follows PEP 8 style guidelines
- [ ] Documentation is updated if needed
- [ ] CHANGELOG.md is updated (if applicable)
- [ ] Commit messages are clear and descriptive

### PR Template

```markdown
## Description
Brief description of what this PR does.

## Type of Change
- [ ] Bug fix (non-breaking change which fixes an issue)
- [ ] New feature (non-breaking change which adds functionality)
- [ ] Breaking change (fix or feature that would cause existing functionality to not work as expected)
- [ ] Documentation update

## How Has This Been Tested?
Describe the tests you ran to verify your changes.

## Checklist
- [ ] My code follows the style guidelines of this project
- [ ] I have performed a self-review of my own code
- [ ] I have commented my code, particularly in hard-to-understand areas
- [ ] I have made corresponding changes to the documentation
- [ ] My changes generate no new warnings
- [ ] I have added tests that prove my fix is effective or that my feature works
- [ ] New and existing unit tests pass locally with my changes
```

### Review Process

1. A maintainer will review your PR within 3-5 business days
2. Address any feedback or requested changes
3. Once approved, a maintainer will merge your PR
4. Your contribution will be included in the next release!

### Code Review Guidelines

**Fix both, don't follow precedent.** When a reviewer flags an anti-pattern in
your PR, do not defend it by pointing at another file that does the same thing.
"`X.py` already does this" is not a justification — it's evidence that two
places need fixing, not that the smell is sanctioned.

The correct response is one of:
- "Good catch — I'll fix both `new_file.py` and `existing_file.py` in this PR."
- "Out of scope here, but I'll file a follow-up to fix `existing_file.py`."

The wrong response is:
- "But `existing_file.py` does the same thing, so this matches the convention."

This rule cuts both ways: maintainers calling out an anti-pattern should be
willing to either accept the broader fix or open the follow-up issue
themselves. Bad-precedent-as-convention is how codebases ossify.

---

## Coding Standards

### Python Style Guide

We follow [PEP 8](https://www.python.org/dev/peps/pep-0008/) with some modifications:

- **Line length:** 100 characters (not 79)
- **Indentation:** 4 spaces
- **Quotes:** Double quotes for strings
- **Naming:**
  - Functions/variables: `snake_case`
  - Classes: `PascalCase`
  - Constants: `UPPER_SNAKE_CASE`

### Code Organization

```python
# 1. Standard library imports
import os
import sys
from pathlib import Path

# 2. Third-party imports
import requests
from bs4 import BeautifulSoup

# 3. Local application imports
from cli.utils import open_folder

# 4. Constants
MAX_PAGES = 1000
DEFAULT_RATE_LIMIT = 0.5

# 5. Functions and classes
def my_function():
    """Docstring describing what this function does."""
    pass
```

### Documentation

- All functions should have docstrings
- Use type hints where appropriate
- Add comments for complex logic

```python
def scrape_page(url: str, selectors: dict) -> dict:
    """
    Scrape a single page and extract content.

    Args:
        url: The URL to scrape
        selectors: Dictionary of CSS selectors

    Returns:
        Dictionary containing extracted content

    Raises:
        RequestException: If page cannot be fetched
    """
    pass
```

### Code Quality Tools

We use **Ruff** for linting and code formatting. Ruff is a fast Python linter that combines multiple tools (Flake8, isort, Black, etc.) into one.

**Running Ruff:**

```bash
# Check for linting errors
uvx ruff check src/ tests/

# Auto-fix issues
uvx ruff check --fix src/ tests/

# Format code
uvx ruff format src/ tests/
```

**Common Ruff Rules:**
- **SIM102** - Simplify nested if statements (use `and` instead)
- **SIM117** - Combine multiple `with` statements
- **B904** - Use `from e` for proper exception chaining
- **SIM113** - Use enumerate instead of manual counters
- **B007** - Use `_` for unused loop variables
- **ARG002** - Remove unused function arguments

**CI/CD Integration:**

All pull requests automatically run:
1. `ruff check` - Linting validation
2. `ruff format --check` - Format validation
3. `pytest` - Test suite

Make sure all checks pass before submitting your PR:

```bash
# Run the same checks as CI
uvx ruff check src/ tests/
uvx ruff format --check src/ tests/
pytest tests/ -v
```

---

## Testing

### Running Tests

Use the development environment (`uv sync`), then install `pytest-timeout` and
`pytest-xdist` for timed and parallel runs (`uv pip install pytest-timeout pytest-xdist`).
The guarded runner limits aggregate test-process RSS to 4 GiB and stops its workers
if available system memory falls below 2 GiB. It cleans up descendant processes
on exit. These sampled limits are a safety margin, not an operating-system hard cap.

```bash
# Run the complete suite with memory monitoring and per-test timeouts
python scripts/run_tests_safe.py -- tests/ -v --timeout=120

# Three test phases, defaulting to two workers for the fast phase
bash scripts/run_tests_fast.sh

# Adjust the process-tree budget when needed
python scripts/run_tests_safe.py --max-rss-mb 2048 -- tests/ -q --timeout=120

# Run specific test file
python -m pytest tests/test_mcp_server.py -v

# Run with coverage
python -m pytest tests/ --cov=src/skill_seekers --cov-report=term
```

### Writing Tests

- Tests go in the `tests/` directory
- Test files should start with `test_`
- Use descriptive test names
- Run subprocess-based fixtures through `tests.subprocess_helpers.run_process_tree`
  so timeouts also stop grandchildren. Keep generated artifacts in `tmp_path`.
- Mock the actual agent/API boundary and join background threads before removing
  their mocks. Tests must not invoke installed AI CLIs or sync the active environment.

```python
def test_config_validation_with_missing_fields():
    """Test that config validation fails when required fields are missing."""
    config = {"name": "test"}  # Missing base_url
    result = validate_config(config)
    assert result is False
```

### Test Coverage

- Aim for >80% code coverage
- Critical paths should have 100% coverage
- Add tests for bug fixes to prevent regressions

---

## Documentation

### Where to Document

- **README.md** - Overview, quick start, basic usage
- **docs/** - Detailed guides and tutorials
- **CHANGELOG.md** - All notable changes
- **Code comments** - Complex logic and non-obvious decisions

### Documentation Style

- Use clear, simple language
- Include code examples
- Add screenshots for UI-related features
- Keep it up to date with code changes

---

## Project Structure

```
Skill_Seekers/
├── src/skill_seekers/      # Main package (src/ layout)
│   ├── cli/                # CLI commands and entry points
│   │   ├── main.py         # Unified CLI entry (COMMAND_MODULES dict)
│   │   ├── source_detector.py  # Auto-detects source type
│   │   ├── create_command.py   # Unified `create` command routing
│   │   ├── config_validator.py # VALID_SOURCE_TYPES set
│   │   ├── unified_scraper.py  # Multi-source orchestrator
│   │   ├── unified_skill_builder.py # Pairwise synthesis + generic merge
│   │   ├── doc_scraper.py      # Documentation (web)
│   │   ├── github_scraper.py   # GitHub repos
│   │   ├── pdf_scraper.py      # PDF files
│   │   ├── word_scraper.py     # Word (.docx)
│   │   ├── epub_scraper.py     # EPUB books
│   │   ├── video_scraper.py    # Video (YouTube, Vimeo, local)
│   │   ├── codebase_scraper.py # Local codebases
│   │   ├── jupyter_scraper.py  # Jupyter Notebooks
│   │   ├── html_scraper.py     # Local HTML files
│   │   ├── openapi_scraper.py  # OpenAPI/Swagger specs
│   │   ├── asciidoc_scraper.py # AsciiDoc files
│   │   ├── pptx_scraper.py     # PowerPoint files
│   │   ├── rss_scraper.py      # RSS/Atom feeds
│   │   ├── manpage_scraper.py  # Man pages
│   │   ├── confluence_scraper.py # Confluence wikis
│   │   ├── notion_scraper.py   # Notion pages
│   │   ├── chat_scraper.py     # Slack/Discord exports
│   │   ├── adaptors/          # Platform adaptors (Strategy pattern)
│   │   ├── arguments/         # CLI argument definitions (one per source)
│   │   ├── parsers/           # Subcommand parsers (one per source)
│   │   └── storage/           # Cloud storage adaptors
│   ├── services/           # Shared domain logic (marketplace, config publishing, git sources) — used by CLI and MCP
│   ├── mcp/                # MCP server + tools (in-process; thin layer over cli/ + services/)
│   └── sync/               # Sync monitoring
├── configs/                # Preset JSON scraping configs
├── docs/                   # Documentation
├── tests/                  # 115+ test files (pytest)
└── .github/               # GitHub config
    └── workflows/          # CI/CD workflows
```

**Scraper pattern (18 source types):** Each source type is a `SkillConverter` subclass in `cli/<type>_scraper.py` (document-shaped sources subclass `DocumentSkillBuilder`, which provides the whole build side), reached via `skill-seekers create` auto-detection — there is no per-type `main()`. Register new types in: `CONVERTER_REGISTRY` in `skill_converter.py` (this also enables them in unified multi-source configs), `create_command.py:_build_config()`, `source_detector.py`, and `config_validator.py` VALID_SOURCE_TYPES. CLI flags are defined once in the central `parsers/*.py` classes (a drift-guard test enforces this).

### UML Architecture

Full UML class diagrams are maintained in StarUML and synced from source code:

- **[docs/UML_ARCHITECTURE.md](docs/UML_ARCHITECTURE.md)** - Overview with embedded PNG diagrams
- **[docs/UML/skill_seekers.mdj](docs/UML/skill_seekers.mdj)** - StarUML project (open with [StarUML](https://staruml.io/))
- **[docs/UML/exports/](docs/UML/exports/)** - 14 PNG exports (package overview + 13 class diagrams)
- **[docs/UML/html/](docs/UML/html/index.html/index.html)** - HTML API reference

**Key design patterns documented in UML:**
- Strategy + Factory in Adaptors (SkillAdaptor ABC + 20+ implementations)
- Strategy + Factory in Storage (BaseStorageAdaptor + S3/GCS/Azure)
- Template Method in Parsers (SubcommandParser + 28 subclasses)
- Template Method in Analysis (BasePatternDetector + 10 GoF detectors)
- Command pattern in CLI (CLIDispatcher + COMMAND_MODULES lazy dispatch)

When adding new classes or modules, please update the corresponding UML diagram to keep architecture docs in sync.

---

## Updating GitHub Actions

The workflows in `.github/workflows/` share a [GitHub Actions lockfile](https://docs.github.com/en/actions/concepts/security/workflow-dependency-lockfiles).
The required Tests workflow checks the locked commits and their source repositories, including
dependencies of composite actions. When updating a workflow:

1. Review the upstream release notes and update the action reference and any renamed inputs.
2. Install the official CLI extension once with `gh extension install github/gh-actions-lock`.
3. From the repository root, run `gh actions-lock`. Review `git diff -- .github/workflows`
   for new actions, changed commits and repository identity changes. Investigate moved tags before
   accepting them.
4. Run `gh actions-lock --verify` and commit the workflow changes and generated `actions.lock` together.
   For a quick offline coverage check, use `gh actions-lock --verify-local`.

The lint job downloads the verifier separately. To upgrade it, update `LOCK_VERSION` and
`LOCK_SHA256` in `tests.yml` together after checking the `linux-amd64` release asset
from [github/gh-actions-lock](https://github.com/github/gh-actions-lock/releases).

---

## Release Process

1. Update the version in `pyproject.toml`, the fallbacks in `src/skill_seekers/_version.py` and
   the matching section in `CHANGELOG.md`. Merge the reviewed changes into main.
2. Push a `v<version>` tag on the release commit. The tag must match both the package and `pyproject.toml`.
3. Watch the Release workflow. Its read-only build runs the release tests, compiles the HUD, and checks
   the wheel and source distribution. A separate job with no repository permissions downloads the
   artifact by ID, installs the wheel and checks its version and HUD. Pull requests that change
   the workflow, uv pin or version files run these checks without uploading to PyPI.
4. The `pypi` job environment allows only `v*` tags. The publisher downloads the build artifact by ID
   and installs a fresh, hash-checked uv wheel from the pin at the tagged commit. After PyPI accepts
   the distributions, a separate job creates the GitHub release using the matching changelog section.
5. Verify both releases before announcing them. If only the GitHub release job fails, rerun that job
   while the artifact is available (seven days).

### PyPI Trusted Publishing

The upload requires a [PyPI Trusted Publisher](https://docs.pypi.org/trusted-publishers/adding-a-publisher/)
with owner `yusufkaraaslan`, repository `Skill_Seekers`, workflow `release.yml`, and environment `pypi`.
PyPI verifies the GitHub Actions identity through OpenID Connect. If that check fails, the upload
stops. Check all four publisher fields before retrying. After verifying the first trusted release,
revoke the old API token on PyPI and remove the unused `PYPI_API_TOKEN` secret from GitHub.

To update uv, refresh the version and reviewed SHA-256 hashes in `.github/requirements/uv.txt` together.
Check the [PyPI release files](https://pypi.org/project/uv/#files) and test the install in a clean
virtual environment with `python -m pip install --force-reinstall --only-binary=:all: --require-hashes -r .github/requirements/uv.txt`.

---

## Questions?

- 💬 [Open a discussion](https://github.com/yusufkaraaslan/Skill_Seekers/discussions)
- 🐛 [Report a bug](https://github.com/yusufkaraaslan/Skill_Seekers/issues)
- 📧 Contact: yusufkaraaslan.yk@pm.me

---

## Recognition

Contributors will be recognized in:
- README.md contributors section
- CHANGELOG.md for each release
- GitHub contributors page

Thank you for contributing to Skill Seeker! 🎉
