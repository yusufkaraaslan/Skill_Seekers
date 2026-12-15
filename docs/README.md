# Skill Seekers Documentation

Use Skill Seekers to turn source material into a guide for your agent, export references to a retrieval system, or look up a passage in local Markdown.

- [Open the developer workspace](guides/WEB_UI.md) to create, edit, install, and export skills in the browser.
- [Find a cited passage or add a search index](features/SKILL_SEARCH_INDEX.md) to a reusable skill.
- [Check release notes](../CHANGELOG.md) for differences between the checkout and the published package.

## Where Should I Start?

### 🚀 I'm New Here

Start with our **Getting Started** guides:

1. [Installation](getting-started/01-installation.md) - Install Skill Seekers
2. [Quick Start](getting-started/02-quick-start.md) - Look up a question or build your first skill
3. [Your First Skill](getting-started/03-your-first-skill.md) - Complete walkthrough
4. [Next Steps](getting-started/04-next-steps.md) - Where to go from here
5. [Scan a Project](getting-started/05-scan-a-project.md) - Bootstrap configs from a codebase

### 📖 I Want to Learn

Explore our **User Guides**:

- [Core Concepts](user-guide/01-core-concepts.md) - How Skill Seekers works
- [Scraping Guide](user-guide/02-scraping.md) - All scraping options
- [Enhancement Guide](user-guide/03-enhancement.md) - AI enhancement explained
- [Packaging Guide](user-guide/04-packaging.md) - Export to platforms
- [Workflows Guide](user-guide/05-workflows.md) - Enhancement workflows
- [Troubleshooting](user-guide/06-troubleshooting.md) - Common issues

### 📚 I Need Reference

Look up specific information:

- [CLI Reference](reference/CLI_REFERENCE.md) - Options, examples, and exit codes
- [MCP Reference](reference/MCP_REFERENCE.md) - 40 MCP tools
- [Config Format](reference/CONFIG_FORMAT.md) - JSON specification
- [Environment Variables](reference/ENVIRONMENT_VARIABLES.md) - All env vars
- [FAQ](FAQ.md) - Frequently asked questions
- [Troubleshooting](TROUBLESHOOTING.md) - Full troubleshooting reference

### 🚀 I'm Ready for Advanced Topics

Power user features:

- [MCP Server Setup](advanced/mcp-server.md) - MCP integration
- [MCP Tools Deep Dive](advanced/mcp-server.md) - Advanced MCP usage
- [Custom Workflows](advanced/custom-workflows.md) - Create workflows
- [Multi-Source Scraping](advanced/multi-source.md) - Combine sources

---

## Quick Reference

### Build a small skill from a website

```bash
# 1. Install
pip install skill-seekers

# 2. Create skill
skill-seekers create https://docs.djangoproject.com/ --name django --max-pages 10 --enhance-level 0

# 3. Package for Claude
skill-seekers package output/django --target claude
```

### Common Commands

```bash
# Open the workspace after installing the ui extra
skill-seekers ui

# Search Markdown directly from a checkout
skill-seekers context ./docs/guides "How do I preview a skill build?" --limit 1

# Create from any source (auto-detects type)
skill-seekers create https://docs.djangoproject.com/ --name django --max-pages 10 --enhance-level 0
skill-seekers create facebook/react
skill-seekers create manual.pdf
skill-seekers create notebook.ipynb

# Scan a project for tech stack — emits one config per framework
skill-seekers scan ./my-react-app --out ./configs/scanned/

# Enhance skill
skill-seekers enhance output/my-skill/

# Package for platform
skill-seekers package output/my-skill/ --target claude

# Upload
skill-seekers upload output/my-skill.zip --target claude

# Install complete workflow
skill-seekers install --config react --target claude

# Preview how a source will be detected (no skill created)
skill-seekers detect https://docs.djangoproject.com/ --json

# Doctor / diagnostics
skill-seekers doctor
skill-seekers doctor --json   # machine-readable, for CI and agents
```

