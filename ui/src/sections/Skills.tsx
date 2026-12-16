import { useState } from 'react';
import { useNavigate, useSearchParams } from 'react-router';
import {
  ArrowLeftRight, BookOpen, Ellipsis, Filter, FolderInput, Layers, Lock, Package, Pencil,
  Plus, Search, Sparkles, Trash2, X,
} from 'lucide-react';
import { InstallSet, Pager, Panel, QualityMeter, ScopeTag, SectionHeader } from '@/components/hud';
import { SourceIcon } from '@/components/source-icon';
import { TargetPicker } from '@/components/target-picker';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Checkbox } from '@/components/ui/checkbox';
import { Popover, PopoverContent, PopoverTrigger } from '@/components/ui/popover';
import {
  DropdownMenu, DropdownMenuContent, DropdownMenuItem, DropdownMenuSeparator, DropdownMenuTrigger,
} from '@/components/ui/dropdown-menu';
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogDescription, DialogFooter } from '@/components/ui/dialog';
import {
  AlertDialog, AlertDialogAction, AlertDialogCancel, AlertDialogContent, AlertDialogDescription, AlertDialogFooter, AlertDialogHeader, AlertDialogTitle,
} from '@/components/ui/alert-dialog';
import { usePagination } from '@/hooks/use-pagination';
import { ALL_CLI_IDS, cliById, fmtSize, matchesSkillQuery, newestSkillFirst, skillPath } from '@/lib/data';
import type { CliId, Skill } from '@/lib/data';
import { useStore } from '@/lib/store';
import { api } from '@/lib/api';
import { cn } from '@/lib/utils';

const isOwned = (s: Skill) => s.origin === 'seeker';

function useSkillFilters() {
  const { skills, projects } = useStore();
  const [params, setParams] = useSearchParams();
  const query = params.get('q') ?? '';
  const origin = params.get('origin') ?? '';
  const scope = params.get('scope') ?? '';
  const project = params.get('project') ?? '';
  const agents = ALL_CLI_IDS.filter(id => params.getAll('agent').includes(id));
  const low = params.get('quality') === 'low';
  const sort = params.get('sort') ?? 'recent';

  const change = (key: string, value: string | string[]) => {
    const next = new URLSearchParams(params);
    next.delete(key);
    if (key === 'project') next.delete('scope');
    if (key === 'scope') next.delete('project');
    for (const v of [value].flat()) if (v) next.append(key, v);
    setParams(next, { replace: true });
  };
  const reset = () => setParams(sort === 'recent' ? {} : { sort }, { replace: true });
  const filters = [
    ...(scope ? [scope === 'global' ? 'Global' : 'In projects'] : []),
    ...(project ? [projects.find(p => p.id === project)?.name ?? 'Project'] : []),
    ...(origin ? [origin === 'seeker' ? 'Skill Seekers' : origin] : []),
    ...(low ? ['Quality below 70'] : []),
    ...agents.map(id => cliById(id).name),
  ];
  const filtered = skills.filter(s => matchesSkillQuery(s, query)
    && (!origin || s.origin === origin)
    && (!project || s.projectId === project)
    && (!scope || s.scope === scope)
    && (!low || s.quality < 70)
    && (!agents.length || agents.some(id => s.installs.includes(id))))
    .sort(sort === 'name' ? (a, b) => a.name.localeCompare(b.name)
      : sort === 'quality' ? (a, b) => a.quality - b.quality : newestSkillFirst);

  return { query, origin, scope, project, agents, low, sort, change, reset, filters, filtered, key: params.toString() };
}

