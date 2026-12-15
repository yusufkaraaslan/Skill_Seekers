# Quick Start Guide

For the commands in this checkout, run `pip install -e .` at the repository root. The published package can lag development.

## Open the developer workspace

Install the release with `python -m pip install "skill-seekers[ui]"` and run `skill-seekers ui` from your project. For the new interface on this branch, complete the [source build](../guides/WEB_UI.md#launch-the-workspace) first. Start in **Overview**, enter a source, then choose **Continue**. Select **Preview only** to review a build before creating files.

## Start with one question

```bash
skill-seekers context ./docs/features "How can I set the PDF chunk size?" --limit 1
```

This reads local Markdown and returns the matching section with a citation. It needs no saved index or AI. For repeated tasks, run the following from your target project and invoke `$project-guides` in Codex.

```bash
skill-seekers create ./docs --name project-guides --enhance-level 0 --index --install-to codex
```

The skill stays in `output/project-guides/` and a copy goes into `.agents/skills/project-guides/`. Omit `--install-to codex` to review first. See [lookup and indexing](../features/SKILL_SEARCH_INDEX.md) for options.

---

## Package a web guide for Claude

```bash
# 1. Install Skill Seekers
pip install skill-seekers

# 2. Create a small sample from the documentation
skill-seekers create https://docs.djangoproject.com/ --name django --max-pages 10 --enhance-level 0

# 3. Package it for your AI platform
skill-seekers package output/django --target claude
```

Review `output/django/SKILL.md` and the packaged skill in `output/django.zip`.

---

## What You Can Create From

The `create` command auto-detects your source:

| Source Type | Example Command |
|-------------|-----------------|
| **Documentation** | `skill-seekers create https://react.dev/` |
| **GitHub Repo** | `skill-seekers create facebook/react` |
| **Local Code** | `skill-seekers create ./my-project` |
| **PDF File** | `skill-seekers create manual.pdf` |
| **Word Document** | `skill-seekers create report.docx` |
| **EPUB Book** | `skill-seekers create book.epub` |
| **Video** | `skill-seekers create https://youtube.com/watch?v=...` |
| **Jupyter Notebook** | `skill-seekers create analysis.ipynb` |
| **Local HTML (file)** | `skill-seekers create page.html` |
| **Local HTML (directory)** | `skill-seekers create ./mirror_output/site/` |
| **OpenAPI Spec** | `skill-seekers create api-spec.yaml` |
| **AsciiDoc** | `skill-seekers create guide.adoc` |
| **PowerPoint** | `skill-seekers create slides.pptx` |
| **RSS/Atom Feed** | `skill-seekers create feed.rss` |
| **Man Page** | `skill-seekers create grep.1` |
| **Confluence** | `skill-seekers create --space-key  DEV` |
| **Notion** | `skill-seekers create --database-id  abc123` |
| **Slack/Discord** | `skill-seekers create --chat-export-path  slack-export/` |
| **Config File** | `skill-seekers create configs/custom.json` |

For an existing project where you don't know yet which frameworks you need skills for, use `skill-seekers scan <dir>` — it AI-detects the stack and emits one config per framework. See [Scan a project](05-scan-a-project.md).

---

## Examples by Source

### Documentation Website

```bash
# React documentation
skill-seekers create https://react.dev/
skill-seekers package output/react --target claude

# Django documentation  
skill-seekers create https://docs.djangoproject.com/ --name django --max-pages 10 --enhance-level 0
skill-seekers package output/django --target claude
```

### GitHub Repository

```bash
# React source code
skill-seekers create facebook/react
skill-seekers package output/react --target claude

# Your own repo
skill-seekers create yourusername/yourrepo
skill-seekers package output/yourrepo --target claude
```

### Local Project

```bash
# Your codebase
skill-seekers create ./my-project
skill-seekers package output/my-project --target claude

# Specific directory
cd ~/projects/my-api
skill-seekers create .
skill-seekers package output/my-api --target claude
```

### PDF Document

```bash
# Technical manual
skill-seekers create manual.pdf --name product-docs
skill-seekers package output/product-docs --target claude

# Research paper
skill-seekers create paper.pdf --name research
skill-seekers package output/research --target claude
```

### Video

```bash
# YouTube video transcript
skill-seekers create https://www.youtube.com/watch?v=dQw4w9WgXcQ --name tutorial
skill-seekers package output/tutorial --target claude
```

### Jupyter Notebook

```bash
# Data science notebook
skill-seekers create analysis.ipynb --name ml-analysis
skill-seekers package output/ml-analysis --target claude
```

### PowerPoint / Word / EPUB

```bash
# PowerPoint slides
skill-seekers create presentation.pptx --name quarterly-review

# Word document
skill-seekers create spec.docx --name api-spec

# EPUB book
skill-seekers create rust-book.epub --name rust-guide
```

### Confluence / Notion / Slack

```bash
# Confluence wiki space
skill-seekers create --space-key  DEV --name team-docs

# Notion workspace
skill-seekers create --database-id  abc123 --name product-wiki

# Slack/Discord export
skill-seekers create --chat-export-path  slack-export/ --name team-chat
```

---

## Common Options

### Specify a Name

```bash
skill-seekers create https://docs.example.com/ --name my-docs
```

### Add Description

```bash
skill-seekers create facebook/react --description "React source code analysis"
```

### Dry Run (Preview)

```bash
skill-seekers create https://react.dev/ --dry-run
```

### Skip Enhancement (Faster)

```bash
skill-seekers create https://react.dev/ --enhance-level 0
```

### Choose the scope of local analysis

```bash
# Map source files and collect guides
skill-seekers create ./my-project --preset quick --enhance-level 0

# Include API details, test examples and how-to guides
skill-seekers create ./my-project --preset comprehensive --enhance-level 0
```

---

## Package for Different Platforms

### Claude AI

```bash
skill-seekers package output/my-skill/ --target claude
# Creates output/my-skill.zip
```

### Google Gemini

```bash
skill-seekers package output/my-skill/ --target gemini
# Creates: output/my-skill-gemini.tar.gz
```

### OpenAI ChatGPT

```bash
skill-seekers package output/my-skill/ --target openai
# Creates: output/my-skill-openai.zip
```

### LangChain

```bash
skill-seekers package output/my-skill/ --target langchain
# Creates: output/my-skill-langchain.json
```

### Multiple Platforms

```bash
for platform in claude gemini openai; do
  skill-seekers package output/my-skill/ --target $platform
done
```

---

## Upload to Platform

### Upload to Claude

```bash
export ANTHROPIC_API_KEY=sk-ant-...
skill-seekers upload output/my-skill.zip --target claude
```

### Upload to Gemini

```bash
export GOOGLE_API_KEY=AIza...
skill-seekers upload output/my-skill-gemini.tar.gz --target gemini
```

### Auto-Upload After Package

```bash
export ANTHROPIC_API_KEY=sk-ant-...
skill-seekers package output/my-skill/ --target claude --upload
```

---

## Complete One-Command Workflow

Use `install` for everything in one step:

```bash
# Complete: scrape → enhance → package → upload
export ANTHROPIC_API_KEY=sk-ant-...
skill-seekers install --config react --target claude

# Skip upload
skill-seekers install --config react --target claude --no-upload
```

---

## Output Structure

After running `create`, you'll have:

```
output/
├── django/                    # The skill
│   ├── SKILL.md              # Main skill file
│   └── references/           # Organized documentation
│       ├── index.md
│       ├── getting_started.md
│       └── api_reference.md
│
└── django.zip                # Packaged skill (after package)
```

---

## Time Estimates

| Source Type | Size | Time |
|-------------|------|------|
| Small docs (< 50 pages) | ~10 MB | 2-5 min |
| Medium docs (50-200 pages) | ~50 MB | 10-20 min |
| Large docs (200-500 pages) | ~200 MB | 30-60 min |
| GitHub repo (< 1000 files) | varies | 5-15 min |
| Local project | varies | 2-10 min |
| PDF (< 100 pages) | ~5 MB | 1-3 min |

*Times include scraping + enhancement (level 2). Use `--enhance-level 0` to skip enhancement.*

---

## Quick Tips

### Test First with Dry Run

```bash
skill-seekers create https://docs.example.com/ --dry-run
```

### Start with a small web sample

```bash
skill-seekers create https://react.dev/ --max-pages 5 --enhance-level 0
```

### Skip Enhancement for Speed

```bash
skill-seekers create https://react.dev/ --enhance-level 0
skill-seekers enhance output/react/  # Enhance later
```

### Check Available Configs

```bash
skill-seekers estimate --all
```

### Resume Interrupted Jobs

```bash
skill-seekers resume --list
skill-seekers resume <job-id>
```

---

## Next Steps

- [Your First Skill](03-your-first-skill.md) - Complete walkthrough
- [Core Concepts](../user-guide/01-core-concepts.md) - Understand how it works
- [Scraping Guide](../user-guide/02-scraping.md) - All scraping options

---

## Troubleshooting

### "command not found"

```bash
# Add to PATH
export PATH="$HOME/.local/bin:$PATH"
```

### "No module named 'skill_seekers'"

```bash
# Reinstall
pip install --force-reinstall skill-seekers
```

### Scraping too slow

```bash
# Use async mode
skill-seekers create https://react.dev/ --async --workers 5
```

### Out of memory

```bash
# Use streaming mode
skill-seekers package output/large-skill/ --streaming
```

---

## See Also

- [Installation Guide](01-installation.md) - Detailed installation
- [CLI Reference](../reference/CLI_REFERENCE.md) - All commands
- [Config Format](../reference/CONFIG_FORMAT.md) - Custom configurations
