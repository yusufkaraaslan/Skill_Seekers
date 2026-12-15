import { useState } from 'react';
import { useStore } from '@/lib/store';
import { Panel, SectionHeader, Pager } from '@/components/hud';
import type { ConfigEntry, ConfigSource } from '@/lib/data';
import { usePagination } from '@/hooks/use-pagination';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogDescription, DialogFooter } from '@/components/ui/dialog';
import { GenerateConfigForm } from '@/components/generate-config-form';
import { GitBranch, Plus, RefreshCw, FileJson, ArrowUpCircle, Sparkles, Trash2, CloudDownload, Search } from 'lucide-react';
import { cn } from '@/lib/utils';

const ORIGIN_STYLE: Record<ConfigEntry['origin'], string> = {
  preset:  '187 92% 50%',
  scanned: '258 90% 66%',
  custom:  '45 93% 55%',
  synced:  '152 60% 45%',
};

export default function Library({
  sources,
  entries,
  onAddSource,
  onFetchSource,
  onFetchOfficial,
  onRemoveSource,
  onBuild,
  onOpenConfig,
}: {
  sources: ConfigSource[];
  entries: ConfigEntry[];
  onAddSource: (repo: string) => Promise<boolean>;
  onFetchSource: (name: string) => void;
  onFetchOfficial: (name: string) => void;
  onRemoveSource: (name: string) => void;
  onBuild: (path: string, name: string) => void;
  onOpenConfig: (id: string) => void;
}) {
  const { pending } = useStore();
  const [activeSource, setActiveSource] = useState<string>('all');
  const [addOpen, setAddOpen] = useState(false);
  const [generateOpen, setGenerateOpen] = useState(false);
  const [repo, setRepo] = useState('');
  const [query, setQuery] = useState('');

  const q = query.trim().toLowerCase();
  const filtered = entries.filter((c) => {
    if (activeSource !== 'all' && c.source !== activeSource) return false;
    if (!q) return true;
    return (
      c.name.toLowerCase().includes(q) ||
      c.framework.toLowerCase().includes(q) ||
      (c.description ?? '').toLowerCase().includes(q)
    );
  });

  const pager = usePagination(filtered, 'configs', `${query}|${activeSource}`);

  return (
    <div className="space-y-5">
      <SectionHeader
        title="Configs"
        sub="Build from saved configs, project scans, or a remote registry."
        right={
          <div className="flex flex-wrap items-center gap-2">
            <Button size="sm" variant="outline" onClick={() => setGenerateOpen(true)} className="text-xs">
              <Sparkles className="size-4" /> Generate with AI
            </Button>
            <Button size="sm" onClick={() => setAddOpen(true)} className="text-xs">
              <Plus className="size-4" /> Add config source
            </Button>
          </div>
        }
      />

      <div className="grid grid-cols-1 gap-3 md:grid-cols-2 xl:grid-cols-3">
        {sources.length === 0 && (
          <Panel className="p-6 col-span-full text-center">
            <p className="text-xs text-muted-foreground">
              Add a Git repository of configs to sync presets across workspaces.
            </p>
          </Panel>
        )}
        {sources.map((s) => (
          <Panel key={s.name}
            className={cn('p-4 cursor-pointer transition-all group relative', activeSource === s.id && 'border-primary/60')}
            role="button" tabIndex={0} aria-pressed={activeSource === s.id}
            onKeyDown={e => { if (e.target === e.currentTarget && (e.key === 'Enter' || e.key === ' ')) { e.preventDefault(); setActiveSource(activeSource === s.id ? 'all' : s.id); } }}
            onClick={() => setActiveSource(activeSource === s.id ? 'all' : s.id)}
          >
            <div className="flex items-center gap-2">
              <GitBranch className="h-3.5 w-3.5 text-primary shrink-0" />
              <span className="text-sm font-medium truncate">{s.name}</span>
              <span className={cn(
                'ml-auto rounded border px-1.5 py-0.5 text-xs shrink-0',
                s.kind === 'official' ? 'border-primary/40 text-primary' : 'border-[hsl(45_93%_55%/0.4)] text-[hsl(45_93%_60%)]'
              )}>
                {s.kind}
              </span>
            </div>
            <div className="mt-1 text-xs text-muted-foreground truncate">{s.repo}{s.branch && s.branch !== '—' && <span> · {s.branch}</span>}</div>
            <div className="mt-3 flex items-center justify-between">
              <span className="text-xs text-muted-foreground">{s.configs} configs · {s.connected === false ? 'Offline' : s.lastFetch}</span>
              <div className="flex items-center gap-1" onClick={(e) => e.stopPropagation()}>
                {s.id !== 'official' && (
                  <>
                    <Button size="sm" variant="ghost" className="h-6 px-2 text-xs" aria-label={`Fetch config source ${s.name}`} onClick={() => onFetchSource(s.name)}>
                      <RefreshCw className="h-3 w-3" />
                    </Button>
                    <Button size="sm" variant="ghost" className="h-6 px-2 text-xs " aria-label={`Remove config source ${s.name}`} onClick={() => { if (window.confirm(`Remove config source ${s.name}?`)) onRemoveSource(s.name); }}>
                      <Trash2 className="h-3 w-3 text-muted-foreground hover:text-destructive" />
                    </Button>
                  </>
                )}
              </div>
            </div>
          </Panel>
        ))}
      </div>

      <div className="flex flex-wrap items-center gap-3">
        <div className="relative min-w-0 max-w-md flex-1 basis-56">
          <Search className="absolute left-3 top-1/2 size-4 -translate-y-1/2 text-muted-foreground" />
          <Input type="search" aria-label="Search configs" value={query} onChange={e => setQuery(e.target.value)}
            placeholder="Search configs" className="bg-card pl-9" />
        </div>
        <span className="text-[13px] text-muted-foreground">{filtered.length} {filtered.length === 1 ? 'config' : 'configs'}</span>
        {(query || activeSource !== 'all') && <button className="text-action" onClick={() => { setQuery(''); setActiveSource('all'); }}>Clear filters</button>}
      </div>
      <Panel className="overflow-hidden">
        <table aria-label="Configs" className="w-full table-fixed text-sm">
          <thead>
            <tr className="border-b bg-muted/60 text-[13px] text-muted-foreground">
              <th className="px-4 py-2.5 text-left font-medium first-letter:uppercase">config</th>
              <th className="hidden sm:table-cell w-24 px-3 py-2.5 text-left font-medium">Origin</th>
              <th className="hidden lg:table-cell w-[15%] px-3 py-2.5 text-left font-medium">Framework</th>
              <th className="hidden xl:table-cell w-20 px-3 py-2.5 text-left font-medium">Version</th>
              <th className="hidden md:table-cell w-[15%] px-3 py-2.5 text-left font-medium">Sources</th>
              <th className="hidden xl:table-cell w-[14%] px-3 py-2.5 text-left font-medium">Used by</th>
              <th className="px-3 py-2.5 w-24 text-right font-medium">Actions</th>
            </tr>
          </thead>
          <tbody>
            {pager.slice.map((c) => (
              <tr
                key={c.id}
                className="border-b border-border/60 hover:bg-secondary/40 transition-colors cursor-pointer"
                title={c.description}
                onClick={() => onOpenConfig(c.id)}
              >
                <td className="px-4 py-2.5">
                  <div className="flex items-center gap-2">
                    <FileJson className="h-3.5 w-3.5 text-primary/70 shrink-0" />
                    <button className="truncate text-left font-medium hover:text-primary" title={c.name} onClick={(e) => { e.stopPropagation(); onOpenConfig(c.id); }}>{c.name}</button>
                    {c.status === 'update-available' && (
                      <span className="flex items-center gap-1 text-xs text-[hsl(45_93%_60%)]">
                        <ArrowUpCircle className="h-3 w-3" /> update
                      </span>
                    )}
                    {c.status === 'building' && <span className="text-xs text-primary animate-pulse">building…</span>}
                  </div>
                </td>
                <td className="hidden px-3 py-2.5 sm:table-cell">
                  <span
                    className="rounded border px-1.5 py-0.5 text-xs"
                    style={{ color: `hsl(${ORIGIN_STYLE[c.origin]})`, borderColor: `hsl(${ORIGIN_STYLE[c.origin]} / 0.4)` }}
                  >
                    {c.origin}
                  </span>
                </td>
                <td className="hidden truncate px-3 py-2.5 text-[13px] text-muted-foreground lg:table-cell">{c.framework}</td>
                <td className="hidden truncate px-3 py-2.5 text-[13px] text-muted-foreground xl:table-cell">v{c.version}</td>
                <td className="hidden truncate px-3 py-2.5 text-[13px] text-muted-foreground md:table-cell">
                  {c.sources ?? '—'}{c.category ? ` · ${c.category}` : ''}
                </td>
                <td className="hidden truncate px-3 py-2.5 text-[13px] text-muted-foreground xl:table-cell">
                  {c.usedIn.length ? c.usedIn.join(', ') : '—'}
                </td>
                <td className="px-3 py-2.5" onClick={(e) => e.stopPropagation()}>
                  <div className="flex items-center justify-end gap-1">
                    {c.remote ? (
                      <Button size="sm" variant="ghost" className="h-7 px-2 text-xs text-primary"
                        onClick={() => onFetchOfficial(c.framework)}>
                        <CloudDownload className="mr-1 h-3 w-3" /> Fetch
                      </Button>
                    ) : (
                      <Button size="sm" variant="ghost" className="h-7 px-2 text-xs"
                        onClick={() => c.path && onBuild(c.path, c.framework)}>
                        Build
                      </Button>
                    )}
                  </div>
                </td>
              </tr>
            ))}
            {filtered.length === 0 && (
              <tr>
                <td colSpan={7} className="px-4 py-10 text-center text-xs text-muted-foreground">
                  {query || activeSource !== 'all' ? 'No matching configs' : 'No configs yet. Scan a project, generate a config, or add a source.'}
                </td>
              </tr>
            )}
          </tbody>
        </table>
        <Pager page={pager.page} pageCount={pager.pageCount} pageSize={pager.pageSize} total={pager.total} onPage={pager.setPage} onPageSize={pager.setPageSize} />
      </Panel>

      {/* generate with AI dialog */}
      <Dialog open={generateOpen} onOpenChange={setGenerateOpen}>
        <DialogContent className="sm:max-w-md">
          <DialogHeader>
            <DialogTitle>Generate with AI</DialogTitle>
            <DialogDescription className="text-xs text-muted-foreground">
              Draft a new unified config from a docs URL, a framework name, or a local project directory. Runs as a background job and
              lands in this library when it finishes.
            </DialogDescription>
          </DialogHeader>
          <GenerateConfigForm onGenerated={() => setGenerateOpen(false)} />
        </DialogContent>
      </Dialog>

      {/* add source dialog */}
      <Dialog open={addOpen} onOpenChange={setAddOpen}>
        <DialogContent className="sm:max-w-md">
          <DialogHeader>
            <DialogTitle>Add config source</DialogTitle>
            <DialogDescription className="text-xs text-muted-foreground">
              Register a git repo as a config remote — official registry or your own. Configs are fetched, validated, and merged into the library.
            </DialogDescription>
          </DialogHeader>
          <div className="py-2">
            <Input value={repo} onChange={(e) => setRepo(e.target.value)} placeholder="github.com/you/presets" className="text-sm bg-secondary/50" />
          </div>
          <DialogFooter>
            <Button variant="ghost" onClick={() => setAddOpen(false)} className="text-xs">Cancel</Button>
            <Button
              disabled={pending || !repo.trim()}
              onClick={async () => {
                if (await onAddSource(repo.trim())) { setAddOpen(false); setRepo(''); }
              }}
              className="text-xs"
            >
              register + fetch
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
}
