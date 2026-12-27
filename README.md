<p align="center">
  <img src="docs/assets/logo.png" alt="Skill Seekers" width="116"/>
</p>

# Skill Seekers

**Turn documentation, repositories, and files into reusable skills for AI agents.** Each skill starts with a `SKILL.md` guide that points to the relevant examples, API details, and source material. Build it once, then edit it locally, install it in a project, or export it for retrieval.

[![PyPI](https://img.shields.io/pypi/v/skill-seekers)](https://pypi.org/project/skill-seekers/)
[![Python](https://img.shields.io/pypi/pyversions/skill-seekers)](https://pypi.org/project/skill-seekers/)
[![Tests](https://github.com/yusufkaraaslan/Skill_Seekers/actions/workflows/tests.yml/badge.svg?branch=main)](https://github.com/yusufkaraaslan/Skill_Seekers/actions/workflows/tests.yml)
[![Downloads](https://img.shields.io/pypi/dm/skill-seekers)](https://pepy.tech/projects/skill-seekers)
[![License](https://img.shields.io/github/license/yusufkaraaslan/Skill_Seekers)](LICENSE)

English | [简体中文](README.zh-CN.md) | [日本語](README.ja.md) | [한국어](README.ko.md) | [Español](README.es.md) | [Français](README.fr.md) | [Deutsch](README.de.md) | [Português](README.pt-BR.md) | [Türkçe](README.tr.md) | [العربية](README.ar.md) | [हिन्दी](README.hi.md) | [Русский](README.ru.md)

[Quick start](#quick-start) · [Developer workspace](#developer-workspace) · [CLI reference](docs/reference/CLI_REFERENCE.md) · [Documentation](docs/README.md) · [Changelog](CHANGELOG.md)

## Quick start

Use Python 3.10 or later in a virtual environment. To open the local web app, install the published package with the `ui` extra.

```bash
python -m pip install "skill-seekers[ui]"
skill-seekers ui
```

For the CLI alone, use `python -m pip install skill-seekers`. This example reads up to ten pages from the Django docs and skips AI enhancement. You can also [work entirely with local files](#look-up-a-passage-or-build-a-skill).

```bash
skill-seekers create https://docs.djangoproject.com/ --name django --max-pages 10 --enhance-level 0
skill-seekers package output/django --target claude
```

Open `output/django/SKILL.md` to review the guide. The package is `output/django.zip`. Uploading is a separate step.

> **New on this branch** — The redesigned workspace, `context`, `create --install-to`, and `create --json` are [unreleased](CHANGELOG.md#unreleased). Follow the [source setup](#run-the-latest-code-from-source) to try them. Release wheels include the UI built for that version.

## Developer workspace

[![Skill Seekers workspace with a source field, recent skills, running jobs, and local agents](docs/assets/workspace-overview.png)](docs/guides/WEB_UI.md)

*The local workspace with sample projects.* [Create screen](docs/assets/workspace-create.png) · [Mobile view](docs/assets/workspace-mobile.png) · [Workspace guide](docs/guides/WEB_UI.md)

Launch `skill-seekers ui` from your project. It opens [localhost on port 8770](http://127.0.0.1:8770). The current directory is the workspace root. Use `--root ./my-project` to select another folder or `--no-browser` to start the server without opening a tab.

1. **Start with a source.** Paste a URL, `owner/repo`, or a local path into **Overview**. Choose **Continue** to see the detected type, suggested name, and output path. You can combine several sources in one skill.
2. **Review the build.** New drafts have AI enhancement and packaging off. Add an index, workflows, or export formats as needed. **Preview only** shows the plan in **Jobs** without fetching the source or writing a skill.
3. **Follow the job.** Read the live log, download packages, or open the completed skill. Previewing keeps your draft in the current browser tab.
4. **Find and edit.** Press **Ctrl+K** or **⌘K** to jump to a skill or page. Filter by project, quality, or installed agent, then edit `SKILL.md` and review its references.

### Run the latest code from source

Use Git and Node.js 22.12+ for this setup. If you already have a checkout, start with the install command in the repository root.

```bash
git clone https://github.com/yusufkaraaslan/Skill_Seekers.git
cd Skill_Seekers
python -m pip install -e ".[ui]"
npm --prefix ui ci
npm --prefix ui run build
skill-seekers ui
```

For CLI-only development, `python -m pip install -e .` is enough. The web UI is in beta. Its [API and local state](docs/guides/WEB_UI.md) may change between minor releases.

## Look up a passage or build a skill

### Ask one question about local Markdown

Try this from the checkout. It searches the same guides linked from this README.

```bash
skill-seekers context ./docs/guides "How do I preview a skill build?" --limit 1 --max-chars 460
```

The result cites `WEB_UI.md#start-with-a-source` and includes the instructions for **Preview only**. The command reads the current files, runs no AI model or skill scripts, and saves no index. It also accepts a Markdown file or an existing skill directory. Add `--json` for an agent or script.

### Keep the references searchable

For a task you repeat, bundle the guide and its references with a portable SQLite index.

```bash
skill-seekers create ./docs/guides --name workspace-guides --enhance-level 0 --index
python output/workspace-guides/scripts/search.py "preview a skill build" --context --limit 1
```

```text
output/workspace-guides/
├── SKILL.md          Entry point for the agent
├── references/       Source material organized by topic
└── scripts/          Added by --index
    ├── index.db      SQLite snapshot of the references
    └── search.py     Standalone search using Python's standard library
```

Use `--context` for cited excerpts or omit it for keyword matches. Rebuild the index when your sources change. [Search and indexing guide](docs/features/SKILL_SEARCH_INDEX.md) · [When a skill is worth creating](docs/strategy/SKILL_WORKFLOW_REVIEW.md)

### Install a project copy

Run from the root of the project that will use the skill. Preview the destination before copying.

```bash
skill-seekers install-agent output/workspace-guides --agent codex --dry-run
skill-seekers install-agent output/workspace-guides --agent codex
```

This copies the skill into `.agents/skills/workspace-guides/`. Invoke it as `$workspace-guides` in Codex. To build and install in one command, add `--install-to codex` to `create`. An existing copy is protected. Review it before using `install-agent --force` to replace it.

To teach Codex the [Skill Seekers workflow](skills/skill-seekers/SKILL.md) itself, run `skill-seekers install-agent skills/skill-seekers --agent codex` from this checkout and invoke `$skill-seekers`.

| Option | What it controls |
| --- | --- |
| `create --agent codex --enhance-level 1` | Ask Codex to edit the entry point during the build |
| `create --install-to codex` | Copy the finished skill to the current project |
| `create --json` | Report the build, index, installation paths, and warnings for scripts |

<details>
<summary>CLI installation destinations</summary>

| Agent flag | Destination | Scope |
| --- | --- | --- |
| `codex` | `.agents/skills/` | Project |
| `cursor` | `.cursor/skills/` | Project |
| `vscode`, `copilot` | `.github/skills/` | Project |
| `roo` | `.roo/skills/` | Project |
| `cline` | `.cline/skills/` | Project |
| `bolt` | `.bolt/skills/` | Project |
| `kilo` | `.kilo/skills/` | Project |
| `bob` | `.bob/skills/` | Project |
| `claude` | `~/.claude/skills/` | Global |
| `amp` | `~/.amp/skills/` | Global |
| `goose` | `~/.config/goose/skills/` | Global |
| `opencode` | `~/.opencode/skills/` | Global |
| `letta` | `~/.letta/skills/` | Global |
| `aide` | `~/.aide/skills/` | Global |
| `windsurf` | `~/.windsurf/skills/` | Global |
| `neovate` | `~/.neovate/skills/` | Global |
| `aider` | `~/.aider/skills/` | Global |
| `continue` | `~/.continue/skills/` | Global |
| `kimi-code` | `~/.kimi/skills/` | Global |
| `rovo` | `~/.rovo/skills/` | Global |

`install-agent --agent all` tries every registered destination, including global directories. The web app's **Install to CLI** action uses the [detected CLI locations](docs/guides/WEB_UI.md#install-organize-and-recover).

</details>

## Sources and build options

Use `detect` to check how a source will be interpreted before you start a build. In this example, `detect` identifies a GitHub repository from its owner and name.

```bash
skill-seekers detect facebook/react --json
skill-seekers create facebook/react --enhance-level 0
```

| Source | Example input for `skill-seekers create` |
| --- | --- |
| Documentation, GitHub, local code | `https://docs.djangoproject.com/`, `facebook/react`, `./my-project` |
| Documents, ebooks, slides | `manual.pdf`, `report.docx`, `book.epub`, `slides.pptx` |
| Notebooks and API specs | `analysis.ipynb`, `openapi.yaml` |
| Offline pages and feeds | `index.html`, `guide.adoc`, `feed.rss`, `curl.1` |
| Video | `--video-file ./demo.mp4` or `--video-url URL` |
| Confluence, Notion, Slack or Discord | `--conf-export-path ./wiki`, `--notion-export-path ./pages`, `--chat-export-path ./chat` |
| Multiple sources | A [unified JSON config](docs/features/UNIFIED_SCRAPING.md) or **Add source** in the workspace |

Choose `--preset quick` for a local file map, `standard` for API references, dependencies and tests, or `comprehensive` for deeper analysis and how-to guides. The preset and AI level are independent. For source-specific options, run `skill-seekers create --help-local`, `--help-web`, or `--help-all`.

<details>
<summary>Optional dependencies and AI workflows</summary>

Install only the extras you need, for example `python -m pip install "skill-seekers[docx,epub]"`.

| Extra | Adds |
| --- | --- |
| `ui`, `mcp` | Local web workspace or Model Context Protocol server |
| `docx`, `epub`, `jupyter`, `pptx`, `asciidoc` | Document readers |
| `confluence`, `notion`, `rss`, `chat` | Wiki, feed and chat imports |
| `video`, `video-full` | Transcripts and metadata, or additional transcription and visual processing |
| `browser` | Browser rendering for JavaScript sites |
| `all-llms` | Optional model provider SDKs |
| `rag-upload`, `all-cloud` | Vector database uploads or cloud storage clients |

The CLI normally defaults to enhancement level 2. Use `--enhance-level 0` to skip standard AI enhancement. Selected workflows can still call an agent. Local AI clients may use your provider subscription or credits.

- `skill-seekers scan ./my-project --out ./configs/scanned` asks an agent to identify frameworks and prepare [project configs](docs/getting-started/05-scan-a-project.md).
- `skill-seekers enhance output/django --agent codex` asks Codex to improve an existing skill.
- `skill-seekers workflows --help` shows how to inspect and apply [workflow presets](docs/user-guide/05-workflows.md).

See the [installation guide](docs/getting-started/01-installation.md), [video guide](docs/VIDEO_GUIDE.md), and [enhancement modes](docs/features/ENHANCEMENT_MODES.md).

</details>

## Export and integrate

`package` reads an existing skill directory. You can produce several formats from the same build without fetching the source again.

```bash
skill-seekers package output/django --target claude
skill-seekers package output/django --target langchain
skill-seekers package output/django --target llama-index
```

These commands write `django.zip`, `django-langchain.json`, and `django-llama-index.json` under `output/`. The web workspace keeps its packages in per-format folders under `output/_packages/` by default.

<details>
<summary>Package targets by use case</summary>

| Use | Values for `--target` |
| --- | --- |
| Agents and model providers | `claude`, `gemini`, `openai`, `minimax`, `opencode`, `kimi`, `deepseek`, `qwen`, `openrouter`, `requesty`, `teamorouter`, `straitly`, `litellm`, `together`, `fireworks` |
| Documents and developer tools | `markdown`, `atlas`, `ibm-bob` |
| Retrieval frameworks | `langchain`, `llama-index`, `haystack` |
| Vector stores and indexes | `chroma`, `faiss`, `weaviate`, `qdrant`, `pinecone` |

Available targets depend on installed dependencies. To use SDK-managed provider credentials, see [LiteLLM setup](docs/features/ENHANCEMENT_MODES.md#litellm). For the difference between chat validation and hosted uploads, see the [upload guide](docs/guides/UPLOAD_GUIDE.md). OpenAI uploads return a [vector store ID for Responses API file search](docs/integrations/OPENAI_INTEGRATION.md#step-5-ask-a-question-using-the-responses-api).

</details>

### Connect an MCP client

Install the server and configure your client to launch the Python module over stdio.

```bash
python -m pip install "skill-seekers[mcp]"
python -m skill_seekers.mcp.server_fastmcp
```

For a local HTTP server, append `--http --port 8765` to the module command. The workspace shows tools and connection details under **Environment**. [MCP setup](docs/guides/MCP_SETUP.md) · [Tool reference](docs/reference/MCP_REFERENCE.md) · [HTTP transport](docs/guides/HTTP_TRANSPORT.md)

## Documentation and help

| Task | Guide |
| --- | --- |
| Build a first skill | [Quick start](docs/getting-started/02-quick-start.md) · [Core concepts](docs/user-guide/01-core-concepts.md) |
| Choose a source | [Scraping guide](docs/user-guide/02-scraping.md) · [Config format](docs/reference/CONFIG_FORMAT.md) · [Large collections](docs/reference/LARGE_DOCUMENTATION.md) |
| Improve the result | [AI enhancement](docs/user-guide/03-enhancement.md) · [Workflows](docs/user-guide/05-workflows.md) |
| Integrate with an application | [Packaging](docs/user-guide/04-packaging.md) · [LangChain](docs/integrations/LANGCHAIN.md) · [RAG pipelines](docs/integrations/RAG_PIPELINES.md) |
| Diagnose a problem | [Troubleshooting](docs/user-guide/06-troubleshooting.md) · [Environment variables](docs/reference/ENVIRONMENT_VARIABLES.md) |
| Extend Skill Seekers | [Architecture](docs/UML_ARCHITECTURE.md) · [API reference](docs/reference/API_REFERENCE.md) · [Contributing](CONTRIBUTING.md) |

Run `skill-seekers doctor` to check your installation or `skill-seekers doctor --json` for a machine-readable report. For changes by version, see the [changelog](CHANGELOG.md) and [releases](https://github.com/yusufkaraaslan/Skill_Seekers/releases).

## Community

[Website](https://skillseekersweb.com/) · [Discussions](https://github.com/yusufkaraaslan/Skill_Seekers/discussions) · [Issues](https://github.com/yusufkaraaslan/Skill_Seekers/issues) · [Project board](https://github.com/users/yusufkaraaslan/projects/2)

Related projects include the [community configs](https://github.com/yusufkaraaslan/skill-seekers-configs), [GitHub Action](https://github.com/yusufkaraaslan/skill-seekers-action), [Claude Code plugin](https://github.com/yusufkaraaslan/skill-seekers-plugin), [Homebrew tap](https://github.com/yusufkaraaslan/homebrew-skill-seekers), and [documentation website](https://github.com/yusufkaraaslan/skillseekersweb).

[Trendshift listing](https://trendshift.io/repositories/18329) · [MseeP security assessment](https://mseep.ai/app/yusufkaraaslan-skill-seekers)

## Sponsors

<!-- SPONSORS:START -->

<!-- SPONSORS:END -->

[Become a sponsor](SPONSORSHIP.md) · [GitHub Sponsors](https://github.com/sponsors/yusufkaraaslan)

## License

Skill Seekers is available under the [MIT License](LICENSE).
