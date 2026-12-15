import { useState } from 'react';
import { useNavigate } from 'react-router';
import { toast } from 'sonner';
import { Panel, SectionHeader } from '@/components/hud';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from '@/components/ui/dialog';
import { usePayload } from '@/hooks/use-payload';
import { api } from '@/lib/api';
import type { WorkflowRow } from '@/lib/api';
import { draftPrefix } from '@/hooks/use-sources';
import { useUnsavedChanges } from '@/hooks/use-unsaved-changes';
import { useStore } from '@/lib/store';
import { cn } from '@/lib/utils';
import { CheckCircle2, Copy, Pencil, Trash2, UploadCloud, Wand2 } from 'lucide-react';

// safe_name-safe on the backend: letters, digits, - and _ only.
const NAME_RE = /^[A-Za-z0-9_-]+$/;

// ── small shared presentation bits (mirrors ConfigPage's private helpers) ────

function OriginTag({ origin }: { origin: WorkflowRow['origin'] }) {
  const color = origin === 'user' ? '152 60% 45%' : '217 12% 55%';
  return (
    <span
      className="inline-flex items-center rounded-[4px] border px-1.5 py-0.5 text-xs whitespace-nowrap"
      style={{ color: `hsl(${color})`, borderColor: `hsl(${color} / 0.4)`, background: `hsl(${color} / 0.08)` }}
    >
      {origin}
    </span>
  );
}

// ── page ────────────────────────────────────────────────────────────────────

