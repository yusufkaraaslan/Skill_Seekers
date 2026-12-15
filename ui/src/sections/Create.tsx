import { useState } from 'react';
import type { ReactNode } from 'react';
import {
  ArrowRight, Braces, Check, ChevronRight, FileCode, FolderOpen, Loader2, Package,
  Plus, SlidersHorizontal, Sparkles, Workflow as WorkflowIcon, X,
} from 'lucide-react';
import { Panel, SectionHeader } from '@/components/hud';
import { SelectedItems, TargetPicker } from '@/components/target-picker';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Checkbox } from '@/components/ui/checkbox';
import { useDraft } from '@/hooks/use-draft';
import { draftPrefix, sourceExamples, useSources, useSuggestions } from '@/hooks/use-sources';
import type { SourceChoice } from '@/hooks/use-sources';
import { targetLabel, SOURCE_META } from '@/lib/data';
import type { SourceType, Workflow } from '@/lib/data';
import type { CreateSpec, SettingsPayload } from '@/lib/api';
import { useStore } from '@/lib/store';

const analysisSkips = {
  '--skip-api-reference': 'API reference',
  '--skip-dependency-graph': 'Dependency graph',
  '--skip-patterns': 'Design patterns',
  '--skip-test-examples': 'Test examples',
  '--skip-how-to-guides': 'How-to guides',
  '--skip-docs': 'Documentation',
};

const levels = ['Off', 'SKILL.md only', 'Include architecture and config', 'Full enhancement'];

function OptionGroup({ title, icon: Icon, value, children }: {
  title: string; icon: typeof Package; value: string; children: ReactNode;
}) {
  return <details>
    <summary className="details-toggle flex items-center gap-3 px-4 py-4 hover:bg-muted sm:px-5">
      <Icon className="size-[17px] shrink-0 text-muted-foreground" />
      <span className="shrink-0 font-medium">{title}</span>
      <span className="ml-auto truncate text-[13px] text-muted-foreground">{value}</span>
      <ChevronRight className="caret size-4 shrink-0 text-muted-foreground" />
    </summary>
    <div className="space-y-4 px-4 pb-5 pt-1 sm:px-5">{children}</div>
  </details>;
}

function Choice({ checked, onChange, children }: {
  checked: boolean; onChange: (checked: boolean) => void; children: ReactNode;
}) {
  return <label className="choice -mx-2.5">
    <Checkbox checked={checked} onCheckedChange={v => onChange(v === true)} />
    {children}
  </label>;
}

function NumberField({ label, min, max, value, onChange, step = 1, placeholder }: {
  label: string; min: number; max?: number; step?: number | 'any'; value: string;
  onChange: (v: string) => void; placeholder?: string;
}) {
  return <label className="field-label">{label}
    <Input type="number" min={min} max={max} step={step} value={value} className="mt-1.5 bg-background"
      onChange={e => onChange(e.target.value)} placeholder={placeholder} />
  </label>;
}

function WorkflowPicker({ presets, selected, onChange }: {
  presets: Workflow[]; selected: string[]; onChange: (next: string[]) => void;
}) {
  const [query, setQuery] = useState('');
  const results = presets.filter(w => (w.id + ' ' + w.desc).toLowerCase().includes(query.toLowerCase().trim()));
  return <>
    <p className="text-[13px] text-muted-foreground">Workflows run in selection order and may use an AI agent even when standard enhancement is off.</p>
    <SelectedItems selected={selected} onChange={onChange} />
    <Input type="search" aria-label="Find a workflow" placeholder="Find a workflow" className="bg-background"
      value={query} onChange={e => setQuery(e.target.value)} onKeyDown={e => { if (e.key === 'Enter') e.preventDefault(); }} />
    <div className="max-h-60 overflow-y-auto">
      {results.map(w => <label className="choice" key={w.id}>
        <Checkbox checked={selected.includes(w.id)}
          onCheckedChange={v => onChange(v ? [...selected, w.id] : selected.filter(id => id !== w.id))} />
        <span className="min-w-0 break-words"><span className="font-medium">{w.id}</span>
          {w.desc && <span className="mt-0.5 block text-muted-foreground">{w.desc}</span>}
        </span>
      </label>)}
      {!results.length && <p className="text-sm text-muted-foreground">No workflows found</p>}
    </div>
  </>;
}

