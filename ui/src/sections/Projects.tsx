import { useState } from 'react';
import { useNavigate, useSearchParams } from 'react-router';
import { useStore } from '@/lib/store';
import { Panel, SectionHeader, StatusPill, InstallSet } from '@/components/hud';
import { fmtSize, skillPath } from '@/lib/data';
import type { Project, Skill } from '@/lib/data';
import { Button } from '@/components/ui/button';
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogDescription, DialogFooter } from '@/components/ui/dialog';
import { Input } from '@/components/ui/input';
import { FolderGit2, FolderPlus, RefreshCw, ScanSearch, Loader2 } from 'lucide-react';

export default function Projects({
  projects,
  skills,
  onRescan,
  onAdd,
  onViewSkills,
  onRemove,
  onViewConfigs,
}: {
  projects: Project[];
  skills: Skill[];
  onRescan: (id: string) => Promise<boolean>;
  onAdd: (path: string) => Promise<boolean>;
  onRemove: (id: string) => Promise<boolean>;
  onViewConfigs: () => void;
  onViewSkills: (pid: string) => void;
}) {
  const { pending } = useStore();
  const [params, setParams] = useSearchParams();
  const addOpen = params.has('add');
  const setAddOpen = (open: boolean) => setParams(open ? { add: '1' } : {}, { replace: true });
  const [path, setPath] = useState('');

  const projectSkills = (pid: string) => skills.filter((s) => s.projectId === pid);

  return (
    <div className="space-y-5">
      <SectionHeader
        title="Projects"
        sub="Scan a local codebase to create a config for each detected framework."
        right={
          <Button size="sm" onClick={() => setAddOpen(true)} className="text-xs">
            <FolderPlus className="size-4" /> Add project
          </Button>
        }
      />

      {projects.length === 0 && (
        <Panel className="p-10 text-center">
          <FolderGit2 className="mx-auto h-8 w-8 text-muted-foreground/40 mb-3" />
          <h2 className="panel-heading">No projects yet</h2>
          <p className="mx-auto mt-2 max-w-sm text-[13px] text-muted-foreground">
            Add a project folder, review its scan, then build skills from the generated configs.
          </p>
        </Panel>
      )}

      <div className="grid grid-cols-1 xl:grid-cols-2 gap-4">
        {projects.map((p) => (
          <ProjectCard
            key={p.id}
            project={p}
            skills={projectSkills(p.id)}
            scanning={p.status === 'scanning'}
            onRescan={() => onRescan(p.id)}
            onViewSkills={() => onViewSkills(p.id)}
            onViewConfigs={onViewConfigs}
            onRemove={() => {
              if (window.confirm('Stop tracking ' + p.name + '? Project files will be preserved.')) onRemove(p.id);
            }}
          />
        ))}
      </div>

      <Dialog open={addOpen} onOpenChange={setAddOpen}>
        <DialogContent className="sm:max-w-md">
          <DialogHeader>
            <DialogTitle>Add project</DialogTitle>
            <DialogDescription className="text-xs text-muted-foreground">
              Choose an existing directory on this machine. Adding a project starts its first AI scan.
            </DialogDescription>
          </DialogHeader>
          <div className="space-y-3 py-2">
            <label htmlFor="project-dir" className="field-label">Local directory</label>
            <Input
              id="project-dir" aria-label="Project directory"
              value={path}
              onChange={(e) => setPath(e.target.value)}
              placeholder="~/dev/my-project"
              className="text-sm bg-secondary/50"
            />
            <div className="rounded border border-dashed border-border p-3 text-xs text-muted-foreground leading-relaxed">
              The scan checks dependencies, build files, CI settings, and sample imports. It writes versioned configs to{' '}
              <span className="text-primary">the scanned folder of your config directory</span>.
            </div>
          </div>
          <DialogFooter>
            <Button variant="ghost" onClick={() => setAddOpen(false)} className="text-xs">Cancel</Button>
            <Button
              disabled={pending || !path.trim()}
              onClick={async () => {
                if (await onAdd(path.trim())) { setAddOpen(false); setPath(''); }
              }}
              className="text-xs"
            >
              <ScanSearch className="size-4" /> Add and scan
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
}

function ProjectCard({
  project: p,
  skills,
  scanning,
  onRescan,
  onViewSkills,
  onViewConfigs,
  onRemove,
}: {
  project: Project;
  skills: Skill[];
  scanning: boolean;
  onRescan: () => void;
  onViewSkills: () => void;
  onViewConfigs: () => void;
  onRemove: () => void;
}) {
  const navigate = useNavigate();
  const { pending } = useStore();
  const totalKb = skills.reduce((a, s) => a + s.sizeKb, 0);

  return (
    <Panel className="flex flex-col p-5">
      <div className="flex items-start justify-between gap-3">
        <div className="flex items-center gap-3 min-w-0">
          <div className="flex h-9 w-9 items-center justify-center rounded border border-border bg-secondary/60 shrink-0">
            <FolderGit2 className="h-4 w-4 text-primary" />
          </div>
          <div className="min-w-0">
            <div className="font-semibold truncate">{p.name}</div>
            <div className="text-xs text-muted-foreground truncate">{p.path}</div>
          </div>
        </div>
        <StatusPill status={scanning ? 'scanning' : p.status} />
      </div>

      {p.error && <p role="alert" className="mt-3 text-sm text-destructive">{p.error}</p>}
      {/* frameworks */}
      <div className="mt-4 flex flex-wrap gap-1.5">
        {(p.frameworks ?? []).map((f) => (
          <span key={f.name} className="rounded border border-border bg-secondary/50 px-2 py-0.5 text-xs text-foreground/80">
            {f.name}<span className="text-primary/80">@{f.version}</span>
          </span>
        ))}
        {(p.frameworks ?? []).length === 0 && (
          <span className="text-xs text-muted-foreground">{scanning ? 'detecting…' : 'no frameworks found'}</span>
        )}
      </div>

      {/* skills in project */}
      <div className="mt-4 flex-1 space-y-1.5 border-t pt-3">
        {skills.length === 0 && (
          <div className="text-xs text-muted-foreground py-1">Assign skills to this project using Move in the Skills list.</div>
        )}
        {skills.map((s) => (
          <div key={s.id} className="flex items-center gap-2.5 text-xs group">
            <button className="truncate text-[13px] font-medium hover:text-primary" onClick={() => navigate(skillPath(s.id))}>{s.name}</button>
            <span className="text-muted-foreground text-xs">v{s.version}</span>
            <div className="ml-auto flex items-center gap-2">
              <InstallSet installs={s.installs} />
            </div>
          </div>
        ))}
      </div>

      <div className="mt-4 flex flex-wrap gap-2 items-center justify-between border-t border-border pt-3">
        <div className="text-xs text-muted-foreground space-x-3">
          <span>Last scan <span className="text-foreground/70">{p.lastScan}</span></span>
          <span>Skills <span className="text-foreground/70">{skills.length}</span></span>
          <span>Size <span className="text-foreground/70">{totalKb ? fmtSize(totalKb) : '—'}</span></span>
        </div>
        <div className="flex w-full flex-wrap items-center gap-1.5">
          <Button size="sm" variant="outline" onClick={onViewConfigs}>View configs</Button>
          <Button
            size="sm"
            variant="ghost"
            disabled={skills.length === 0}
            onClick={onViewSkills}
            className="text-xs h-7 text-muted-foreground"
          >
            View skills
          </Button>
          <Button
            size="sm"
            variant="outline"
            disabled={pending || scanning}
            onClick={onRescan}
            className="text-xs h-7"
          >
            {scanning ? <Loader2 className="mr-1 h-3 w-3 animate-spin" /> : <RefreshCw className="mr-1 h-3 w-3" />}
            {scanning ? 'Scanning' : 'Rescan'}
          </Button>
          <Button variant="ghost" size="sm" className="ml-auto text-muted-foreground hover:text-destructive" disabled={pending || scanning} onClick={onRemove}>Remove project</Button>
        </div>
      </div>
    </Panel>
  );
}
