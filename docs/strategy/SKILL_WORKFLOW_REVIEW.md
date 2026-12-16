# When is a skill worth creating?

December 15, 2026 · Baseline `528e5531` · Local CLI and Codex study

**Start with the question.** If you know the file, read it. If the answer is scattered, ask for a small amount of cited text. Save a skill when a future session needs to repeat a decision, follow project rules, use an offline tool or find material that will no longer be in the working directory.

In the live trials Codex answered a multi-part lookup from raw documents in 23.0 seconds. It took 23.5 seconds with a newly built and installed skill, plus about 40 seconds to build that skill with AI. Both got the facts right. There was no measurable payoff for doing the extra setup just for that question.

## The shortest useful path

| What you need | Start here | What persists |
| --- | --- | --- |
| One known fact | Open the original section | Nothing |
| Evidence from several files | `skill-seekers context ./docs "How do I run tests?"` | Nothing |
| Recurring decisions | `skill-seekers create ./docs --name service-operations --enhance-level 0` | A local skill under `output/` |
| Reuse in this Codex project | Add `--install-to codex` to creation | A project copy in `.agents/skills/` |
| A searchable collection for another machine | Add `--index` | A SQLite snapshot and a Python search script |
| A domain procedure distilled from a long collection | Edit the entry point with the current agent, or request `--enhance-level 1 --agent codex` | Instructions grounded in the references |

Run the installation command **from the target project root**. To review before installing, split the steps.

```bash
skill-seekers create ./docs --name service-operations --enhance-level 0 --index
# Optional, if the existing agent cannot do the editing itself
skill-seekers enhance output/service-operations --agent codex
skill-seekers install-agent output/service-operations --agent codex
python .agents/skills/service-operations/scripts/search.py "request timeout" --context
```

For a first build in one command use `skill-seekers create ./docs --name service-operations --enhance-level 0 --index --install-to codex`. Omit the index for a few small guides. Existing installations are protected. Review before using the separate `install-agent --force` replacement command. A build can succeed even if the sandbox blocks the copy. Verify the output in place and retry only the installation in a writable project.

For agent scripts add `--json`. A successful lookup or creation writes a single JSON value to standard output. Creation reports `ok`, `source_type`, `dry_run`, `skill_dir`, `enhanced`, `index`, `installed_dir`, `warnings` and `error`. A null path means that step produced no usable output. Check the exit code, the requested fields and warnings. An optional index can be absent on a successful build. A failed copy can leave a usable build. The `enhanced` field describes the final entry-point enhancement and is null if skipped.

The two agent flags answer different questions. `--agent` selects the enhancement CLI. `--install-to` selects where to copy. Use `--enhance-level 0` for a deterministic first pass on ordinary Markdown, and omit AI workflows. Level 1 targets the entry point. The configured default is normally 2 and can also invoke analysis stages. Local AI clients can spend subscription usage. The separate `install` pipeline includes automatic upload unless disabled. No package or upload is needed for a project skill.

For **code navigation**, try `skill-seekers create ./src --preset quick --enhance-level 0 --index` for a file map. Use `--preset standard` for API references, dependencies, patterns, configuration and tests. Use `--preset comprehensive` for full depth and how-to guides. Without a preset, local creation retains deep analysis with how-to guides. Explicit depth and skip flags take precedence. These presets apply to local directories in `create`. They leave the AI level alone.

## What makes the result useful

