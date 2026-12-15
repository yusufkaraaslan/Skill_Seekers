// ── Workspace · domain model + static metadata ─────────────────────────────
// Dynamic data (skills, jobs, projects, marketplaces, …) is fetched from the
// Skill Seekers backend (see lib/api.ts + lib/store.tsx). This module keeps
// the shared types and static lookup tables only.

// ── Navigation ──────────────────────────────────────────────────────────────
// One id per sidebar entry (App's NAV table is typed against this). Detail
// screens are not views of their own: /skills/:id and /configs/:id render
// under the 'skills' and 'library' views with a detail id.
export type View =
  | 'overview'
  | 'projects'
  | 'skills'
  | 'create'
  | 'marketplace'
  | 'library'
  | 'workflows'
  | 'analyze'
  | 'environment'
  | 'jobs'
  | 'settings';

export type CliId =
  | 'claude'
  | 'kimi'
  | 'cursor'
  | 'windsurf'
  | 'gemini'
  | 'codex'
  | 'opencode';

// All CLIs the HUD knows how to install/port skills to.
export const ALL_CLI_IDS: CliId[] = ['claude', 'kimi', 'cursor', 'windsurf', 'gemini', 'codex', 'opencode'];

export interface Cli {
  id: CliId;
  name: string;
  short: string;
  color: string; // hsl string
  version: string;
  globalPath: string;
  detected: boolean;
  skillCount: number;
}

// Mutable — populated by the store from /api/overview (falls back to static
// defaults until the first fetch resolves).
export const CLIS: Cli[] = [
  { id: 'claude',   name: 'Claude Code', short: 'CLA', color: '24 85% 60%',  version: '—', globalPath: '~/.claude/skills',              detected: false, skillCount: 0 },
  { id: 'kimi',     name: 'Kimi CLI',    short: 'KIM', color: '258 90% 66%', version: '—', globalPath: '~/.kimi/skills',                detected: false, skillCount: 0 },
  { id: 'cursor',   name: 'Cursor',      short: 'CUR', color: '199 89% 55%', version: '—', globalPath: '~/.cursor/skills',              detected: false, skillCount: 0 },
  { id: 'windsurf', name: 'Windsurf',    short: 'WIN', color: '172 70% 45%', version: '—', globalPath: '~/.codeium/windsurf/skills',   detected: false, skillCount: 0 },
  { id: 'gemini',   name: 'Gemini CLI',  short: 'GEM', color: '217 89% 61%', version: '—', globalPath: '~/.gemini/skills',              detected: false, skillCount: 0 },
  { id: 'codex',    name: 'Codex CLI',   short: 'CDX', color: '152 60% 42%', version: '—', globalPath: '~/.agents/skills',              detected: false, skillCount: 0 },
  { id: 'opencode', name: 'OpenCode',    short: 'OPC', color: '330 70% 60%', version: '—', globalPath: '~/.config/opencode/skills',     detected: false, skillCount: 0 },
];

export function setClis(clis: Cli[]): void {
  CLIS.splice(0, CLIS.length, ...clis);
}

export const cliById = (id: CliId): Cli =>
  CLIS.find((c) => c.id === id) ?? {
    id, name: id, short: id.slice(0, 3).toUpperCase(), color: '217 12% 52%',
    version: '—', globalPath: '', detected: false, skillCount: 0,
  };

// ── Skills ──────────────────────────────────────────────────────────────────

export type Scope = 'global' | 'project';

// Who owns a skill: built by Skill Seekers, shipped inside a Claude Code
// plugin, or hand-installed. Only seeker-origin skills are mutable in the HUD.
export type SkillOrigin = 'seeker' | 'plugin' | 'manual';

export const ORIGIN_META: Record<SkillOrigin, { label: string; color: string }> = {
  seeker: { label: 'seeker', color: '187 92% 50%' },
  plugin: { label: 'plugin', color: '258 90% 66%' },
  manual: { label: 'manual', color: '217 12% 55%' },
};

export interface SkillFile {
  path: string;
  size: string;
}

export interface Skill {
  id: string;
  name: string;
  description: string;
  scope: Scope;
  projectId?: string;
  installs: CliId[];           // which CLIs currently have this skill
  source: string;              // where it was built from
  sourceType: SourceType;
  version: string;
  sizeKb: number;
  updatedAt: string;
  modifiedAt?: number;
  quality: number;             // 0–100 heuristic score
  tags: string[];
  files?: SkillFile[];
  revision?: string;
  contentTruncated?: boolean;
  editable?: boolean;
  installations?: { cli: CliId; path: string; owned: string }[];
  content?: string;             // SKILL.md body
  dir?: string;                // absolute path on disk (from backend)
  origin: SkillOrigin;
  pluginName?: string | null;  // set when origin === 'plugin' and the path was parseable
}