function SkillFilters({ state }: { state: ReturnType<typeof useSkillFilters> }) {
  const { projects } = useStore();
  const navigate = useNavigate();
  const { query, origin, scope, project, agents, low, sort, change, reset, filters, filtered } = state;
  return <>
    <div className="flex flex-wrap items-center gap-2">
      <div className="relative w-full sm:mr-auto sm:w-auto sm:max-w-md sm:flex-1">
        <Search className="absolute left-3 top-1/2 size-4 -translate-y-1/2 text-muted-foreground" />
        <Input value={query} type="search" aria-label="Search skills" placeholder="Search by name, description, or tag"
          className="bg-card pl-9" onChange={e => change('q', e.target.value)}
          onKeyDown={e => { if (e.key === 'Enter' && filtered[0]) navigate(skillPath(filtered[0].id)); }} />
      </div>
      <Popover>
        <PopoverTrigger asChild>
          <Button variant="outline"><Filter />Filters{filters.length > 0 && ' (' + filters.length + ')'}</Button>
        </PopoverTrigger>
        <PopoverContent align="end" className="max-h-[var(--radix-popover-content-available-height)] space-y-4 overflow-y-auto">
          <label className="field-label">Location
            <select className="field-select mt-1.5" value={project ? 'id:' + project : scope}
              onChange={e => e.target.value.startsWith('id:') ? change('project', e.target.value.slice(3)) : change('scope', e.target.value)}>
              <option value="">Everywhere</option>
              <option value="global">Global</option>
              <option value="project">All projects</option>
              {projects.map(p => <option key={p.id} value={'id:' + p.id}>{p.name}</option>)}
            </select>
          </label>
          <label className="field-label">Managed by
            <select className="field-select mt-1.5" value={origin} onChange={e => change('origin', e.target.value)}>
              <option value="">All origins</option><option value="seeker">Skill Seekers</option>
              <option value="plugin">Plugin</option><option value="manual">Manual install</option>
            </select>
          </label>
          <label className="flex items-center gap-2 text-[13px]">
            <Checkbox checked={low} onCheckedChange={checked => change('quality', checked ? 'low' : '')} />
            Quality below 70
          </label>
          <fieldset>
            <legend className="field-label mb-1">Installed on any of</legend>
            {ALL_CLI_IDS.map(id => <label key={id} className="choice -mx-2 py-1.5">
              <Checkbox checked={agents.includes(id)} onCheckedChange={v => change('agent', v ? [...agents, id] : agents.filter(a => a !== id))} />
              {cliById(id).name}
            </label>)}
          </fieldset>
        </PopoverContent>
      </Popover>
      <select aria-label="Sort skills" value={sort} className="field-select w-auto flex-1 bg-card sm:flex-none" onChange={e => change('sort', e.target.value)}>
        <option value="recent">Recently updated</option>
        <option value="name">Name A–Z</option>
        <option value="quality">Lowest quality</option>
      </select>
    </div>
    {(filters.length > 0 || query) && <div className="flex flex-wrap items-center gap-2 text-[13px] text-muted-foreground">
      <span>{filtered.length} {filtered.length === 1 ? 'result' : 'results'}</span>
      {filters.map((label, i) => <span key={i} className="rounded-md bg-secondary px-2 py-1 capitalize text-foreground">{label}</span>)}
      <button className="text-action" onClick={reset}>Clear all</button>
    </div>}
  </>;
}