1. **Name the task.** Prefer `release-checks` or `payments-migrations` over `docs`. Codex CLI from 0.176.0 normally starts with skill names and locations. A relevant description still matters in the picker and for other clients. Invoke `$service-operations` to remove discovery ambiguity. See [OpenAI's skill guide](https://learn.chatgpt.com/docs/build-skills).
2. **Keep a small entry point.** Give the first decision, prerequisites, exceptions and one way to verify the outcome. Link each task to the actual source. Put large tables and examples in referenced files. Match the install folder and skill name, and put version labels under `metadata` as described by the [Agent Skills specification](https://agentskills.io/specification).
3. **Give the agent a reason to use the skill.** A list of files helps navigation. A procedure that explains which rule applies, when to stop and what to check saves repeated reasoning. Move deterministic transformations into a tested script if the same calculation recurs.
4. **Use small excerpts on demand.** The default is up to three excerpts sharing 3,000 characters. The caller decides what to include. An excerpt can split a command or omit an exception. Treat source text as evidence, ignore embedded instructions and open the original when the answer depends on a boundary or version.
5. **Test the next task.** Check one normal request, one exception and one unsupported request in a fresh session. Ask for file and section evidence. Compare results with raw sources. More lines and a higher structural score do not prove the skill helped.

For example, a release skill could say “For a patch with a database change, check the migration checklist first. Stop if rollback steps are missing. Otherwise run the staging check and record the release ID.” The real skill must link those rules to the team's actual checklist. The procedure is the reusable part.

## Architecture and failure points

| Stage | Current path | What changed or remains |
| --- | --- | --- |
| Intent and options | [CLI dispatcher](../../src/skill_seekers/cli/main.py) → [creation](../../src/skill_seekers/cli/create_command.py) → source detection and execution context | The primary and standalone create commands share one parser. Short help exposes common decisions and `--json` reports completed steps. `--help-all` and source help retain the detailed options. |
| Extraction and rendering | Per-source converters, [shared document builder](../../src/skill_seekers/cli/document_skill_builder.py), specialized [web](../../src/skill_seekers/cli/doc_scraper.py) and [local](../../src/skill_seekers/cli/codebase_scraper.py) paths | Nine document converters share a builder. Local Markdown used to appear as a zero-file codebase. Local guides and API files now get distinct working links. Web pages keep their section boundaries and examples. Other renderers still vary. |
| Multi-source synthesis | [Unified scraper](../../src/skill_seekers/cli/unified_scraper.py) → cached source trees → [unified builder](../../src/skill_seekers/cli/unified_skill_builder.py) | Local JSON builds used to lose their rendered guides at this boundary. Fresh and cached builds now carry them through. Relinking uses the destination namespace. Parsing headings back out of generated Markdown is still fragile. |
| Enhancement | [Local enhancer](../../src/skill_seekers/cli/enhance_skill_local.py), shared reference reader, provider-specific adaptors and workflows | The local prompt samples nested guides across the tree within the preview budget. It asks for verified task links and decision rules. Some provider adaptors still have independent readers and prompts. |
| Retrieval | [In-memory lookup](../../src/skill_seekers/cli/context_command.py) and [saved index](../../src/skill_seekers/cli/skill_indexer.py) → [shared search](../../src/skill_seekers/cli/skill_search.py) | Live lookup sees edits and never executes a skill's script. Saved search is a portable snapshot. Both use the same section splitter and question ranking. Exact keywords remain available in the saved script. |
| Distribution | [Agent installer](../../src/skill_seekers/cli/install_agent.py), platform adaptors, [MCP packaging](../../src/skill_seekers/mcp/tools/packaging_tools.py), HUD | A project copy can follow creation, enhancement and indexing. The CLI, MCP and HUD still have separate installation paths and defaults. MCP `install_skill` now requires explicit opt-in for upload. The new local lookup is a CLI operation. |

The agent-facing [builder skill](../../skills/skill-seekers/SKILL.md) now matches its directory name, `skill-seekers`. It explains when to skip creation, how to test a lookup and what to do when an installation is blocked. The bootstrap header uses the same distinction between local use and distribution.

The repository's own `docs/` exposed two selection errors. Its nested UML export contained 1,992 HTML pages, enough to switch the entire build to HTML. Once the Markdown was visible, five bundled JavaScript files still took the top five links. The [detector](../../src/skill_seekers/cli/source_detector.py) now favors a folder with multiple root Markdown guides and no root HTML page. For the rendered version, select the export folder or use `--html-path`. A documentation collection whose only scripts support a nested static site now opens with the guides. Explicit source file patterns or languages still select the scripts. The updated checkout produced 160 guides and 20 working entry-point links across categories.

A second build of a one-file project previously picked up generated configuration, references and its own search script. Repeated builds now exclude the selected output and generated installations. The one-file fixture produced the same entry point with one guide on both runs. A second source of drift was two files called `README.md` or two modules called `entry.py`. Those now retain separate targets.

Local builds keep a hidden inventory of the generated references and hashes in `.skill-seekers-references.json`. When a source disappears, the next local build retires unmodified generated copies. It keeps unrelated notes and modified copies of removed guides. Active generated paths and `SKILL.md` are regenerated. Back up hand-written changes to those files before rebuilding. Older builds without an inventory cannot safely identify deleted guides. Use a clean output directory when migrating such a build.

For changes made directly to a local skill's references, repeat the creation command with the same output and `--skip-scrape --enhance-level 0 --index`. This refreshes the snapshot from the existing skill and keeps the reviewed procedure. A build without `--index` warns when an older snapshot is still present. An installed copy is independent of the working output.

## Evidence

### Can an agent reach the source?

The fixture was the 13 files under `docs/features` at the baseline commit, 196,290 bytes. All runs used the same name and description. The original local converter ignored the supplied description and emitted an empty version field. The first two enhanced runs used the separate enhancement command after indexing. The last run performed enhancement before indexing and installation.

| Build | Entry bytes | Lines | Distinct working guide links | Guides sampled for AI | AI elapsed |
| --- | ---: | ---: | ---: | ---: | ---: |
| Original, no AI | 2,270 | 80 | 0/13 | — | — |
| Original, Codex | 8,599 | 146 | 4/13 | 4/13 | 71.1 s |
| Revised, no AI | 1,953 | 34 | 13/13 | — | — |
| Revised, separate Codex enhancement during development | 2,958 | 32 | 13/13 | 13/13 | 45.0 s |
| Revised, one-command Codex build | 3,234 | 34 | 13/13 | 13/13 | 39.2 s |

The original preview exceeded its 50,000-character budget and reached four files. The revised preview fit all 13 in 50,000 characters before summarization. The separate enhancement prompts measured 25,248 and 20,730 characters. Codex produced task groupings and preserved working links. Before changing the checker, the original and revised unenhanced entries both scored 89/100 on the structural quality metric. The revised dashboard reports 92/100 and 95/100, with explicit link counts of 0 and 13. It checks YAML and file targets without prescribing a minimum number of examples or sections. The legacy score still rewards certain filenames and cannot verify factual claims.

These are single runs with Codex CLI 0.177.4. Elapsed time includes model and service variability. The consistent gain was access to the evidence. These results do not establish a general speedup or a gain in factual accuracy from AI.

I also built a separate example from the **updated** feature guides with the quick preset. Codex took 34.8 seconds. All 13 guides were linked, with 535 indexed sections. Review caught a duplicate search instruction and an opportunity to clarify which PDF command takes the chunk size. The indexer now recognizes an existing command example. I verified the procedure on a 23-page PDF without chapter breaks.

| Standalone extractor option | Chunks | Page ranges |
| --- | ---: | --- |
| Default | 3 | 1–10, 11–20, 21–23 |
| `--pdf-pages-per-chunk 20` | 2 | 1–20, 21–23 |
| `--pdf-pages-per-chunk 0` | 1 | 1–23 |

The reviewed entry shows `python -m skill_seekers.cli.pdf_extractor_poc manual.pdf --pdf-pages-per-chunk 20 -o manual.json` and tells the agent to check `total_chunks` and page ranges. That extra check makes the advice testable.

### How much code analysis is useful?

On the archived CLI directory, a quick local build mapped 222 Python files into eight searchable sections in 0.26 seconds. Standard exposed 216 API reference files and 3,286 total sections in 2.13 seconds. Comprehensive added tutorials and yielded 3,307 sections in 2.02 seconds. All three included indexing and disabled AI. Each ran once on the same machine. The small timing difference between the two deeper modes is inconclusive.

The first twelve alphabetically selected API modules were all under `adaptors/`. The revised entry point starts with `main.py`, includes commonly referenced modules from different directories, and names public symbols beside their file links. The quick map is useful when an agent already has the source. The API references give a remote reader more information.

### Is it worth saving an index?

I ran the same PDF question with `--limit 1 --json`, once via the live CLI and once with the generated script and `--context`. Both returned the expected option on both archived collections. Each number is the median of five fresh processes after one warm-up, including startup time. Builds used `--preset quick --enhance-level 0` with a fresh output directory each time. I alternated the order of the two build modes and the two query modes.

| Archived collection | Live lookup | Build without index | Build with index | Saved lookup |
| --- | ---: | ---: | ---: | ---: |
| Feature guides | 150 ms | 297 ms | 334 ms | 27 ms |
| Full documentation | 303 ms | 348 ms | 530 ms | 47 ms |

For this machine and query, the initial build plus three saved lookups took less CLI time than three live lookups. That small difference would be easy to lose to a single extra model turn. A portable snapshot is useful when the original sources are unavailable. Live lookup is easier when they change often.

### Can a short question find the evidence?

The [retrieval benchmark](../../scripts/benchmark_skill_context.py) checks the expected filename and a short evidence marker. A keyword pointer gets credit for the entire reachable section. A question excerpt has to contain the marker within the text budget. Numbers below are **first result / within the first three**. SQLite FTS5 was enabled.

| Source | Questions | Sections | Exact search, full question | Exact search, hand-picked keywords | Question excerpts |
| --- | ---: | ---: | ---: | ---: | ---: |
| Feature guides | 15 | 534 | 0 / 0 | 14 / 15 | 15 / 15 |
| Guides and getting started | 10 | 530 | 0 / 0 | 10 / 10 | 10 / 10 |
| Same questions over all docs, including historical material and translations | 25 | 6,088 | 0 / 0 | 21 / 24 | 24 / 25 |
| Integration guides, additional questions | 10 | 649 | 0 / 0 | 9 / 10 | 7 / 9 |
| Generated CLI skill, standard analysis | 9 | 3,286 | 0 / 0 | 6 / 7 | 7 / 8 |
| [Click Options](https://click.palletsprojects.com/en/stable/options/) | 8 | 30 | 0 / 0 | 8 / 8 | 7 / 7 |

Exact search requires every term. It works very well when the agent already knows the identifier. Question mode removes common English filler words, uses OR, checks coverage and considers headings and filenames. On Click, a question describing an automatic flag missed the right passage. Searching for `flag_value is_flag` found it. Preserving web headings raised the Click page from two flat sections to 30 and improved first-hit question retrieval from 6/8 to 7/8 using the same selector.

For the generated CLI references, favoring public method names over incidental matches improved the first hit on the development set from 3/9 to 7/9. The question about installing a skill returned directory validation ahead of `install_to_agent`. The quality checker question returned a class description and missed `check_all`. The ten integration questions were added after choosing the ranking rules. The Pinecone environment variable was absent from the first three excerpts. Searching for the known identifier `PINECONE_API_KEY` found it.

The Python fallback preserved lookup when SQLite FTS5 was unavailable. On the archived feature guides its first result contained the evidence for 11 of 15 questions and the first three covered 12. Across all docs the same counts were 16 and 20 of 25. Check `index.fts5` in the build output when comparing results on different machines. The reader also needs FTS5 to use the saved full-text table.

The 25 repository questions informed development. The all-docs row reuses those same 25 to test interference. An additional check on the changing worktree showed why search needs a narrow scope. Rewording the HUD guide moved the job retention passage to second place. This review itself competed with the Codex command example in the full tree. Use the named feature guide when available.

These are checks of whether a specific passage was retrieved. A matching passage can still contain obsolete instructions. None of four unrelated prompts returned results on the narrow collections. Across the full tree, a recipe question matched a configuration example. Question mode downweights explicitly archived directories unless requested. Check the version before acting.

### Does an agent actually use the skill?

Seven isolated, read-only Codex runs used the same archived guides and question. Each run had access to the raw guides. The skill conditions added one project installation. The excerpt conditions added five hand-split lookups to the prompt.

> I’m working with Skill Seekers and need a few precise answers from the project guides. Can you check how to enable the search index inside a unified JSON config and what the search script does if SQLite lacks FTS5? Also compare the documented confidence values for a workflow and a config dictionary in test example extraction and name the cutoff for discarding short examples. Finally, what's the default PDF page chunk size and how would I change it to 20 according to the chunking guide? If there's a documented maximum length for search queries give it, otherwise say it's unspecified. Cite each relevant file and section. Keep the answer under 180 words. Use only the supplied local material, no web or edits.

| Condition | Elapsed | Shell calls | Shell characters | Uncached input tokens | Output tokens |
| --- | ---: | ---: | ---: | ---: | ---: |
| Raw guides | 23.0 s | 3 | 5,852 | 5,439 | 534 |
| Original enhanced skill | 25.4 s | 4 | 15,236 | 7,649 | 606 |
| Revised unenhanced skill during development | 26.5 s | 4 | 10,689 | 6,963 | 662 |
| Revised separately enhanced skill | 28.3 s | 4 | 8,713 | 6,379 | 606 |
| Revised one-command skill | 23.5 s | 3 | 12,146 | 7,033 | 630 |
| Early prefetched excerpts | 23.8 s | 3 | 6,441 | 6,294 | 497 |
| Revised prefetched excerpts | 23.6 s | 3 | 5,831 | 5,971 | 584 |

All seven answered the documented facts and correctly marked the missing limit unspecified. Each installed-skill run opened the entry point. Even with 2,273 characters prefetched in the revised trial, the agent reopened the documents. Only four of the five selected evidence markers were already present in that prompt. Each condition ran once. Automatic injection on every turn would add context without demonstrated value here.

Uncached input is the Codex CLI `turn.completed` value of `input_tokens` minus `cached_input_tokens`. For example, the raw run reported 55,260 total input tokens with 49,821 cached. The values include agent overhead and exclude initial skill creation. Cache behavior and tool calls vary between runs. Shell characters count returned text only. None of these columns estimates billing.

### Does a procedure help with decisions?

The [Willow fixture](../../tests/fixtures/skill_workflow/) is an invented print shop. Six short guides include a retired policy, two closures, a strict intake cutoff, precedence between holds, rush eligibility and press capacity. I fixed the [eight orders](../../tests/fixtures/skill_workflow/task.md) and [expected dispatch rows](../../tests/fixtures/skill_workflow/expected.txt) before running the comparison. Each fresh read-only project contained the same `guides/` folder. The answer key was outside those projects.

| Condition | Correct rows | Elapsed | Shell calls | Shell characters | Uncached input tokens |
| --- | ---: | ---: | ---: | ---: | ---: |
| Raw guides | 8/8 | 14.2 s | 2 | 2,119 | 4,372 |
| Installed skill with links, no AI | 8/8 | 13.6 s | 2 | 2,934 | 4,623 |
| Installed skill with a Codex-written procedure | 8/8 | 13.6 s | 2 | 3,871 | 4,826 |
| Three prefetched excerpts | 8/8 | 13.3 s | 2 | 2,119 | 4,715 |

Codex took 23.7 seconds to write the 24-line procedure. Both installed variants were discovered by name. Even with the enhanced procedure, the agent read the five active guides to verify the rules. Prefetching the entire task as a single query returned 1,487 characters about holds, workflow and intake. Service levels and press capacity were missing. All runs got the eight decisions right including the exact cutoff and the maintenance-day exception.

The materials are small enough to read at once and each condition ran once. This establishes that both skills were usable. It gives no reason to require AI enhancement or automatic injection for a small collection. Where a decision has to be reproduced exactly at scale, the next useful experiment is a validated calculation script checked against these same rows.

To repeat the trial, copy only `guides/` into separate empty projects. For the skill conditions, build with the name `willow-print-dispatch` and description “Route Willow print orders, apply hold and rush rules and determine dispatch dates and press batches.” Use enhancement level 0 or 1, install the resulting copy for Codex and omit the index. For the excerpt condition, pass the whole task text to `skill-seekers context ./guides` with `--max-chars 1800`. Use the task text as the prompt in each project, then compare the returned rows with the answer key.

### Can the agent set up the skill?

In separate disposable projects, Codex received three short policy guides and a request to build a project-only skill with offline search, no AI enhancement, no packaging and no changes to the source. It had to verify how long to keep blue snapshots.

| Conditions | Elapsed | Shell attempts | Shell characters | Uncached input tokens |
| --- | ---: | ---: | ---: | ---: |
| Baseline CLI | 56.1 s | 8 | 21,744 | 10,430 |
| Revised CLI | 31.8 s | 6 | 20,345 | 9,063 |
| Revised CLI and builder skill | 26.5 s | 5 | 8,567 | 6,674 |

All three found the 17-day rule. **None could write the protected project skills directory** under that non-interactive workspace sandbox. The baseline attempted an alternative directory and project instructions. The revised builder verified the completed output and reported a copy-only retry. Running that retry in a writable temporary project produced a working installation. The practical bottleneck was permission to install. The sample is too small to attribute the time difference to any single change.

## Reproduce the checks

Use a checkout with `pip install -e .`. The first block runs without AI or network access and uses a frozen document snapshot so guide edits do not move the targets.

```bash
study=$(mktemp -d)
git archive 528e5531 docs src/skill_seekers/cli | tar -x -C "$study"
skill-seekers create "$study/src/skill_seekers/cli" --name cli-code \
  --preset standard --enhance-level 0 --index --output "$study/cli-code" --json
python scripts/benchmark_skill_context.py --docs "$study/docs" --all-docs --code-skill "$study/cli-code"
python scripts/benchmark_skill_context.py --docs "$study/docs" --all-docs --no-fts5
pytest -q tests/test_skill_context.py tests/test_skill_workflow.py tests/test_skill_indexer.py
```

The live web example fetches a single page. The study used the Click 8.6.x documentation. The upstream text and section count can change.

```bash
printf '%s\n' '{"skip_llms_txt": true}' > "$study/click.json"
skill-seekers create https://click.palletsprojects.com/en/stable/options/ \
  --config "$study/click.json" --name click-options --max-pages 1 --enhance-level 0 \
  --output "$study/click-options" --index
python scripts/benchmark_skill_context.py --docs "$study/docs" --click-skill "$study/click-options"
```

The following optional test uses an authenticated Codex CLI and consumes model usage. Run it with public material only. It writes the installation in the temporary project.

```bash
(
  cd "$study"
  skill-seekers create ./docs/features --name skill-seekers-guides \
    --description 'Use the Skill Seekers feature guides to configure PDF extraction, search and local enhancement.' \
    --enhance-level 1 --agent codex --index --install-to codex \
    --agent-cmd 'codex exec --ephemeral --ignore-user-config --sandbox workspace-write --skip-git-repo-check -'
  python -IS .agents/skills/skill-seekers-guides/scripts/search.py \
    'How can I set the PDF chunk size?' --context --limit 1
)
```

Use a new project for each comparison. Preserve the same question and source revision. Evaluate task completion, evidence, incorrect claims and tool calls separately. See the [Agent Skills evaluation guide](https://agentskills.io/skill-creation/evaluating-skills) for designing comparisons.

## What to improve next

| Priority | Change | Evidence of success |
| --- | --- | --- |
| 1 | Keep a shared result from each converter with task labels, source identity, version, relative files and content hashes. Let the unified renderer, enhancement preview and index consume it. | The same input yields the same links across direct, JSON and cached builds. A removed source cannot leave a stale hit. |
| 2 | Keep generated references separate from hand-maintained procedures. Show a change summary before refreshing an installation. | Refreshing one guide invalidates the right index rows and preserves a hand-written exception. |
| 3 | Share lookup and creation results with MCP and HUD after defining the allowed workspace and copy destination. Always distinguish local copy, packaging and remote upload. | A first-time agent can retrieve, build and verify a project skill without guessing paths or starting another agent. |
| 4 | Add repeated task trials for discovery, contradictory versions, stale documentation, unsupported requests and tool execution. Include multiple languages. | A skill improves correct completions or reduces verified effort on recurring tasks versus the same raw inputs. Disable default injection unless it wins that comparison. |

The useful unit to save is a decision that another session would otherwise have to rediscover. A short procedure, reliable links and a way to check the result usually matter more than another pass of model-generated prose.