export default function Create({ workflows: presets, onLaunch, settings }: {
  workflows: Workflow[]; onLaunch: (spec: CreateSpec) => Promise<boolean>; settings: SettingsPayload;
}) {
  const { pending, skills } = useStore();
  const draftKey = draftPrefix(settings.root);
  const { entries, add, update, remove } = useSources(settings.root);
  const suggestions = useSuggestions(entries);
  const [name, setName] = useDraft(draftKey + 'name', '');
  const [desc, setDesc] = useDraft(draftKey + 'desc', '');
  const [enhanceLevel, setEnhanceLevel] = useDraft(draftKey + 'enhanceLevel', 0);
  const agents = settings.capabilities.agents.filter(a => a !== 'custom');
  const preferred = String(settings.defaults.default_agent ?? 'claude');
  const [agent, setAgent] = useDraft(draftKey + 'agent', agents.includes(preferred) ? preferred : agents[0] ?? '');
  const [preset, setPreset] = useDraft(draftKey + 'preset', 'standard');
  const [workflows, setWorkflows] = useDraft<string[]>(draftKey + 'workflows', []);
  const [maxPages, setMaxPages] = useDraft(draftKey + 'maxPages', '');
  const [rateLimit, setRateLimit] = useDraft(draftKey + 'rateLimit', '0.5');
  const [workers, setWorkers] = useDraft(draftKey + 'workers', '1');
  const [asyncMode, setAsyncMode] = useDraft(draftKey + 'asyncMode', false);
  const [chunkForRag, setChunkForRag] = useDraft(draftKey + 'chunkForRag', false);
  const [chunkTokens, setChunkTokens] = useDraft(draftKey + 'chunkTokens', '512');
  const [chunkOverlap, setChunkOverlap] = useDraft(draftKey + 'chunkOverlap', '50');
  const [mergeMode, setMergeMode] = useDraft(draftKey + 'mergeMode', 'rule-based');
  const [skipCodebase, setSkipCodebase] = useDraft(draftKey + 'skipCodebase', false);
  const [dryRun, setDryRun] = useDraft(draftKey + 'dryRun', false);
  const [fresh, setFresh] = useDraft(draftKey + 'fresh', false);
  const [resume, setResume] = useDraft(draftKey + 'resume', false);
  const [targets, setTargets] = useDraft<string[]>(draftKey + 'targets', []);
  const [localSkips, setLocalSkips] = useDraft<string[]>(draftKey + 'localSkips', []);
  const [index, setIndex] = useDraft(draftKey + 'index', false);

  const multi = entries.length > 1;
  const types = suggestions.map(s => s.type);
  const hasWeb = types.some(t => t === 'docs' || t === 'wiki');
  const local = !multi && types.includes('local');
  const needsAgent = enhanceLevel > 0 || workflows.length > 0;
  const outputName = (name.trim() || suggestions[0].name || '').replace(/[^a-zA-Z0-9_-]+/g, '-').replace(/^-+|-+$/g, '').toLowerCase();
  const exists = skills.some(s => s.origin === 'seeker' && s.dir?.split(/[/\\]/).pop() === outputName);
  const issue = !outputName && (name.trim() || suggestions[0].name === '') ? 'Enter a skill name using letters, digits, or underscores.'
    : multi && types.includes('config') ? 'Build a config on its own or combine individual sources.'
    : needsAgent && !agents.includes(agent) ? 'Select an available agent under AI enhancement.'
    : targets.length && chunkForRag && Number(chunkOverlap || 50) >= Number(chunkTokens || 512) ? 'Chunk overlap must be smaller than chunk size.'
    : targets.some(t => !settings.capabilities.targets.includes(t)) ? 'Remove unavailable package formats.'
    : fresh && resume && hasWeb && !multi ? 'Choose either a fresh build or resume.'
    : '';
  const disabled = pending || !!issue || entries.some(e => !e.input.trim()) || suggestions.some(s => s.error || s.checking);
  const spec: CreateSpec = {
    entries: entries.map(e => ({ type: e.type, input: e.input.trim() })),
    name: name.trim(), description: desc.trim(), targets,
    flags: {
      enhance_level: enhanceLevel, workflows, index, dry_run: dryRun,
      ...(agent && agents.includes(agent) && { agent }),
      ...(hasWeb && { max_pages: maxPages, rate_limit: rateLimit }),
      ...(hasWeb && !multi && { workers, async_mode: asyncMode, fresh, resume }),
      ...(local && { preset, local_skips: localSkips }),
      ...((multi || types.includes('config')) && { merge_mode: mergeMode, skip_codebase: skipCodebase }),
      ...(targets.length > 0 && chunkForRag && { chunk_for_rag: true, chunk_tokens: chunkTokens, chunk_overlap: chunkOverlap }),
    },
  };
  const outputFolder = String(settings.defaults.output_dir || 'output').replace(/\/$/, '');
  const submit = async () => {
    if (disabled) return;
    if (await onLaunch(spec) && !dryRun) {
      try {
        for (const key of Object.keys(sessionStorage)) {
          if (key.startsWith(draftKey) && !key.slice(draftKey.length).includes('.')) sessionStorage.removeItem(key);
        }
      } catch { /* Storage is optional. */ }
    }
  };

  return (
    <form className="space-y-6" onSubmit={e => { e.preventDefault(); void submit(); }}>
      <SectionHeader title="Create skill" sub="Drafts stay in this tab until you start a build." />
      <div className="grid items-start gap-5 lg:grid-cols-[minmax(0,1fr)_minmax(270px,30%)]">
        <Panel className="space-y-5 p-4 sm:p-5">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <h2 className="panel-heading">{multi ? 'Sources' : 'Source'}</h2>
            <button type="button" className="text-action" onClick={add}><Plus size={16} />Add source</button>
          </div>
          {entries.map((entry, i) => {
            const suggestion = suggestions[i];
            const label = entry.type === 'auto' ? 'Auto' : SOURCE_META[entry.type].label;
            return <div key={entry.id} className="space-y-2">
              <div className="flex flex-wrap items-center gap-2 sm:flex-nowrap">
                <Input className="order-first h-10 w-full bg-background sm:order-none sm:flex-1" aria-label={label + ' source ' + (i + 1)}
                  placeholder={sourceExamples[entry.type]} autoComplete="off" spellCheck={false} required value={entry.input}
                  aria-invalid={!!suggestion.error} onChange={e => update(entry.id, { input: e.target.value })} />
                <select aria-label={'Source type ' + (i + 1)} className="field-select h-10 flex-1 sm:w-36 sm:flex-none"
                  value={entry.type} onChange={e => update(entry.id, { type: e.target.value as SourceChoice })}>
                  <option value="auto">Auto-detect</option>
                  {(Object.keys(SOURCE_META) as SourceType[]).map(t => <option key={t} value={t}>{SOURCE_META[t].label}</option>)}
                </select>
                {multi && <button type="button" className="icon-button" aria-label={'Remove source ' + (i + 1)} onClick={() => remove(entry.id)}><X size={16} /></button>}
              </div>
              <div aria-live="polite" className="text-[13px] text-muted-foreground">
                {suggestion.error ? <span className="text-destructive">{suggestion.error}</span>
                  : suggestion.checking ? 'Checking source…'
                  : entry.type === 'auto' && suggestion.type
                    ? <span className="flex items-center gap-1.5 text-emerald-300"><Check size={14} />Detected {SOURCE_META[suggestion.type]?.label}</span>
                    : i === 0 && <span className="flex items-center gap-1.5"><FolderOpen size={14} className="shrink-0" /><span className="truncate" title={settings.root}>Relative paths start in {settings.root}</span></span>}
              </div>
            </div>;
          })}
          {multi && <p className="text-[13px] text-muted-foreground">These sources will be merged into one skill.</p>}
          <div className="space-y-4 border-t pt-5">
            <label className="field-label">Skill name
              <Input aria-label="Skill name" className="mt-1.5 bg-background" value={name} placeholder={suggestions[0].name || 'Generated from the first source'} onChange={e => setName(e.target.value)} />
            </label>
            <label className="field-label">Description <span className="font-normal text-muted-foreground">(optional)</span>
              <Input aria-label="Description" className="mt-1.5 bg-background" value={desc} placeholder="When should an agent use this skill?" onChange={e => setDesc(e.target.value)} />
            </label>
          </div>
        </Panel>

        <aside aria-label="Build summary" className="space-y-4 lg:sticky lg:top-5 lg:col-start-2 lg:row-span-2 lg:row-start-1">
          <Panel className="flex flex-col gap-4 p-4 sm:p-5">
            <h2 className="panel-heading hidden lg:block">Build summary</h2>
            <div className="flex items-start gap-2.5 rounded-lg border bg-background px-3 py-2.5">
              <FileCode className="mt-0.5 size-4 shrink-0 text-primary" />
              <code className="break-all text-[13px]">{outputFolder}/{outputName || '<skill>'}/SKILL.md</code>
            </div>
            <dl className="space-y-2.5 text-[13px] [&>div]:flex [&>div]:justify-between [&>div]:gap-4 [&_dt]:shrink-0 [&_dt]:text-muted-foreground [&_dd]:text-right">
              <div><dt>Sources</dt><dd>{entries.length}</dd></div>
              <div><dt>AI enhancement</dt><dd>{enhanceLevel ? 'Level ' + enhanceLevel + ' · ' + agent : 'Off'}</dd></div>
              {!!workflows.length && <div><dt>Workflows</dt><dd>{workflows.length}</dd></div>}
              {index && <div><dt>Search index</dt><dd>Included</dd></div>}
              <div><dt>Packages</dt><dd>{targets.length || 'None'}</dd></div>
            </dl>
            <SelectedItems selected={targets} onChange={setTargets} label={targetLabel} />
            <div className="order-first lg:order-last lg:border-t lg:pt-2">
              {exists && !dryRun && <p role="status" className="my-2 text-[13px] text-amber-300">
                This skill already exists. Building may replace your edits. Choose another name to keep both.
              </p>}
              <div className="flex flex-wrap items-center justify-between gap-2 lg:block">
                <Choice checked={dryRun} onChange={setDryRun}>Preview only</Choice>
                <Button className="h-10 flex-1 lg:mt-2 lg:w-full" disabled={disabled} type="submit">
                  {pending && <Loader2 className="animate-spin" />}{dryRun ? 'Preview build' : 'Build skill'}<ArrowRight />
                </Button>
              </div>
              {dryRun && <p className="mt-3 text-[13px] text-muted-foreground">Review the plan in Jobs without fetching sources or writing a skill.</p>}
              {issue && <p role="alert" className="my-2 text-[13px] text-destructive">{issue}</p>}
            </div>
          </Panel>
          <details className="px-1">
            <summary className="details-toggle flex items-center gap-2 text-[13px] text-muted-foreground hover:text-foreground"><Braces size={15} />View job JSON<ChevronRight className="caret size-4" /></summary>
            <pre tabIndex={0} className="mt-3 max-h-60 overflow-auto rounded-lg border bg-card p-3 text-xs">{JSON.stringify(spec, null, 2)}</pre>
          </details>
        </aside>

        <div className="space-y-3">
          <h2 className="panel-heading">Build options</h2>
          <Panel className="divide-y overflow-hidden">
            <OptionGroup title="AI enhancement" icon={Sparkles} value={levels[enhanceLevel]}>
              <div className="grid gap-3 sm:grid-cols-2">
                <label className="field-label">Enhancement level
                  <select className="field-select mt-1.5" value={enhanceLevel} onChange={e => setEnhanceLevel(Number(e.target.value))}>
                    {levels.map((l, i) => <option key={l} value={i}>{i} · {l}</option>)}
                  </select>
                </label>
                <label className="field-label">Agent
                  <select className="field-select mt-1.5" value={agent} onChange={e => setAgent(e.target.value)}>
                    {agents.map(a => <option key={a} value={a}>{a}</option>)}
                  </select>
                </label>
              </div>
              <p className="text-[13px] text-muted-foreground">Enhancement uses a configured AI provider or local coding agent.</p>
            </OptionGroup>
            <OptionGroup title="Workflows" icon={WorkflowIcon} value={workflows.length ? workflows.join(', ') : 'None'}>
              <WorkflowPicker presets={presets} selected={workflows} onChange={setWorkflows} />
            </OptionGroup>
            <OptionGroup title="Package formats" icon={Package} value={targets.length ? targets.length + ' selected' : 'Build only'}>
              <TargetPicker available={settings.capabilities.targets} selected={targets} onChange={setTargets} />
              {targets.length > 0 && <div className="border-t pt-2">
                <Choice checked={chunkForRag} onChange={setChunkForRag}>Split content into chunks for RAG</Choice>
                {chunkForRag && <div className="mt-2 grid grid-cols-2 gap-3">
                  <NumberField label="Chunk tokens" min={1} max={1000000} value={chunkTokens} onChange={setChunkTokens} />
                  <NumberField label="Chunk overlap" min={0} max={1000000} value={chunkOverlap} onChange={setChunkOverlap} />
                </div>}
              </div>}
            </OptionGroup>
            <OptionGroup title="Advanced" icon={SlidersHorizontal}
              value={local ? preset[0].toUpperCase() + preset.slice(1) : index ? 'Search index on' : 'Search index off'}>
              {local && <label className="field-label">Analysis preset
                <select className="field-select mt-1.5" value={preset} onChange={e => setPreset(e.target.value)}>
                  <option value="quick">Quick · File map</option>
                  <option value="standard">Standard · APIs, dependencies and tests</option>
                  <option value="comprehensive">Comprehensive · Includes how-to guides</option>
                </select>
              </label>}
              <Choice checked={index} onChange={setIndex}>Include a portable SQLite search index and search script</Choice>
              {hasWeb && <div className="space-y-3 border-t pt-4">
                <h3 className="font-medium">Website crawling</h3>
                <div className="grid grid-cols-2 gap-3 sm:grid-cols-3">
                  <NumberField label="Maximum pages" min={1} max={1000000} value={maxPages} onChange={setMaxPages} placeholder="Default" />
                  <NumberField label="Rate limit in seconds" min={0} step="any" value={rateLimit} onChange={setRateLimit} />
                  {!multi && <NumberField label="Workers" min={1} max={10} value={workers} onChange={setWorkers} />}
                </div>
                {!multi && <div>
                  <Choice checked={asyncMode} onChange={setAsyncMode}>Use asynchronous requests</Choice>
                  <Choice checked={fresh} onChange={checked => { setFresh(checked); if (checked) setResume(false); }}>Start fresh</Choice>
                  <Choice checked={resume} onChange={checked => { setResume(checked); if (checked) setFresh(false); }}>Resume a checkpoint</Choice>
                </div>}
              </div>}
              {local && <fieldset>
                <legend className="field-label">Skip local analysis steps</legend>
                <div className="grid gap-x-4 sm:grid-cols-2">
                  {Object.entries(analysisSkips).map(([flag, label]) => <Choice key={flag} checked={localSkips.includes(flag)}
                    onChange={v => setLocalSkips(v ? [...localSkips, flag] : localSkips.filter(f => f !== flag))}>{label}</Choice>)}
                </div>
              </fieldset>}
              {(multi || types.includes('config')) && <div className="space-y-2 border-t pt-4">
                <label className="field-label">Merge strategy
                  <select className="field-select mt-1.5" value={mergeMode} onChange={e => setMergeMode(e.target.value)}>
                    <option value="rule-based">Rule-based</option><option value="claude-enhanced">Claude-enhanced</option>
                  </select>
                </label>
                <Choice checked={skipCodebase} onChange={setSkipCodebase}>Skip code analysis for GitHub sources</Choice>
              </div>}
            </OptionGroup>
          </Panel>
        </div>
      </div>
    </form>
  );
}
