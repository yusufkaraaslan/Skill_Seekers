# MiniMax AI Integration Guide

Complete guide for using Skill Seekers with MiniMax AI platform.

---

## Overview

**MiniMax AI** provides compatible APIs for text enhancement. Skill Seekers keeps MiniMax-M3 as its default and offers MiniMax-M3.1-Flash as an explicit opt-in. Explicit legacy/custom model IDs and models saved in existing packages are preserved.

### Key Features

- **OpenAI-Compatible API**: Uses standard OpenAI client library
- **MiniMax-M3**: Default text model; opt into Flash with `--model MiniMax-M3.1-Flash`
- **Simple ZIP Format**: Easy packaging with system instructions
- **Knowledge Files**: Reference documentation included in package

---

## Prerequisites

### 1. Get MiniMax API Key

1. Visit [MiniMax Platform](https://platform.minimaxi.com/)
2. Create an account and verify
3. Navigate to API Keys section
4. Generate a new API key
5. Copy the key (starts with `eyJ` - JWT format)

### 2. Install Dependencies

```bash
# Install MiniMax support (includes openai library)
pip install skill-seekers[minimax]

# Or install all LLM platforms
pip install skill-seekers[all-llms]
```

### 3. Configure Environment

```bash
export MINIMAX_API_KEY=your-api-key
export MINIMAX_API_REGION=global_en
export MINIMAX_API_PROTOCOL=openai
export MINIMAX_THINKING=adaptive   # optional; Flash requires adaptive, M3 also accepts disabled
```

Add to your `~/.bashrc`, `~/.zshrc`, or `.env` file for persistence.

`MINIMAX_THINKING` controls reasoning for `AgentClient` and text enhancement
under both compatible protocols. Flash accepts only `adaptive`; an explicit
`disabled` setting raises before sending a Flash request. M3 accepts `adaptive`
or `disabled`. If unset, Skill Seekers omits the option: Flash defaults to
adaptive thinking, while M3 defaults to adaptive over OpenAI and disabled over
Anthropic. No reasoning-effort override is sent (Flash uses its API default,
`max`). Package validation uses the OpenAI protocol with the model's API defaults.
See the [official model guide](https://platform.minimax.io/docs/guides/models-intro.md).

For text enhancement and new packages, model precedence is `--model`, then
`SKILL_SEEKER_MODEL`, then `MINIMAX_MODEL`, then MiniMax-M3. Existing packages
retain their saved model when validated. To try Flash, select it explicitly and
unset `MINIMAX_THINKING` or set it to `adaptive`; Flash cannot disable thinking.
Its default maximum reasoning effort can affect token use and latency, so assess
it on your workload before selecting it persistently.

Image OCR and unpinned image/video calls retain MiniMax-M3. Explicit model
arguments and environment overrides still take precedence.

For inline video, select `MiniMax-M4` with either the OpenAI-compatible or
Anthropic-compatible protocol. The default `MiniMax-M3` uses the OpenAI-compatible
protocol for video. `AgentClient.call_with_video()` accepts MP4, AVI, MOV or MKV
clips up to 50 MB. Leave thinking at the provider default or select `adaptive` for M4. The client rejects `disabled` before sending a request. The normal video scraper still uses its frame-based workflow.

Choose the region and protocol that match your account:

| Region | OpenAI-compatible base URL | Anthropic-compatible base URL |
|--------|----------------------------|-------------------------------|
| `global_en` | `https://api.minimax.io/v1` | `https://api.minimax.io/anthropic` |
| `cn_zh` | `https://api.minimaxi.com/v1` | `https://api.minimaxi.com/anthropic` |

Set `MINIMAX_API_PROTOCOL` to `openai` or `anthropic`. Anthropic-compatible base
URLs already end in `/anthropic`; do not append `/v1` to the configured base URL.

---

## Complete Workflow

### Step 1: Scrape Documentation

```bash
# Scrape documentation website
skill-seekers create --config configs/react.json

# Or use quick preset
skill-seekers create https://docs.python.org/3/ --preset quick
```

### Step 2: Enhance with MiniMax-M3

```bash
# Enhance SKILL.md using MiniMax AI
skill-seekers enhance output/react/ --target minimax

# Opt into Flash for this enhancement
skill-seekers enhance output/react/ --target minimax --model MiniMax-M3.1-Flash
```

This step:
- Reads reference documentation
- Generates enhanced system instructions
- Creates backup of original SKILL.md
- Uses MiniMax-M3 for AI enhancement by default

### Step 3: Package for MiniMax

```bash
# Package as MiniMax-compatible ZIP
skill-seekers package output/react/ --target minimax

# Opt into Flash in the package metadata (default: MiniMax-M3)
skill-seekers package output/react/ --target minimax --model MiniMax-M3.1-Flash
```

**Output structure:**
```
react-minimax.zip
├── system_instructions.txt    # Main instructions (from SKILL.md)
├── knowledge_files/           # Reference documentation
│   ├── guide.md
│   ├── api-reference.md
│   └── examples.md
└── minimax_metadata.json      # Skill metadata
```

### Step 4: Validate Package

```bash
# Validate package with MiniMax API
skill-seekers upload react-minimax.zip --target minimax
```

This validates:
- Package structure
- API connectivity
- System instructions format

**Note:** MiniMax doesn't have persistent skill storage like Claude. The upload validates your package but you'll use the ZIP file directly with MiniMax's API.

---

## Using Your Skill

### Direct API Usage

```python
from openai import OpenAI
import zipfile
import json

# Extract package
with zipfile.ZipFile('react-minimax.zip', 'r') as zf:
    with zf.open('system_instructions.txt') as f:
        system_instructions = f.read().decode('utf-8')
    
    # Load metadata
    with zf.open('minimax_metadata.json') as f:
        metadata = json.load(f)

# Initialize MiniMax client (OpenAI-compatible)
client = OpenAI(
    api_key="eyJhbGciOiJSUzI1NiIsInR5cCI6IkpXVCJ9...",
    base_url="https://api.minimax.io/v1"
)

# Use with chat completions
response = client.chat.completions.create(
    model=metadata["model"],
    messages=[
        {"role": "system", "content": system_instructions},
        {"role": "user", "content": "How do I create a React component?"}
    ],
    temperature=0.3,
    max_tokens=2000
)

print(response.choices[0].message.content)
```

### With Knowledge Files

```python
import zipfile
from pathlib import Path

# Extract knowledge files
with zipfile.ZipFile('react-minimax.zip', 'r') as zf:
    zf.extractall('extracted_skill')

# Read all knowledge files
knowledge_dir = Path('extracted_skill/knowledge_files')
knowledge_files = []
for md_file in knowledge_dir.glob('*.md'):
    knowledge_files.append({
        'name': md_file.name,
        'content': md_file.read_text()
    })

# Include in context (truncate if too long)
context = "\n\n".join([f"## {kf['name']}\n{kf['content'][:5000]}" 
                     for kf in knowledge_files[:5]])

response = client.chat.completions.create(
    model=metadata["model"],
    messages=[
        {"role": "system", "content": system_instructions},
        {"role": "user", "content": f"Context: {context}\n\nQuestion: What are React hooks?"}
    ]
)
```

### Vision OCR for Video Frames

MiniMax-M3 accepts image input and can power the existing low-confidence OCR
fallback used during visual video extraction. Select MiniMax as the vision
provider, then run the normal video workflow:

```bash
export SKILL_SEEKER_VISION_PROVIDER=minimax
export MINIMAX_API_REGION=global_en
export MINIMAX_API_PROTOCOL=openai

skill-seekers create --video-file demo.mp4 --visual --vision-ocr
```

Use `MINIMAX_API_REGION=cn_zh` for the China endpoint. Both `openai` and
`anthropic` protocols support the same tool path. `MINIMAX_VISION_MODEL`
defaults to `MiniMax-M3`; MiniMax-M2.7 remains available for text workflows.

---

## API Reference

### SkillAdaptor Methods

```python
from skill_seekers.cli.adaptors import get_adaptor

# Get MiniMax adaptor
adaptor = get_adaptor('minimax')

# Format SKILL.md as system instructions
instructions = adaptor.format_skill_md(skill_dir, metadata)

# Package skill
package_path = adaptor.package(skill_dir, output_path)

# Validate package with MiniMax API
result = adaptor.upload(package_path, api_key)
print(result['message'])  # Validation result

# Enhance SKILL.md
success = adaptor.enhance(skill_dir, api_key)
```

### Environment Variables

| Variable | Description | Required |
|----------|-------------|----------|
| `MINIMAX_API_KEY` | Your MiniMax API key (JWT format) | Yes |
| `MINIMAX_API_REGION` | API region: `global_en` or `cn_zh` | No; defaults to `global_en` |
| `MINIMAX_API_PROTOCOL` | API protocol: `openai` or `anthropic` | No; defaults to `openai` |
| `MINIMAX_MODEL` | Model override for text enhancement and new packages; lower priority than `--model` and `SKILL_SEEKER_MODEL` | No |
| `MINIMAX_VISION_MODEL` | Model override for image OCR | No; defaults to `MiniMax-M3` |
| `SKILL_SEEKER_VISION_PROVIDER` | Set to `minimax` to use MiniMax for vision OCR | No |

---

## Troubleshooting

### Invalid API Key Format

**Error:** `Invalid API key format`

**Solution:** MiniMax API keys use JWT format starting with `eyJ`. Check:
```bash
# Should start with 'eyJ'
echo $MINIMAX_API_KEY | head -c 10
# Output: eyJhbGciOi
```

### OpenAI Library Not Installed

**Error:** `ModuleNotFoundError: No module named 'openai'`

**Solution:**
```bash
pip install skill-seekers[minimax]
# or
pip install openai>=1.0.0
```

### Upload Timeout

**Error:** `Upload timed out`

**Solution:**
- Check internet connection
- Try again (temporary network issue)
- Verify API key is correct
- Check MiniMax platform status

### Connection Error

**Error:** `Connection error`

**Solution:**
- Verify internet connectivity
- Check if MiniMax API endpoint is accessible:
```bash
curl https://api.minimax.io/v1/models
```
- Try with VPN if in restricted region

### Package Validation Failed

**Error:** `Invalid package: system_instructions.txt not found`

**Solution:**
- Ensure SKILL.md exists before packaging
- Check package contents:
```bash
unzip -l react-minimax.zip
```
- Re-package the skill

---

## Best Practices

### 1. Keep References Organized

Structure your documentation:
```
output/react/
├── SKILL.md              # Main instructions
├── references/
│   ├── 01-getting-started.md
│   ├── 02-components.md
│   ├── 03-hooks.md
│   └── 04-api-reference.md
└── assets/
    └── diagrams/
```

### 2. Use Enhancement

Always enhance before packaging:
```bash
# Enhancement improves system instructions quality
skill-seekers enhance output/react/ --target minimax
```

### 3. Test Before Deployment

```bash
# Validate package
skill-seekers upload react-minimax.zip --target minimax

# If successful, package is ready to use
```

### 4. Version Your Skills

```bash
# Include version in output name
skill-seekers package output/react/ --target minimax
```

---

## Comparison with Other Platforms

| Feature | MiniMax | Claude | Gemini | OpenAI |
|---------|---------|--------|--------|--------|
| **Format** | ZIP | ZIP | tar.gz | ZIP |
| **Upload** | Validation | Full API | Full API | Full API |
| **Enhancement** | MiniMax-M3 (Flash opt-in) | Claude Sonnet | Gemini 2.0 | GPT-4o |
| **API Type** | OpenAI-compatible | Anthropic | Google | OpenAI |
| **Key Format** | JWT (eyJ...) | sk-ant... | AIza... | sk-... |
| **Knowledge Files** | Included in ZIP | Included | Included | Vector Store |

---

## Advanced Usage

### Custom Enhancement Prompt

Programmatically customize enhancement:

```python
from skill_seekers.cli.adaptors import get_adaptor
from pathlib import Path

adaptor = get_adaptor('minimax')
skill_dir = Path('output/react')

# Build custom prompt
references = adaptor._read_reference_files(skill_dir / 'references')
prompt = adaptor._build_enhancement_prompt(
    skill_name='React',
    references=references,
    current_skill_md=(skill_dir / 'SKILL.md').read_text()
)

# Customize prompt
prompt += "\n\nADDITIONAL FOCUS: Emphasize React 18 concurrent features."

# Use with your own API call
```

### Batch Processing

```bash
# Process multiple frameworks
for framework in react vue angular; do
    skill-seekers create --config configs/${framework}.json
    skill-seekers enhance output/${framework}/ --target minimax
    skill-seekers package output/${framework}/ --target minimax --output ${framework}-minimax.zip
done
```

---

## Resources

- [MiniMax Platform](https://platform.minimaxi.com/)
- [MiniMax API Documentation](https://platform.minimaxi.com/document)
- [OpenAI Python Client](https://github.com/openai/openai-python)
- [Multi-LLM Support Guide](MULTI_LLM_SUPPORT.md)

---

## Next Steps

1. Get your [MiniMax API key](https://platform.minimaxi.com/)
2. Install dependencies: `pip install skill-seekers[minimax]`
3. Try the [Quick Start example](#complete-workflow)
4. Explore [advanced usage](#advanced-usage) patterns

For help, see [Troubleshooting](#troubleshooting) or open an issue on GitHub.
