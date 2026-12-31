# Packaging Guide

Package an existing skill for a model provider, a developer tool, or a retrieval system. To install a skill directly into a project, use [`install-agent`](../reference/CLI_REFERENCE.md#install-agent).

## Overview

The CLI writes packages next to the source skill. Use `--target` to choose a specific format. Without a target the CLI checks the configured providers and falls back to Markdown. The [developer workspace](../guides/WEB_UI.md) stores exports separately under `output/_packages/<target>/` by default.

## Supported Platforms

| Platform | Format | Extension | Best For |
|----------|--------|-----------|----------|
| **Claude AI** | ZIP + YAML | `.zip` | Claude Code, Claude API |
| **Google Gemini** | tar.gz | `.tar.gz` | Gemini skills |
| **OpenAI** | ZIP | `.zip` | Responses API file search after upload |
| **MiniMax** | ZIP | `.zip` | MiniMax platform |
| **OpenCode** | Skill directory | folder | OpenCode |
| **Kimi** | ZIP | `.zip` | Kimi platform |
| **DeepSeek** | ZIP | `.zip` | DeepSeek platform |
| **Qwen** | ZIP | `.zip` | Qwen platform |
| **OpenRouter** | ZIP | `.zip` | Multi-model routing |
| **Requesty** | ZIP | `.zip` | Multi-model routing |
| **TeamoRouter** | ZIP | `.zip` | Multi-model routing |
| **Straitly** | ZIP | `.zip` | Multi-model routing |
| **AI API (aiapi.network)** | ZIP | `.zip` | Multi-model access |
| **LiteLLM** | ZIP | `.zip` | SDK-managed model routing |
| **Together AI** | ZIP | `.zip` | Open-source models |
| **Fireworks AI** | ZIP | `.zip` | Fast inference |
| **LangChain** | Documents | `.json` | RAG pipelines |
| **LlamaIndex** | Text nodes | `.json` | Query engines |
| **Haystack** | Documents | `.json` | Document retrieval |
| **Pinecone** | Records | `.json` | Vector upsert |
| **ChromaDB** | Records | `.json` | Local vector database |
| **Weaviate** | Objects | `.json` | Vector database |
| **Qdrant** | Points | `.json` | Vector database |
| **FAISS** | Documents for indexing | `.json` | Local similarity search |
| **Markdown** | ZIP | `.zip` | Markdown export |
| **Atlas** | ZIP | `.zip` | Atlas |
| **IBM Bob** | Skill directory | folder | IBM Bob |

---

## Basic Packaging

### Package for Claude

```bash
skill-seekers package output/my-skill/ --target claude

# Output: output/my-skill.zip
```

### Package for Other Platforms

```bash
# Google Gemini
skill-seekers package output/my-skill/ --target gemini
# Output: output/my-skill-gemini.tar.gz

# OpenAI
skill-seekers package output/my-skill/ --target openai
# Output: output/my-skill-openai.zip

# LangChain
skill-seekers package output/my-skill/ --target langchain
# Output: output/my-skill-langchain.json

# ChromaDB
skill-seekers package output/my-skill/ --target chroma
# Output: output/my-skill-chroma.json
```

---

## Multi-Platform Packaging

### Create multiple packages from one skill

```bash
# Create skill once
skill-seekers create ./docs --name my-skill --enhance-level 0

# Package for multiple platforms
for platform in claude gemini openai langchain; do
  echo "Packaging for $platform..."
  skill-seekers package output/my-skill/ --target $platform
done

# Results:
# output/my-skill.zip
# output/my-skill-gemini.tar.gz
# output/my-skill-openai.zip
# output/my-skill-langchain.json
```

### Batch Packaging Script

```bash
#!/bin/bash
SKILL_DIR="output/my-skill"
PLATFORMS="claude gemini openai langchain llama-index chroma"

for platform in $PLATFORMS; do
  echo "▶️ Packaging for $platform..."
  skill-seekers package "$SKILL_DIR" --target "$platform"
  
  if [ $? -eq 0 ]; then
    echo "✅ $platform done"
  else
    echo "❌ $platform failed"
 fi
done

echo "🎉 All platforms packaged!"
```

---

## Packaging Options

### Skip Quality Check

```bash
# Skip validation (faster)
skill-seekers package output/my-skill/ --skip-quality-check
```

### Don't Open Output Folder

```bash
# Prevent opening folder after packaging
skill-seekers package output/my-skill/ --no-open
```

### Auto-Upload After Packaging

```bash
# Package and upload
export ANTHROPIC_API_KEY=sk-ant-...
skill-seekers package output/my-skill/ --target claude --upload
```

---

## Streaming Mode

For very large skills, use streaming to reduce memory usage:

```bash
# Enable streaming
skill-seekers package output/large-skill/ --streaming

# Custom chunk size
skill-seekers package output/large-skill/ \
  --streaming \
  --streaming-chunk-chars 2000 \
  --streaming-overlap-chars 100
```

**When to use:**
- Skills > 500 pages
- Limited RAM (< 8GB)
- Batch processing many skills

---

## RAG Chunking

Optimize for Retrieval-Augmented Generation:

```bash
# Enable semantic chunking
skill-seekers package output/my-skill/ \
  --target langchain \
  --chunk-for-rag \
  --chunk-tokens 512

# Custom chunk size
skill-seekers package output/my-skill/ \
  --target chroma \
  --chunk-tokens 256 \
  --chunk-overlap-tokens 50
```

**Chunking Options:**

| Option | Default | Description |
|--------|---------|-------------|
| `--chunk-for-rag` | auto | Enable chunking |
| `--chunk-tokens` | 512 | Tokens per chunk |
| `--chunk-overlap-tokens` | 50 | Overlap between chunks (tokens) |
| `--no-preserve-code-blocks` | - | Allow splitting code blocks |

> **Auto-scaling overlap:** When `--chunk-tokens` is set to a non-default value but `--chunk-overlap-tokens` is left at default (50), the overlap automatically scales to `max(50, chunk_tokens / 10)` for better context preservation with larger chunks.

---

## Platform-Specific Details

### Claude AI

```bash
skill-seekers package output/my-skill/ --target claude
```

**Upload:**
```bash
# Auto-upload
skill-seekers package output/my-skill/ --target claude --upload

# Manual upload
skill-seekers upload output/my-skill.zip --target claude
```

**Format:**
- ZIP archive
- Contains SKILL.md + references/
- Includes YAML manifest

---

### Google Gemini

```bash
skill-seekers package output/my-skill/ --target gemini
```

**Upload:**
```bash
export GOOGLE_API_KEY=AIza...
skill-seekers upload output/my-skill-gemini.tar.gz --target gemini
```

**Format:**
- tar.gz archive
- Optimized for Gemini's format

---

### OpenAI ChatGPT

```bash
skill-seekers package output/my-skill/ --target openai
```

**Upload:**
```bash
export OPENAI_API_KEY=sk-...
skill-seekers upload output/my-skill-openai.zip --target openai
```

**Format:**
- ZIP with reference files for indexing
- Ready for Responses API

---

### LangChain

```bash
skill-seekers package output/my-skill/ --target langchain
```

The JSON file contains a list of records with `page_content` and `metadata`. Read the generated file directly.

```python
import json
from pathlib import Path

from langchain_core.documents import Document

records = json.loads(Path("output/my-skill-langchain.json").read_text(encoding="utf-8"))
docs = [Document(**record) for record in records]
```

---

### ChromaDB

```bash
skill-seekers package output/my-skill/ --target chroma
```

**Upload:**
```bash
# Local ChromaDB
skill-seekers upload output/my-skill-chroma.json --target chroma

# With custom URL
skill-seekers upload output/my-skill-chroma.json \
  --target chroma \
  --chroma-url http://localhost:8000
```

**Usage:**
```python
import chromadb

client = chromadb.HttpClient(host="localhost", port=8000)
collection = client.get_collection("my-skill")
```

---

### Weaviate

```bash
skill-seekers package output/my-skill/ --target weaviate
```

**Upload:**
```bash
# Local Weaviate
skill-seekers upload output/my-skill-weaviate.json --target weaviate

# Weaviate Cloud
skill-seekers upload output/my-skill-weaviate.json \
  --target weaviate \
  --use-cloud \
  --cluster-url https://xxx.weaviate.network
```

---

### Cursor IDE

```bash
# Install directly into Cursor's skills directory
skill-seekers install-agent output/my-skill/ --agent cursor
```

The project copy goes under `.cursor/skills/`.

---

### Windsurf IDE

```bash
skill-seekers install-agent output/my-skill/ --agent windsurf
```

The global copy goes under `~/.windsurf/skills/`.

---

## Quality Check

Before packaging, skills are validated:

```bash
# Check quality
skill-seekers quality output/my-skill/

# Detailed report
skill-seekers quality output/my-skill/ --report

# Set minimum threshold (exits non-zero below it; without --threshold the
# command only reports and always exits 0)
skill-seekers quality output/my-skill/ --threshold 7.0
```

**Quality Metrics:**
- SKILL.md completeness
- Code example coverage
- Navigation structure
- Reference file organization
- Provisional English readability metrics, including average paragraph length in sentences
- Aggregated warnings for sentences over 30 words and paragraphs over 200 words

Readability scores use English-language formulas and may be inaccurate for non-English content.
The lightweight syllable heuristic counts vowel groups and adjusts common silent endings, so
results can also be less reliable for very short text, proper names, abbreviations, and unusual
words. Headings, lists, and link targets are treated as text; simple punctuation rules determine
sentence boundaries, so abbreviations and decimals can affect averages. Code and YAML frontmatter
are excluded from the calculation.

---

## Output Structure

### After Packaging

```
output/
├── my-skill/                    # Source skill
│   ├── SKILL.md
│   └── references/
│
├── my-skill.zip                 # Claude package
├── my-skill-gemini.tar.gz       # Gemini package
├── my-skill-openai.zip          # OpenAI package
├── my-skill-langchain.json      # LangChain documents
├── my-skill-chroma.json         # ChromaDB package
└── my-skill-weaviate.json       # Weaviate package
```

---

## Troubleshooting

### "Package validation failed"

**Problem:** SKILL.md is missing or malformed

**Solution:**
```bash
# Check skill structure
ls output/my-skill/

# Rebuild if needed
skill-seekers create --config my-config --skip-scrape

# Or recreate
skill-seekers create ./docs --name my-skill --enhance-level 0
```

### "Target platform not supported"

**Problem:** Typo in target name

**Solution:**
```bash
# Check available targets
skill-seekers package --help

# Common targets: claude, gemini, openai, langchain, chroma, weaviate
```

### "Upload failed"

**Problem:** Missing API key

**Solution:**
```bash
# Set API key
export ANTHROPIC_API_KEY=sk-ant-...
export GOOGLE_API_KEY=AIza...
export OPENAI_API_KEY=sk-...

# Try again
skill-seekers upload output/my-skill.zip --target claude
```

### "Out of memory"

**Problem:** Skill too large for memory

**Solution:**
```bash
# Use streaming mode
skill-seekers package output/my-skill/ --streaming

# Smaller chunks
skill-seekers package output/my-skill/ --streaming --streaming-chunk-chars 1000
```

---

## Best Practices

### 1. Package Once, Use Everywhere

```bash
# Create once
skill-seekers create ./docs --name my-skill --enhance-level 0

# Package for all needed platforms
for platform in claude gemini langchain; do
  skill-seekers package output/my-skill/ --target $platform
done
```

### 2. Check Quality Before Packaging

```bash
# Validate first
skill-seekers quality output/my-skill/ --threshold 6.0

# Then package
skill-seekers package output/my-skill/
```

### 3. Use Streaming for Large Skills

```bash
# Automatically detected, but can force
skill-seekers package output/large-skill/ --streaming
```

### 4. Keep Original Skill Directory

Don't delete `output/my-skill/` after packaging - you might want to:
- Re-package for other platforms
- Apply different workflows
- Update and re-enhance

---

## Next Steps

- [Workflows Guide](05-workflows.md) - Apply workflows before packaging
- [MCP Reference](../reference/MCP_REFERENCE.md) - Package via MCP
- [Vector DB Integrations](../integrations/) - Platform-specific guides
