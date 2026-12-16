---
name: skill-seekers
description: Use Skill Seekers to find evidence in local Markdown, turn documentation, source code or PDFs into reusable skills, and install or verify skills for an agent.
---

# Skill Seekers

## Prerequisites

Use the CLI in the active project environment. Check available commands with
`skill-seekers --help`. If needed, install with `pip install skill-seekers`.

## Commands

| Goal | Command |
|---|---|
| Answer one question | `skill-seekers context ./docs "How do I run tests?"` |
| Check source type | `skill-seekers detect ./path --json` |
| Build from a local project | `skill-seekers create ./path --name my-project --enhance-level 0` |
| Read a documentation site | `skill-seekers create https://docs.example.com --enhance-level 0` |
| Analyze a repository | `skill-seekers create owner/repo --enhance-level 0` |
| Convert a PDF | `skill-seekers create document.pdf --enhance-level 0` |

## Reuse project documentation in Codex

Run from the project root. Pick a name that will be recognizable in a list of skills.
Choose this workflow when the user wants to install the skill in the project.

```bash
skill-seekers create ./docs --name service-guides --index --enhance-level 0 --install-to codex
python .agents/skills/service-guides/scripts/search.py "running tests" --context
```

Use `$service-guides` to invoke the installed skill. For a skill that was already
built, use `skill-seekers install-agent output/service-guides --agent codex`.
Preserve existing installations unless replacement was requested.

## Verify and refine

- Open the relevant linked guide and check a real task against the source.
- Check versions and prerequisites before using commands from the documentation.
- If an excerpt is incomplete, read the cited section. Try exact names when a question misses.
- For AI enhancement, `skill-seekers enhance output/service-guides --agent codex`
  uses a separate process. Review the result before installing it.
- Use `skill-seekers create --help-local`, `--help-web` or `--help-all` for source options.
- Only package or upload when requested. A local installation works without either step.

---
