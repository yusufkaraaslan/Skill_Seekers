# Skill Seekers developer workspace

The local web UI (Seeker HUD) brings together the skills in your workspace, their sources, and the jobs that build them. The UI is in beta. Screens, `/api/*` routes, and state under `~/.skill-seekers/ui/` may change between minor releases.

## Launch the workspace

Install the published package with `python -m pip install "skill-seekers[ui]"`. Run `skill-seekers ui` from the folder where you want to manage skills. The release wheel includes the frontend for that version.

To try the redesign before the next release, run the following from the repository root with Python 3.10+ and Node.js 22.12+.

```bash
python -m pip install -e ".[ui]"
npm --prefix ui ci
npm --prefix ui run build
skill-seekers ui --no-browser
```

Open [the local workspace](http://127.0.0.1:8770). The launcher accepts loopback hosts only. Use `--root ./my-project` to select a different workspace and `--port 8771` if the default port is busy.

For frontend development, run `npm --prefix ui run dev` in a second terminal. Vite serves port 3000 and proxies `/api` to the local backend on port 8770. The production build lives in `src/skill_seekers/web/dist`.

## Start with a source

1. Paste a documentation URL, a GitHub repository such as `owner/repo`, or a local path into **Overview**. Choose **Continue** to review the build. You can also go directly to **Create skill**.
2. Check the detected type and suggested name. If the input is ambiguous, select its type. For example, choose **OpenAPI** for an API specification saved as JSON. Relative paths start at the workspace root shown in **Settings**.
3. Use **Add source** to merge multiple inputs. Build an existing config on its own. The summary shows the destination for `SKILL.md`.
4. New drafts have AI enhancement and packaging off. For a single local folder, **Advanced → Analysis preset** defaults to Standard. Other inputs show the options that apply to their converters. Add a search index, workflows, or package formats as needed. Selected workflows can use an AI agent independently of the enhancement level. Multiple sources use rule-based merging by default.
5. Choose **Build skill** to follow the job, inspect its log, and open the completed skill. To check the plan first, select **Preview only**. The preview records a job without fetching the sources, invoking an agent, or creating a skill, config, or package.

Overview and Create use the same draft in this browser tab. It survives a reload, a preview, or a rejected submission. A successfully queued build clears it. **View job JSON** shows the request, including the selected source types and flags. The server resolves automatic types and names on submission.

![Create skill with a detected GitHub repository, the output path, and optional build settings](../assets/workspace-create.png)

The [desktop overview](../assets/workspace-overview.png) and [mobile overview](../assets/workspace-mobile.png) show sample data. Open the navigation menu on small screens to reach the rest of the workspace.

## Find and edit a skill

Press **Ctrl+K** or **⌘K** to search skills and pages from anywhere. **Skills** has its own filters for project, origin, quality, and installed agents. Filters stay in the URL, so you can bookmark a filtered list. Select an agent on Overview to see the skills installed there.

Choose a skill name to see details, or open its menu and use **View SKILL.md** or **Edit** to go straight to the file. The editor loads the full document on demand. If another process changes the file first, saving fails and the draft stays open. Copy the draft before reloading to resolve a conflict. Plugin and manually installed skills are read-only in the workspace. You can still copy or package them.

**Settings** controls the default enhancement agent and directories for outputs and configs. An existing draft keeps its chosen agent. Relative directories resolve against the workspace root. Changing a directory updates the inventory and leaves existing files where they are.

## Install, organize, and recover

**Install to CLI** copies the complete skill folder to a detected CLI. **Package** exports through a platform adaptor. The available formats come from the installed backend. Existing destinations require explicit replacement. Installing a skill into its own location is a safe no-op. Skill IDs identify filesystem locations, so identical names from different directories remain separate entries.

The **Move** action organizes skills under a project in the workspace. It does not change CLI loading scope. Moving to global clears the project assignment. Removing a project preserves its files and clears its assignments.

Deleting a Seeker-owned skill archives its source under `~/.skill-seekers/ui/trash`, and removes only installation copies recorded as belonging to that source. Use **Archived skills → Restore** to recover the source. Reinstall CLI copies separately. Restore refuses to overwrite an existing destination.

Current installation destinations follow the documented user skill locations for [Codex](https://learn.chatgpt.com/docs/build-skills), [Cursor](https://cursor.com/docs/skills), [Windsurf](https://docs.devin.ai/desktop/cascade/skills), and [OpenCode](https://opencode.ai/docs/skills/). Shared compatibility directories may be visible to more than one CLI. Earlier HUD versions wrote some formats into rules/instructions/agent directories; existing files there are preserved. New installs use native skill folders.

## Jobs, configs, and marketplaces

**Jobs** retains the latest 100 finished jobs plus active jobs. Open a job from Overview or the Jobs list to see timestamps, the worker log, output paths, and file downloads. **Activity** includes operations such as moves and installs. You can cancel an active job or retry a finished one.

Package jobs always write to `output/_packages/<target>/`, one directory per format, and a repeat run of the same skill keeps both archives. Multi-source creates write a stable `configs/<name>-unified.json` that later runs overwrite. Interrupted jobs become failed after restart. Retry repeats the saved specification and may require resolving a destination conflict first.

**Projects** scans local directories for frameworks. **Configs** lists both workspace configs and fetched source caches. **Workflows** lets you search presets, inspect their YAML, and add them to the current draft with **Use in Create**. **Marketplace** reads cached data. **Sync all** refreshes that data through background jobs. Installing a marketplace item first copies it into the workspace. Choose any additional CLI destinations explicitly. Rename or archive a conflicting workspace skill before installing.

**Environment** contains Doctor, servers, agents, and the MCP tool catalog with connection instructions. The old `/mcp` URL redirects here.

## Bookmarkable pages

| Page | URL |
| --- | --- |
| Skill | `/skills/<id>` |
| Skill file or editor | `/skills/<id>?action=view` or `/skills/<id>?action=edit` |
| Job | `/jobs/<id>` |
| Config | `/configs/<id>` |
| Workflow | `/workflows/<name>` |
| Code analysis | `/analyze` |
| Environment | `/environment` |

## Job types

`create`, `scan`, `package`, `enhance`, `port`, `fetch`, `publish`, `estimate`, `market-sync`, `install`, `upload`, `translate`, `update`, `quality`, `analyze`, `split`, `push`, `submit`, `sync-check`, `generate-config`, `install-agent`, `server`. Servers started from Environment run as jobs. Stopping a server cancels its job.

## Contributor checks

```bash
pytest tests/test_web*.py -q
npm --prefix ui run lint
npm --prefix ui run build
cd ui
npx playwright install chromium
npm test
```

Browser tests use fixture API responses and temporary browser state. Backend regressions use isolated homes/workspaces and include real subprocess packaging, cancellation, and concurrent persistence. CI gates frontend lint, build, and browser tests. Live remote services and account credentials require separate integration testing.