---

## Documentation Structure

```
docs/
├── README.md                 # This file - start here
├── ARCHITECTURE.md          # How docs are organized
├── UML_ARCHITECTURE.md      # Software architecture (UML diagrams)
├── UNIFICATION_PLAN.md      # Grand Unification refactor plan + phase results
├── BUG_AUDIT.md             # Full-codebase bug audit (historical record)
│
├── getting-started/         # For new users
│   ├── 01-installation.md
│   ├── 02-quick-start.md
│   ├── 03-your-first-skill.md
│   ├── 04-next-steps.md
│   └── 05-scan-a-project.md
│
├── user-guide/              # Common tasks
│   ├── 01-core-concepts.md
│   ├── 02-scraping.md
│   ├── 03-enhancement.md
│   ├── 04-packaging.md
│   ├── 05-workflows.md
│   └── 06-troubleshooting.md
│
├── guides/                  # How-to guides
│   ├── WEB_UI.md             # Local developer workspace
│   ├── MCP_SETUP.md
│   ├── MIGRATION_GUIDE.md
│   ├── TESTING_GUIDE.md
│   └── UPLOAD_GUIDE.md
│
├── integrations/            # Platform integrations
│   ├── LANGCHAIN.md
│   ├── LLAMA_INDEX.md
│   ├── CURSOR.md
│   └── ...
│
├── features/                # Feature deep-dives
│   ├── BOOTSTRAP_SKILL.md
│   ├── UNIFIED_SCRAPING.md
│   └── ENHANCEMENT.md
│
├── reference/               # Technical reference
│   ├── CLI_REFERENCE.md     # CLI commands and examples
│   ├── MCP_REFERENCE.md     # 40 MCP tools
│   ├── CONFIG_FORMAT.md     # JSON spec
│   └── ENVIRONMENT_VARIABLES.md
│
├── advanced/                # Power user topics
│   ├── mcp-server.md
│   ├── custom-workflows.md
│   └── multi-source.md
│
├── archive/                 # Legacy docs
├── blog/                    # Blog posts
├── case-studies/            # Case studies
├── plans/                   # Feature plans
├── roadmap/                 # Roadmap
├── strategy/                # Strategy docs
└── zh-CN/                   # Chinese translations
```

---

## By Use Case

### I Want to Build AI Skills

For Claude, Gemini, ChatGPT:

1. [Quick Start](getting-started/02-quick-start.md)
2. [Enhancement Guide](user-guide/03-enhancement.md)
3. [Workflows Guide](user-guide/05-workflows.md)

### I Want to Build RAG Pipelines

For LangChain, LlamaIndex, vector DBs:

1. [Core Concepts](user-guide/01-core-concepts.md)
2. [Packaging Guide](user-guide/04-packaging.md)
3. [MCP Reference](reference/MCP_REFERENCE.md)

### I Want AI Coding Assistance

For Cursor, Windsurf, Cline, Roo, Aider, Bolt, Kilo, Continue, Kimi Code:

1. [Your First Skill](getting-started/03-your-first-skill.md)
2. [Local Codebase Analysis](user-guide/02-scraping.md#local-codebase-analysis)
3. `skill-seekers install-agent output/my-skill --agent cursor`

---

## Contributing to Documentation

Found an issue? Want to improve docs?

1. Edit files in the `docs/` directory
2. Follow the existing structure
3. Submit a PR

See [Contributing Guide](../CONTRIBUTING.md) for details.

---

## External Links

- **Main Repository:** https://github.com/yusufkaraaslan/Skill_Seekers
- **Website:** https://skillseekersweb.com/
- **PyPI:** https://pypi.org/project/skill-seekers/
- **Issues:** https://github.com/yusufkaraaslan/Skill_Seekers/issues

---

## License

MIT License - see [LICENSE](../LICENSE) file.

---

*Happy skill building! 🚀*