export type SourceType =
  | 'docs' | 'github' | 'local' | 'pdf' | 'video'
  | 'notebook' | 'wiki' | 'openapi' | 'chat'
  | 'docx' | 'epub' | 'pptx' | 'asciidoc' | 'html'
  | 'rss' | 'manpage' | 'confluence' | 'notion' | 'config';

export const SOURCE_META: Record<SourceType, { label: string }> = {
  docs:       { label: 'Docs site' },
  github:     { label: 'GitHub repo' },
  local:      { label: 'Local code' },
  pdf:        { label: 'PDF' },
  video:      { label: 'Video' },
  notebook:   { label: 'Notebook' },
  wiki:       { label: 'Wiki' },
  openapi:    { label: 'OpenAPI' },
  chat:       { label: 'Chat export' },
  docx:       { label: 'Word' },
  epub:       { label: 'EPUB' },
  pptx:       { label: 'PowerPoint' },
  asciidoc:   { label: 'AsciiDoc' },
  html:       { label: 'HTML files' },
  rss:        { label: 'RSS / Atom' },
  manpage:    { label: 'Man page' },
  confluence: { label: 'Confluence' },
  notion:     { label: 'Notion' },
  config:     { label: 'Config JSON' },
};

// ── Projects ────────────────────────────────────────────────────────────────

export interface Project {
  id: string;
  name: string;
  path: string;
  frameworks: { name: string; version: string }[];
  lastScan: string;
  status: 'clean' | 'stale' | 'scanning' | 'new-configs' | 'new' | 'failed';
  error?: string;
  configsFound: number;
}

// ── Jobs ────────────────────────────────────────────────────────────────────

// Every `type` the backend hands to submit_job (web/app.py + web/routes/*).
export type JobType =
  | 'create' | 'scan' | 'package' | 'enhance' | 'port' | 'fetch' | 'publish' | 'install' | 'market-sync'
  | 'upload' | 'translate' | 'update' | 'quality' | 'analyze'
  | 'estimate' | 'split' | 'push' | 'submit' | 'sync-check' | 'generate-config'
  | 'server' | 'install-agent';
export type JobStatus = 'queued' | 'running' | 'done' | 'failed' | 'cancelling' | 'cancelled';

export interface Job {
  id: string;
  type: JobType;
  label: string;
  detail: string;
  progress: number; // 0–100
  status: JobStatus;
  startedAt: string;
  log: string[];
  error?: string;
  artifacts?: string[];
  downloadableArtifacts?: number[];
  meta?: { skillId?: string; preview?: boolean };
}

export const isActiveJob = (job: Job) => ['queued', 'running', 'cancelling'].includes(job.status);

export const skillPath = (id: string, action?: 'view' | 'edit' | 'export' | 'installs' | 'enhance') =>
  '/skills/' + encodeURIComponent(id) + (action ? '?action=' + action : '');

export function jobLabel(job: Job, skills: Skill[]) {
  // Older jobs sometimes used the filesystem ID in place of a skill name.
  const id = job.label.split(' ')[0];
  const skill = id.startsWith('sk-') && skills.find(s => s.id === id);
  return skill ? skill.name + job.label.slice(id.length) : job.label;
}

export function jobSkill(job: Job, skills: Skill[]) {
  if (job.meta?.preview) return;
  return skills.find(s => s.id === job.meta?.skillId || (s.dir && job.artifacts?.includes(s.dir)));
}

// ── Activity feed ───────────────────────────────────────────────────────────

export interface Activity {
  id: string;
  time: string;
  icon: 'scan' | 'create' | 'move' | 'port' | 'delete' | 'package' | 'enhance';
  text: string;
}

// ── Export targets (for the port/package UI) ────────────────────────────────