export default function Skills() {
  const { skills, projects, move: onMove, remove: onDelete, port: onPort, packageSkill: onPackage, pending } = useStore();
  const navigate = useNavigate();
  const [packageFor, setPackageFor] = useState<string | null>(null);
  const [selection, setSelected] = useState<string[]>([]);
  const [moveFor, setMoveFor] = useState<string[] | null>(null);
  const [portFor, setPortFor] = useState<string[] | null>(null);
  const [deleteFor, setDeleteFor] = useState<string[] | null>(null);
  const state = useSkillFilters();
  const pager = usePagination(state.filtered, 'skills', state.key);
  const selected = state.filtered.filter(s => selection.includes(s.id));
  const owned = selected.filter(isOwned).map(s => s.id);
  const skipped = selected.length - owned.length;
  const pageIds = pager.slice.map(s => s.id);
  const allOnPage = pageIds.every(id => selection.includes(id));
  const toggleAll = () => setSelected(allOnPage
    ? selection.filter(id => !pageIds.includes(id))
    : [...new Set([...selection, ...pageIds])]);

  return (
    <div className="space-y-5">
      <SectionHeader title="Skills" sub={skills.length + (skills.length === 1 ? ' skill' : ' skills') + ' across your workspace and local agents'}
        right={<Button className="lg:hidden" onClick={() => navigate('/create')}><Plus />New skill</Button>} />
      <SkillFilters state={state} />

      {selected.length > 0 && (
        <div className="flex flex-wrap items-center gap-2 rounded-lg border border-primary/30 bg-primary/5 px-3 py-2">
          <span className="mr-auto text-[13px] font-medium">{selected.length} selected
            {skipped > 0 && <span className="text-muted-foreground"> · {skipped} read-only</span>}
          </span>
          <Button size="sm" variant="ghost" disabled={!owned.length} onClick={() => setMoveFor(owned)}><FolderInput />Move</Button>
          <Button size="sm" variant="ghost" onClick={() => setPortFor(selected.map(s => s.id))}><ArrowLeftRight />Port to CLI</Button>
          <Button size="sm" variant="ghost" className="text-destructive" disabled={!owned.length} onClick={() => setDeleteFor(owned)}><Trash2 />Delete</Button>
          <button className="icon-button" aria-label="Clear selection" onClick={() => setSelected([])}><X size={16} /></button>
        </div>
      )}

      <Panel className="overflow-hidden">
        {pager.total === 0 ? (
          <div className="space-y-2 p-10 text-center">
            <Layers size={24} className="mx-auto mb-4 text-muted-foreground" />
            <h2 className="panel-heading">{skills.length ? 'No matching skills' : 'Your skills will appear here'}</h2>
            {skills.length ? <button className="text-action" onClick={state.reset}>Clear search and filters</button>
              : <button className="text-action" onClick={() => navigate('/create')}>Create your first skill</button>}
          </div>
        ) : (
          <table aria-label="Skills" className="w-full table-fixed text-left text-sm [&_th]:font-medium">
            <thead>
              <tr className="border-b bg-muted/60 text-[13px] text-muted-foreground">
                <th className="w-11 pl-4 pt-1"><Checkbox aria-label="Select this page" checked={allOnPage ? true : pageIds.some(id => selection.includes(id)) ? 'indeterminate' : false} onCheckedChange={toggleAll} /></th>
                <th className="py-3">Skill</th>
                <th className="hidden w-[15%] xl:table-cell">Location</th>
                <th className="hidden w-[21%] md:table-cell">Installed on</th>
                <th className="hidden w-28 sm:table-cell">Quality</th>
                <th className="hidden w-28 lg:table-cell">Updated</th>
                <th className="w-12"><span className="sr-only">Actions</span></th>
              </tr>
            </thead>
            <tbody className="divide-y">
              {pager.slice.map(s => (
                <tr key={s.id} className={cn('cursor-pointer hover:bg-secondary/50', selection.includes(s.id) && 'bg-primary/5')} onClick={() => navigate(skillPath(s.id))}>
                  <td className="pl-4" onClick={e => e.stopPropagation()}>
                    <Checkbox aria-label={'Select ' + s.name} checked={selection.includes(s.id)}
                      onCheckedChange={v => setSelected(v ? [...selection, s.id] : selection.filter(id => id !== s.id))} />
                  </td>
                  <td className="py-3.5 pr-4">
                    <div className="flex items-center gap-3">
                      <SourceIcon type={s.sourceType} className="size-8 sm:size-9" />
                      <div className="min-w-0">
                        <div className="flex items-center gap-1.5">
                          <button title={s.name + ' · ' + fmtSize(s.sizeKb)} className="truncate text-left font-medium hover:text-primary"
                            onClick={e => { e.stopPropagation(); navigate(skillPath(s.id)); }}>{s.name}</button>
                          {!isOwned(s) && <span className="flex shrink-0 items-center gap-1 text-xs capitalize text-muted-foreground"
                            title={'Read-only · ' + (s.pluginName || 'Managed outside Skill Seekers')}><Lock size={12} />{s.origin}</span>}
                        </div>
                        <div className="mt-0.5 truncate text-[13px] text-muted-foreground">{s.description || s.source}</div>
                      </div>
                    </div>
                  </td>
                  <td className="hidden truncate pr-3 xl:table-cell"><ScopeTag scope={s.scope} project={projects.find(p => p.id === s.projectId)?.name} /></td>
                  <td className="hidden py-2 pr-3 md:table-cell"><InstallSet limit={2} installs={s.installs} /></td>
                  <td className="hidden sm:table-cell"><QualityMeter q={s.quality} /></td>
                  <td className="hidden text-[13px] text-muted-foreground lg:table-cell">{s.updatedAt}</td>
                  <td onClick={e => e.stopPropagation()}>
                    <DropdownMenu>
                      <DropdownMenuTrigger aria-label={'Actions for ' + s.name} className="icon-button"><Ellipsis size={18} /></DropdownMenuTrigger>
                      <DropdownMenuContent align="end" className="w-48">
                        <DropdownMenuItem onSelect={() => navigate(skillPath(s.id, 'view'))}><BookOpen />View SKILL.md</DropdownMenuItem>
                        {isOwned(s) && s.editable !== false && <DropdownMenuItem onSelect={() => navigate(skillPath(s.id, 'edit'))}><Pencil />Edit</DropdownMenuItem>}
                        {isOwned(s) && <DropdownMenuItem onSelect={() => navigate(skillPath(s.id, 'enhance'))}><Sparkles />Enhance</DropdownMenuItem>}
                        <DropdownMenuItem onSelect={() => setPackageFor(s.id)}><Package />Package / export</DropdownMenuItem>
                        <DropdownMenuSeparator />
                        {isOwned(s) && <DropdownMenuItem onSelect={() => setMoveFor([s.id])}><FolderInput />Move to…</DropdownMenuItem>}
                        <DropdownMenuItem onSelect={() => setPortFor([s.id])}><ArrowLeftRight />Port to CLI…</DropdownMenuItem>
                        {isOwned(s) && <>
                          <DropdownMenuSeparator />
                          <DropdownMenuItem className="text-destructive focus:text-destructive" onSelect={() => setDeleteFor([s.id])}><Trash2 />Delete</DropdownMenuItem>
                        </>}
                      </DropdownMenuContent>
                    </DropdownMenu>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
        <Pager page={pager.page} pageCount={pager.pageCount} pageSize={pager.pageSize} total={pager.total} onPage={pager.setPage} onPageSize={pager.setPageSize} />
      </Panel>
      {/* ── Move dialog ── */}
      <Dialog open={!!moveFor} onOpenChange={() => setMoveFor(null)}>
        <DialogContent className="sm:max-w-md">
          <DialogHeader>
            <DialogTitle>Move {moveFor?.length} {moveFor?.length === 1 ? 'skill' : 'skills'}</DialogTitle>
            <DialogDescription className="text-xs text-muted-foreground">
              Choose a project or keep these skills global. Existing CLI installations stay in place.
            </DialogDescription>
          </DialogHeader>
          <div className="space-y-2 py-2">
            <MoveOption label="Global" desc="Unassigned in this workspace" onClick={async () => { if (await onMove(moveFor!, 'global')) { setMoveFor(null); setSelected([]); } }} />
            {projects.map((p) => (
              <MoveOption key={p.id} label={p.name} desc={p.path} onClick={async () => { if (await onMove(moveFor!, p.id)) { setMoveFor(null); setSelected([]); } }} />
            ))}
          </div>
        </DialogContent>
      </Dialog>

      {/* ── Port dialog ── */}
      <PortDialog
        key={portFor?.join(",") ?? "closed"}
        ids={portFor}
        onClose={() => setPortFor(null)}
        onConfirm={async (cli, replace) => { const ok = await onPort(portFor!, cli, replace); if (ok) { setPortFor(null); setSelected([]); } return ok; }}
      />

      {packageFor && <PackageDialog id={packageFor} onClose={() => setPackageFor(null)} onPackage={onPackage} />}
      <ArchivedSkills />
      {/* ── Delete confirm ── */}
      <AlertDialog open={!!deleteFor} onOpenChange={() => setDeleteFor(null)}>
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle className="text-destructive">
              Delete {deleteFor?.length} {deleteFor?.length === 1 ? 'skill' : 'skills'}?
            </AlertDialogTitle>
            <AlertDialogDescription className="text-xs text-muted-foreground">
              Skill Seekers will archive the source files and remove copies it installed. You can restore the files from Archived skills and reinstall the CLI copies later.
            </AlertDialogDescription>
          </AlertDialogHeader>
          <AlertDialogFooter>
            <AlertDialogCancel>Cancel</AlertDialogCancel>
            <AlertDialogAction
              className="bg-destructive text-destructive-foreground hover:bg-destructive/90"
              disabled={pending}
              onClick={async (e) => { e.preventDefault(); if (await onDelete(deleteFor!)) { setDeleteFor(null); setSelected([]); } }}
            >
              Delete
            </AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>
    </div>
  );
}




function PortDialog({ ids, onClose, onConfirm }: {
  ids: string[] | null; onClose: () => void;
  onConfirm: (cli: CliId, replace: boolean) => Promise<boolean>;
}) {
  const { pending, clis } = useStore();
  // Only CLIs actually present on this machine: installing into a missing
  // tool's directory would make the workspace report that tool as detected.
  const available = ALL_CLI_IDS.filter(id => clis.find(c => c.id === id)?.detected);
  const [target, setTarget] = useState<CliId>(available[0] ?? 'claude');
  const [replace, setReplace] = useState(false);
  return <Dialog open={!!ids} onOpenChange={() => { if (!pending) onClose(); }}>
    <DialogContent className="sm:max-w-lg">
      <DialogHeader><DialogTitle>Install {ids?.length} {ids?.length === 1 ? 'skill' : 'skills'}</DialogTitle><DialogDescription>Copy the complete skill folder into the selected CLI's user skill directory. Shared skill directories can also be read by other compatible CLIs.</DialogDescription></DialogHeader>
      <label htmlFor="install-cli">Destination CLI</label>
      <select id="install-cli" className="field-select" value={target} onChange={e => setTarget(e.target.value as CliId)}>
        {available.map(id => <option key={id} value={id}>{cliById(id).name} — {cliById(id).globalPath}</option>)}
      </select>
      {!available.length && <p className="text-sm text-destructive">No supported CLI was detected on this machine.</p>}
      <label className="flex items-center gap-2 text-sm"><Checkbox checked={replace} onCheckedChange={v => setReplace(v === true)} />Replace existing destination copies</label>
      {replace && <p className="text-sm text-destructive">Existing destination content will be replaced. The source is preserved.</p>}
      <DialogFooter><Button variant="outline" disabled={pending} onClick={onClose}>Cancel</Button><Button disabled={pending || !available.length} onClick={() => onConfirm(target, replace)}>Install</Button></DialogFooter>
    </DialogContent>
  </Dialog>;
}

function PackageDialog({ id, onClose, onPackage }: { id: string; onClose: () => void; onPackage: (id: string, targets?: string[]) => Promise<boolean> }) {
  const { settings, pending } = useStore();
  const [targets, setTargets] = useState(() => settings?.capabilities.targets.includes('claude') ? ['claude'] : []);
  return <Dialog open onOpenChange={() => { if (!pending) onClose(); }}><DialogContent className="sm:max-w-xl"><DialogHeader><DialogTitle>Package skill</DialogTitle><DialogDescription>Choose package formats. Output locations appear in Jobs.</DialogDescription></DialogHeader>
    <TargetPicker available={settings?.capabilities.targets ?? []} selected={targets} onChange={setTargets} />
    <DialogFooter><Button variant="outline" disabled={pending} onClick={onClose}>Cancel</Button><Button disabled={pending || !targets.length} onClick={async () => { if (await onPackage(id, targets)) onClose(); }}>Package ({targets.length})</Button></DialogFooter>
  </DialogContent></Dialog>;
}

function ArchivedSkills() {
  const { restoreSkill, pending } = useStore();
  const [entries, setEntries] = useState<Awaited<ReturnType<typeof api.archivedSkills>>>([]);
  const [error, setError] = useState('');
  const load = () => api.archivedSkills().then(data => { setEntries(data); setError(''); }).catch(e => setError(String(e)));
  return <details className="panel px-4 py-3" onToggle={e => { if (e.currentTarget.open) load(); }}><summary className="cursor-pointer text-sm">Archived skills</summary>
    {error && <p role="alert">{error}</p>}{!entries.length && <p className="mt-2 text-sm text-muted-foreground">No archived skills. Reopen to refresh.</p>}
    {entries.map(entry => <div key={entry.id} className="mt-2 flex flex-wrap items-center gap-2 text-sm"><span>{entry.name} · {entry.archivedAt}</span><Button size="sm" disabled={pending} onClick={async () => { if (await restoreSkill(entry.id)) await load(); }}>Restore</Button></div>)}
  </details>;
}

function MoveOption({ label, desc, onClick }: { label: string; desc: string; onClick: () => void }) {
  return (
    <button onClick={onClick} className="flex w-full items-center justify-between rounded border border-border bg-secondary/40 px-3 py-2.5 text-left hover:border-primary/50 transition-colors">
      <div>
        <div className="text-sm font-medium">{label}</div>
        <div className="break-all text-xs text-muted-foreground">{desc}</div>
      </div>
      <FolderInput className="h-3.5 w-3.5 text-muted-foreground" />
    </button>
  );
}
