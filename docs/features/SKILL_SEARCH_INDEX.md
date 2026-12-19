# Skill search index

Use a direct link when you know the guide. Use a question to find the right section across files. Save an index when a large reference collection will travel with a skill or be queried often.

## Ask once without building a skill

```bash
skill-seekers context ./docs "How do I run tests?"
skill-seekers context ./README.md "Where are packages saved?" --max-chars 1200
skill-seekers context output/project-guides "How do I refresh the cache?" --limit 2 --json
```

Pass a local Markdown file, a directory, or a skill. The command reads the selected files into an in-memory SQLite index for this invocation. It sees edits immediately. It does not call AI, execute a skill's scripts, open an existing database, crawl a URL or save a cache.

For a skill directory with `SKILL.md`, lookup searches its `references/` tree and falls back to the entry point if there are no Markdown references. Pass the path to `SKILL.md` directly to search the instructions. Directory scans include `.md`, `.markdown`, `.mdown` and `.mkd` files. They skip hidden paths, common dependency and build directories, and symlinks encountered during the walk. Ignore rules come from the selected tree's root `.gitignore`. Point at a narrow folder when the project contains several versions or languages.

Results are excerpts from the source. Check the surrounding section before applying an incomplete command or relying on a default. A missing match does not establish that a feature is unsupported.

## Enable it

To ship the optional index with a skill, use `--index` on creation.

```bash
skill-seekers create ./docs --name project-guides --enhance-level 0 --index
```

For a unified configuration, set the top-level index key.

```json
{
  "name": "project-guides",
  "description": "Consult project operations, delivery and onboarding guides.",
  "index": true,
  "sources": [{"type": "local", "path": "./docs"}]
}
```

The option is off by default. Add `--json` to the create command for a result with the index path, section count, FTS5 availability and any warnings. An explicit `--output` overrides a configured output directory.

## Generated files

Inside the skill, `scripts/index.db` contains the rendered Markdown and section metadata. The standalone `scripts/search.py` needs only Python's standard library. `SKILL.md` includes a short lookup instruction. Run scripts only from builds you trust. For an unfamiliar skill use `skill-seekers context` on the files.

## Query a skill

Run these commands from the directory containing the generated `SKILL.md`.

```bash
python scripts/search.py "How do I configure a request timeout?" --context
python scripts/search.py "How do I refresh the cache?" --context --limit 2 --max-chars 1800 --json
python scripts/search.py "connect signal" --limit 5
python scripts/search.py "timeout" --category network
```

| Mode | Good for | Result |
| --- | --- | --- |
| `--context` | Questions or approximate terms | Up to three excerpts with file and heading citations |
| Default | Short, known identifiers | Up to five ranked pointers with snippets and scores |

Question mode combines terms with OR, removes common English filler words and considers longer prefixes. It uses word matches and the filename to prefer relevant sections. Historical folders such as `archive/` and `legacy/` get a lower rank unless the question asks for them. Search is lexical, so a paraphrase with different terminology can miss. Try the exact option, module or function name next. Default search requires all query terms. The optional `--category` filter is the exact directory relative to `references/`, such as `documentation/guides`. Files at the root are in `general`.

Both forms of context lookup default to 3,000 characters across the plain text output, including citations and separators. `--limit` caps the number of results. An oversized section is marked as an excerpt. The selector favors complete lines and keeps a matching fenced code block together when it fits. A long line or larger block can be cut.

JSON returns `file`, `heading`, `anchor`, `content` and `truncated` for each match. The JSON envelope and metadata are outside the text budget. Empty results are `[]` with exit status 0. Bad paths and invalid limits on the CLI return status 2.

## Index contents and freshness

The indexer splits Markdown at headings and ignores heading-like lines inside fenced code. A note or introduction without a heading has an empty anchor. Table-of-contents files named `index.md` are skipped except in copied project documentation and API references where the filename can identify a real guide. Anchors approximate GitHub-style rendering. The index stores the file, heading, anchor, category, kind, code languages and source text. Compare rows instead of database bytes across SQLite versions.

The saved script searches a snapshot. Rebuild with `--index` after source changes, or query live Markdown with `skill-seekers context`. A build without `--index` leaves an existing snapshot in place and warns that it could be stale.

If you edited the **generated references** of a local build and want to keep those edits, use the original local source and output location with `--skip-scrape`. This reads the existing build and can add the search instructions to `SKILL.md`. It leaves the source analysis and the rest of the entry point alone.

```bash
skill-seekers create ./docs --name project-guides --skip-scrape --enhance-level 0 --index --json
```

If no content is indexable, creation logs a warning and skips the search tool. A failed optional index build leaves the generated Markdown available. Check the JSON `index` and `warnings` fields before installing a copy. Project installations are independent copies.

## Compatibility

The indexer prefers SQLite FTS5 with BM25 ranking. When FTS5 is unavailable on the builder or reader, exact search matches literally in Python with case folding, treats `_` as a literal and ranks by occurrence count. Question mode uses word coverage and heading matches in the fallback. Vector database exports keep their existing retrieval paths.