export const EXPORT_TARGETS = [
  { id: 'claude',     label: 'Claude Skill (.zip)',     group: 'skill' },
  { id: 'gemini',     label: 'Gemini Skill (.tar.gz)',  group: 'skill' },
  { id: 'openai',     label: 'OpenAI GPT (.zip)',       group: 'skill' },
  { id: 'kimi',       label: 'Kimi Skill (.zip)',       group: 'skill' },
  { id: 'langchain',  label: 'LangChain Documents',     group: 'rag' },
  { id: 'llama-index',label: 'LlamaIndex TextNodes',    group: 'rag' },
  { id: 'pinecone',   label: 'Pinecone Markdown',       group: 'rag' },
  { id: 'chroma',     label: 'ChromaDB',                group: 'vector' },
  { id: 'qdrant',     label: 'Qdrant',                  group: 'vector' },
  { id: 'markdown',   label: 'Markdown',                group: 'skill' },
  { id: 'haystack',   label: 'Haystack',                group: 'rag' },
  { id: 'weaviate',   label: 'Weaviate',                group: 'vector' },
  { id: 'faiss',      label: 'FAISS',                   group: 'vector' },
  { id: 'minimax',    label: 'MiniMax',                 group: 'skill' },
  { id: 'opencode',   label: 'OpenCode',                group: 'skill' },
  { id: 'deepseek',   label: 'DeepSeek',                group: 'skill' },
  { id: 'qwen',       label: 'Qwen',                    group: 'skill' },
  { id: 'openrouter', label: 'OpenRouter',              group: 'skill' },
  { id: 'requesty',   label: 'Requesty',                group: 'skill' },
  { id: 'together',   label: 'Together AI',             group: 'skill' },
  { id: 'fireworks',  label: 'Fireworks AI',            group: 'skill' },
  { id: 'ibm-bob',    label: 'IBM Bob',                 group: 'skill' },
  { id: 'atlas',      label: 'Atlas',                   group: 'skill' },
] as const;

export const targetLabel = (id: string) => EXPORT_TARGETS.find(t => t.id === id)?.label ?? id;

export const fmtSize = (kb: number) =>
  kb >= 1024 ? `${(kb / 1024).toFixed(1)} MB` : `${kb} KB`;

export const newestSkillFirst = (a: Skill, b: Skill) =>
  a.modifiedAt && b.modifiedAt ? b.modifiedAt - a.modifiedAt : b.updatedAt.localeCompare(a.updatedAt);

// Client-side paging page sizes, shared by every paginated list in the HUD.
export const PAGE_SIZES = [25, 50, 100] as const;

export const qualityColor = (q: number) =>
  q >= 85 ? '165 63% 61%' : q >= 70 ? '187 70% 65%' : '37 95% 68%';

// One predicate for both the top-bar search and the Skills grid filter.
export function matchesSkillQuery(s: Skill, query: string): boolean {
  const q = query.trim().toLowerCase();
  if (!q) return true;
  return (
    s.name.toLowerCase().includes(q) ||
    s.description.toLowerCase().includes(q) ||
    s.tags.some((t) => t.toLowerCase().includes(q)) ||
    (s.pluginName ?? '').toLowerCase().includes(q)
  );
}

// ── Marketplace ─────────────────────────────────────────────────────────────

export interface Marketplace {
  id: string;
  name: string;
  repo: string;
  type: 'official' | 'community' | 'private';
  skills: number;
  lastSync: string;
  connected: boolean;
  error?: string;
}

export interface MarketSkill {
  id: string;
  name: string;
  author: string;
  desc: string;
  market: string; // marketplace id
  installs: number;
  stars: number;
  updated: string;
  tags: string[];
  installed: boolean;
  path: string;   // absolute path inside the marketplace cache (backend)
  kind: 'skill' | 'config';
}

// ── Config library + remote sources ─────────────────────────────────────────

export interface ConfigSource {
  id: string;
  name: string;
  repo: string;
  kind: 'official' | 'custom';
  branch: string;
  configs: number;
  lastFetch: string;
  autoSync: boolean;
  connected?: boolean;
}

export interface ConfigEntry {
  id: string;
  name: string;
  framework: string;
  origin: 'preset' | 'scanned' | 'custom' | 'synced';
  source: string; // config source id or 'local' or 'official'
  version: string;
  pages: number;
  usedIn: string[]; // skill names built from it
  status: 'ready' | 'update-available' | 'building';
  path?: string;    // absolute path (backend)
  description?: string;
  sources?: string; // source types inside a unified config
  remote?: boolean; // lives only in the remote registry until fetched
  fetched?: boolean;
  category?: string;
}

// ── MCP tools ───────────────────────────────────────────────────────────────

export interface McpTool {
  name: string;
  desc: string;
  category: 'Core' | 'Extended' | 'Config Sources' | 'Splitting' | 'Publishing' | 'Marketplace' | 'Vector DB' | 'Workflows';
  nl: string; // natural-language trigger example
}

export const MCP_CATEGORY_COLOR: Record<McpTool['category'], string> = {
  'Core':           '187 92% 50%',
  'Extended':       '199 89% 55%',
  'Config Sources': '258 90% 66%',
  'Splitting':      '45 93% 55%',
  'Publishing':     '152 60% 45%',
  'Marketplace':    '330 70% 60%',
  'Vector DB':      '24 85% 60%',
  'Workflows':      '172 70% 45%',
};

// ── Enhancement workflows ───────────────────────────────────────────────────

export interface Workflow {
  id: string;
  desc: string;
}