export default function Workflows({ selected }: { selected: string | null }) {
  const store = useStore();
  const navigate = useNavigate();
  const { data, error, reload } = usePayload<WorkflowRow[]>(() => api.workflows(), 'workflows');

  const [query, setQuery] = useState('');
  const [installOpen, setInstallOpen] = useState(false);
  const [installName, setInstallName] = useState('');
  const [installYaml, setInstallYaml] = useState('');
  const [copyOpen, setCopyOpen] = useState(false);
  const [copySource, setCopySource] = useState('');

  if (error) return <p role="alert" className="rounded border border-destructive p-3">{error}</p>;
  if (!data) return <p role="status">Loading workflows…</p>;

  const filtered = data.filter(w => (w.name + ' ' + w.description + ' ' + w.origin)
    .toLowerCase().includes(query.trim().toLowerCase()));
  const activeRow = data.find(w => w.name === selected) ?? data[0];
  const bundled = data.filter((w) => w.origin === 'bundled');
  const installNameError = installName !== '' && !NAME_RE.test(installName) ? 'letters, digits, - and _ only' : '';

  const openWorkflow = (name: string) => {
    if (name !== activeRow?.name && !store.confirmLeave()) return;
    navigate('/workflows/' + encodeURIComponent(name));
  };

  const stashForCreate = (name: string) => {
    if (!store.root || !store.confirmLeave()) return;
    const key = draftPrefix(store.root) + 'workflows';
    try {
      const workflows = JSON.parse(sessionStorage.getItem(key) ?? '[]') as string[];
      sessionStorage.setItem(key, JSON.stringify([...new Set([...workflows, name])]));
      navigate('/create');
    } catch {
      toast.error('Could not add the workflow to your draft');
    }
  };

  const openInstall = () => { setInstallName(''); setInstallYaml(''); setInstallOpen(true); };
  const openCopyFromBundled = () => { setCopySource(bundled[0]?.name ?? ''); setCopyOpen(true); };

  return (
    <div className="space-y-4">
      <SectionHeader
        title="Enhancement workflows"
        sub="Choose a preset to inspect its steps or add it to a skill build."
        right={
          <div className="flex flex-wrap items-center gap-2">
            <Button size="sm" variant="outline" onClick={openInstall} className="text-xs">
              <UploadCloud className="size-4" /> Install YAML file…
            </Button>
            <Button size="sm" variant="outline" disabled={bundled.length === 0} onClick={openCopyFromBundled} className="text-xs">
              <Copy className="size-4" /> New from bundled
            </Button>
          </div>
        }
      />

      <div className="grid items-start gap-5 lg:grid-cols-[minmax(270px,31%)_minmax(0,1fr)]">
        {/* ── left: workflow list ── */}
        <Panel className="overflow-hidden">
          <div className="border-b p-3">
            <Input type="search" value={query} onChange={e => setQuery(e.target.value)} className="bg-background"
              aria-label="Search workflows" placeholder={'Search ' + data.length + ' workflows'} />
          </div>
          <div className="max-h-52 overflow-y-auto lg:max-h-[calc(100dvh-274px)] lg:min-h-72">
            <table aria-label="Workflows" className="w-full table-fixed text-sm">
              <tbody className="divide-y">
                {filtered.map(w => {
                  const active = activeRow?.name === w.name;
                  return (
                    <tr key={w.name} aria-selected={active} className={cn('hover:bg-secondary/50', active && 'bg-primary/5')}>
                      <td className="p-0">
                        <button className={cn('block w-full border-l-2 border-transparent px-3.5 py-3 text-left focus-visible:-outline-offset-2', active && 'border-primary')}
                          onClick={() => openWorkflow(w.name)}>
                          <span className="block break-words font-medium">{w.name}</span>
                          <span className="mt-1 flex flex-wrap items-center gap-2 text-xs text-muted-foreground">
                            <span className="capitalize">{w.origin}</span> · {w.steps} {w.steps === 1 ? 'step' : 'steps'}
                            {!w.validation.valid && <span className="text-destructive">Invalid</span>}
                          </span>
                        </button>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
            {!filtered.length && <p className="p-5 text-center text-[13px] text-muted-foreground">No matching workflows</p>}
          </div>
        </Panel>

        {/* ── right: selected workflow detail ── */}
        {activeRow ? (
          <WorkflowDetail
            key={activeRow.name}
            row={activeRow}
            reload={reload}
            onUseInCreate={() => stashForCreate(activeRow.name)}
          />
        ) : (
          <Panel className="p-5">
            <p className="text-sm text-muted-foreground">No workflows available — install one from a YAML file.</p>
          </Panel>
        )}
      </div>

      {/* ── install YAML file ── */}
      <Dialog open={installOpen} onOpenChange={(open) => { if (!open && !store.pending) setInstallOpen(false); }}>
        <DialogContent className="sm:max-w-lg">
          <DialogHeader>
            <DialogTitle>Install workflow</DialogTitle>
            <DialogDescription className="text-xs text-muted-foreground">
              Writes a new user workflow YAML file into your workflow directory.
            </DialogDescription>
          </DialogHeader>
          <div className="space-y-3 py-2">
            <div className="space-y-1">
              <div className="text-[13px] font-medium text-muted-foreground first-letter:uppercase">name</div>
              <Input
                aria-label="Workflow name"
                value={installName}
                onChange={(e) => setInstallName(e.target.value)}
                placeholder="my-workflow"
                className="h-8 text-xs"
              />
              {installNameError && <p className="text-xs text-destructive">{installNameError}</p>}
            </div>
            <div className="space-y-1">
              <div className="text-[13px] font-medium text-muted-foreground first-letter:uppercase">yaml</div>
              <textarea
                aria-label="YAML"
                value={installYaml}
                onChange={(e) => setInstallYaml(e.target.value)}
                spellCheck={false}
                className="min-h-48 w-full rounded border border-border bg-background p-3 font-mono text-sm outline-none focus:border-primary/50"
              />
            </div>
          </div>
          <DialogFooter>
            <Button variant="ghost" onClick={() => setInstallOpen(false)} className="text-xs">Cancel</Button>
            <Button
              disabled={store.pending || !installName.trim() || !!installNameError || !installYaml.trim()}
              onClick={async () => {
                const name = installName.trim();
                if (await store.saveWorkflow(name, installYaml)) {
                  setInstallOpen(false);
                  reload();
                  openWorkflow(name);
                }
              }}
              className="text-xs"
            >
              Install
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      {/* ── new from bundled ── */}
      <Dialog open={copyOpen} onOpenChange={(open) => { if (!open && !store.pending) setCopyOpen(false); }}>
        <DialogContent className="sm:max-w-md">
          <DialogHeader>
            <DialogTitle>New from bundled</DialogTitle>
            <DialogDescription className="text-xs text-muted-foreground">
              Copies a bundled workflow into your workflow directory so you can edit it.
            </DialogDescription>
          </DialogHeader>
          <div className="space-y-1 py-2">
            <div className="text-[13px] font-medium text-muted-foreground first-letter:uppercase">bundled workflow</div>
            <select
              aria-label="Bundled workflow"
              value={copySource}
              onChange={(e) => setCopySource(e.target.value)}
              className="h-8 w-full rounded border border-border bg-secondary/40 px-2 text-xs outline-none focus:border-primary/50"
            >
              {bundled.map((w) => <option key={w.name} value={w.name}>{w.name}</option>)}
            </select>
          </div>
          <DialogFooter>
            <Button variant="ghost" onClick={() => setCopyOpen(false)} className="text-xs">Cancel</Button>
            <Button
              disabled={store.pending || !copySource}
              onClick={async () => {
                const name = copySource;
                if (await store.copyWorkflow(name)) {
                  setCopyOpen(false);
                  reload();
                  openWorkflow(name);
                }
              }}
              className="text-xs"
            >
              Copy
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
}

// ── selected workflow detail (right pane) ────────────────────────────────────

function WorkflowDetail({ row, reload, onUseInCreate }: {
  row: WorkflowRow;
  reload: () => void;
  onUseInCreate: () => void;
}) {
  const store = useStore();
  const navigate = useNavigate();
  const [editing, setEditing] = useState(false);
  const [draft, setDraft] = useState('');

  useUnsavedChanges(editing && draft !== row.yaml);

  const startEdit = () => { setDraft(row.yaml); setEditing(true); };

  const save = async () => {
    if (await store.saveWorkflow(row.name, draft)) {
      setEditing(false);
      reload();
    }
  };

  const remove = async () => {
    if (!window.confirm(`Delete ${row.name}.yaml? This cannot be undone.`)) return;
    if (await store.deleteWorkflow(row.name)) {
      reload();
      navigate('/workflows');
    }
  };

  const validate = async () => { if (await store.validateWorkflow(row.name)) reload(); };

  const copyToUser = async () => {
    if (await store.copyWorkflow(row.name)) {
      reload();
      navigate(`/workflows/${encodeURIComponent(row.name)}`);
    }
  };

  return (
    <Panel className="p-5">
      <div className="flex flex-wrap items-start gap-3">
        <div className="w-full min-w-0">
          <div className="flex flex-wrap items-center gap-2">
            <h2 className="text-lg font-semibold tracking-tight">{row.name}</h2>
            <OriginTag origin={row.origin} />
            <span className="break-all text-xs text-muted-foreground">{row.file}</span>
          </div>
          {row.description && <p className="mt-1.5 max-w-[640px] text-[13px] text-muted-foreground">{row.description}</p>}
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <Button size="sm" variant="outline" disabled={store.pending} onClick={validate} className="text-xs">
            <CheckCircle2 className="size-4" /> Validate
          </Button>
          <Button
            size="sm"
            disabled={!store.settings || editing}
            title={store.settings ? undefined : 'Loading workspace settings…'}
            onClick={onUseInCreate}
            className="text-xs"
          >
            <Wand2 className="size-4" /> Use in Create
          </Button>
          {row.origin === 'bundled' ? (
            <Button size="sm" variant="outline" disabled={store.pending} onClick={copyToUser} className="text-xs">
              <Copy className="size-4" /> Copy to user dir
            </Button>
          ) : (
            <>
              {!editing && (
                <Button size="sm" disabled={store.pending} onClick={startEdit} className="text-xs">
                  <Pencil className="size-4" /> Edit YAML
                </Button>
              )}
              <Button size="sm" variant="destructive" disabled={store.pending} onClick={remove} className="text-xs">
                <Trash2 className="size-4" /> Delete
              </Button>
            </>
          )}
        </div>
      </div>

      <div className="mt-4 flex flex-wrap items-center gap-3 border-t border-border pt-3">
        <span className="text-xs text-muted-foreground">{row.steps} {row.steps === 1 ? 'step' : 'steps'}</span>
        {row.validation.valid
          ? <span className="text-xs text-[hsl(152_60%_50%)]">✓ valid</span>
          : <span className="text-xs text-destructive">✗ {row.validation.error}</span>}
      </div>

      <div className="mt-4">
        {editing ? (
          <>
            <div className="mb-2 flex items-center justify-between">
              <span className="text-[13px] font-medium text-muted-foreground first-letter:uppercase">Edit YAML</span>
              <div className="flex items-center gap-2">
                <Button size="sm" variant="outline" disabled={store.pending} onClick={() => { if (store.confirmLeave()) setEditing(false); }} className="text-xs">Cancel</Button>
                <Button size="sm" disabled={store.pending} onClick={save} className="text-xs">Save</Button>
              </div>
            </div>
            <textarea
              aria-label={`${row.name} YAML`}
              value={draft}
              onChange={(e) => setDraft(e.target.value)}
              spellCheck={false}
              className="min-h-72 w-full rounded border border-border bg-background p-3 font-mono text-sm outline-none focus:border-primary/50"
            />
          </>
        ) : (
          <pre tabIndex={0} className="max-h-[28rem] overflow-auto whitespace-pre-wrap break-words rounded border border-border bg-black/30 p-4 font-mono text-sm">
            {row.yaml}
          </pre>
        )}
      </div>
    </Panel>
  );
}
