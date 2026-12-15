import { useRef } from 'react';
import { useNavigate } from 'react-router';
import {
  ArrowRight, ArrowUpRight, BookOpen, CheckCircle2, ChevronDown, ChevronRight, CircleAlert,
  Clock3, Ellipsis, FileText, Folder, FolderSearch, Github, Globe2, Link2, Loader2,
  Package, Pencil, Play, ScanSearch, Store, Terminal, XCircle,
} from 'lucide-react';
import { formatDistanceToNow, parseISO } from 'date-fns';
import { Button } from '@/components/ui/button';
import { DropdownMenu, DropdownMenuContent, DropdownMenuItem, DropdownMenuTrigger } from '@/components/ui/dropdown-menu';
import { Panel, CliChip } from '@/components/hud';
import { SourceIcon } from '@/components/source-icon';
import { sourceExamples, useSources } from '@/hooks/use-sources';
import type { SourceChoice } from '@/hooks/use-sources';
import { useStore } from '@/lib/store';
import { isActiveJob, jobLabel, newestSkillFirst, skillPath, SOURCE_META } from '@/lib/data';
import type { Skill, SourceType } from '@/lib/data';
import { cn } from '@/lib/utils';

const shortcuts = [
  { type: 'docs', title: 'Website', icon: Globe2 },
  { type: 'github', title: 'GitHub', icon: Github },
  { type: 'local', title: 'Local folder', icon: Folder },
  { type: 'pdf', title: 'PDF', icon: FileText },
  { type: 'video', title: 'Video', icon: Play },
] as const;

function QuickCreate({ root }: { root: string }) {
  const navigate = useNavigate();
  const input = useRef<HTMLInputElement>(null);
  const { entries, update } = useSources(root);
  const first = entries[0];
  const other = first.type !== 'auto' && !shortcuts.some(s => s.type === first.type);
  const choose = (type: SourceChoice) => {
    update(first.id, { type: first.type === type ? 'auto' : type });
    input.current?.focus();
  };
  const shortcut = 'inline-flex items-center gap-1.5 rounded-md px-2.5 py-1.5 text-[13px] font-medium text-muted-foreground transition-colors hover:bg-secondary hover:text-foreground aria-pressed:bg-primary/10 aria-pressed:text-primary';
  return (
    <Panel className="launch-panel relative overflow-hidden p-5 sm:p-7 lg:px-8">
      <img className="pointer-events-none absolute right-[3%] top-1/2 hidden w-[22%] max-w-[260px] -translate-y-1/2 xl:block" src="/source-stack.svg" alt="" />
      <div className="relative xl:w-[72%]">
        <h1 className="page-heading">Create a skill</h1>
        <p className="mt-1.5 text-sm text-muted-foreground">Turn documentation, code, or files into a reusable AI skill.</p>
        <form className="mt-5 flex flex-col gap-2 sm:flex-row" onSubmit={e => { e.preventDefault(); navigate('/create'); }}>
          <div className="flex min-w-0 flex-1 items-center gap-3 rounded-lg border border-input bg-background px-3.5 focus-within:border-primary focus-within:ring-2 focus-within:ring-primary/10">
            <Link2 className="size-[18px] shrink-0 text-muted-foreground" />
            <input ref={input} aria-label="Skill source" className="h-11 min-w-0 flex-1 bg-transparent text-sm outline-none placeholder:text-muted-foreground"
              autoComplete="off" spellCheck={false} placeholder={sourceExamples[first.type]}
              value={first.input} onChange={e => update(first.id, { input: e.target.value })} />
            {entries.length > 1 && <span className="text-xs text-muted-foreground">+{entries.length - 1} more</span>}
          </div>
          <Button type="submit" className="h-[46px] px-5">Continue <ArrowRight /></Button>
        </form>
        <div className="-ml-2.5 mt-3 flex flex-wrap items-center gap-x-1 gap-y-1">
          {shortcuts.map(({ type, title, icon: Icon }) => (
            <button key={type} className={shortcut} aria-pressed={first.type === type} onClick={() => choose(type)}>
              <Icon size={15} />{title}
            </button>
          ))}
          <DropdownMenu>
            <DropdownMenuTrigger className={shortcut} aria-pressed={other}>
              {other && first.type !== 'auto' ? SOURCE_META[first.type].label : 'More'}<ChevronDown size={14} />
            </DropdownMenuTrigger>
            <DropdownMenuContent align="end" className="max-h-72" onCloseAutoFocus={e => { e.preventDefault(); input.current?.focus(); }}>
              <DropdownMenuItem onSelect={() => choose('auto')}>Auto-detect</DropdownMenuItem>
              {(Object.keys(SOURCE_META) as SourceType[]).filter(type => !shortcuts.some(s => s.type === type)).map(type => (
                <DropdownMenuItem key={type} onSelect={() => choose(type)}>
                  <SourceIcon type={type} className="size-6 rounded-md" />{SOURCE_META[type].label}
                </DropdownMenuItem>
              ))}
            </DropdownMenuContent>
          </DropdownMenu>
        </div>
      </div>
    </Panel>
  );
}

function ListHeading({ title, to, action = 'View all' }: { title: string; to: string; action?: string }) {
  const navigate = useNavigate();
  return (
    <div className="flex items-center justify-between gap-2 px-5 pb-2 pt-5">
      <h2 className="panel-heading">{title}</h2>
      <button className="text-action" aria-label={action + ' ' + title.toLowerCase()} onClick={() => navigate(to)}>{action} <ArrowRight size={14} /></button>
    </div>
  );
}

function RecentSkill({ skill }: { skill: Skill }) {
  const navigate = useNavigate();
  return (
    <div className="flex items-center gap-2 px-3 hover:bg-secondary/60 focus-within:bg-secondary/60">
      <button className="flex min-w-0 flex-1 items-center gap-3.5 rounded-lg py-3.5 text-left" onClick={() => navigate(skillPath(skill.id))}>
        <SourceIcon type={skill.sourceType} />
        <span className="min-w-0 flex-1">
          <span className="block truncate font-medium">{skill.name}</span>
          <span className="mt-0.5 block truncate text-[13px] text-muted-foreground">{skill.description || skill.source}</span>
        </span>
        <time title={skill.updatedAt} className="hidden shrink-0 text-xs text-muted-foreground sm:block">
          {skill.modifiedAt ? formatDistanceToNow(skill.modifiedAt * 1000, { addSuffix: true }) : skill.updatedAt}
        </time>
      </button>
      <DropdownMenu>
        <DropdownMenuTrigger className="icon-button" aria-label={'Actions for ' + skill.name}><Ellipsis size={18} /></DropdownMenuTrigger>
        <DropdownMenuContent align="end">
          <DropdownMenuItem onSelect={() => navigate(skillPath(skill.id, 'view'))}><BookOpen />View SKILL.md</DropdownMenuItem>
          {skill.origin === 'seeker' && skill.editable !== false &&
            <DropdownMenuItem onSelect={() => navigate(skillPath(skill.id, 'edit'))}><Pencil />Edit</DropdownMenuItem>}
          <DropdownMenuItem onSelect={() => navigate(skillPath(skill.id, 'installs'))}><Terminal />Install to CLI</DropdownMenuItem>
          <DropdownMenuItem onSelect={() => navigate(skillPath(skill.id, 'export'))}><Package />Package / export</DropdownMenuItem>
        </DropdownMenuContent>
      </DropdownMenu>
    </div>
  );
}

function RecentJobs() {
  const { jobs, skills } = useStore();
  const navigate = useNavigate();
  const recent = [...jobs].sort((a, b) => Number(isActiveJob(b)) - Number(isActiveJob(a))).slice(0, 4);
  return (
    <Panel className="pb-2">
      <ListHeading title="Recent jobs" to="/jobs" />
      <div className="px-2">
        {recent.map(job => {
          const Icon = { done: CheckCircle2, failed: CircleAlert, running: Loader2, queued: Clock3, cancelled: XCircle, cancelling: Loader2 }[job.status];
          const started = parseISO(job.startedAt);
          return (
            <button className="flex w-full items-center gap-3 rounded-lg px-3 py-2.5 text-left hover:bg-secondary/60"
              key={job.id} onClick={() => navigate('/jobs/' + encodeURIComponent(job.id))}>
              <Icon size={17} className={cn('shrink-0 text-muted-foreground', job.status === 'done' && 'text-emerald-400',
                job.status === 'failed' && 'text-destructive', isActiveJob(job) && 'text-primary', Icon === Loader2 && 'animate-spin')} />
              <span className="min-w-0 flex-1">
                <span className="block truncate text-[13px] font-medium">{jobLabel(job, skills)}</span>
                <span className="mt-0.5 block truncate text-xs text-muted-foreground first-letter:uppercase">
                  {job.meta?.preview ? 'Preview' : job.type} · {job.status}{isActiveJob(job) ? ' ' + Math.round(job.progress) + '%' : ''}
                </span>
              </span>
              <time className="shrink-0 text-xs text-muted-foreground" title={job.startedAt}>
                {Number.isNaN(started.getTime()) ? job.startedAt : formatDistanceToNow(started, { addSuffix: true })}
              </time>
            </button>
          );
        })}
      </div>
    </Panel>
  );
}

function Shortcuts() {
  const navigate = useNavigate();
  return (
    <Panel className="p-2">
      <h2 className="panel-heading px-3 pb-2 pt-3">Quick actions</h2>
      {[
        { label: 'Scan a project', icon: FolderSearch, path: '/projects?add=1' },
        { label: 'Analyze a codebase', icon: ScanSearch, path: '/analyze' },
        { label: 'Explore marketplace', icon: Store, path: '/marketplace' },
      ].map(({ icon: Icon, label, path }) => (
        <button key={path} onClick={() => navigate(path)} className="flex w-full items-center gap-3 rounded-lg px-3 py-3 text-left text-[13px] hover:bg-secondary">
          <Icon size={17} className="text-muted-foreground" />{label}<ChevronRight size={15} className="ml-auto text-muted-foreground" />
        </button>
      ))}
    </Panel>
  );
}

export default function Overview() {
  const { skills, jobs, clis, root, settings } = useStore();
  const navigate = useNavigate();
  const recent = [...skills].sort(newestSkillFirst).slice(0, 7);
  const installed = clis.filter(cli => cli.detected);
  const needsWork = skills.filter(s => s.quality < 70).length;
  return (
    <div className="space-y-6">
      {settings && <QuickCreate root={root} />}
      <div className="grid items-start gap-6 md:grid-cols-[minmax(0,1.65fr)_minmax(290px,1fr)]">
        <Panel className="pb-2">
          {recent.length > 0 && <ListHeading title="Recent skills" to="/skills" />}
          <div className="divide-y divide-border/70 px-2">
            {recent.map(skill => <RecentSkill key={skill.id} skill={skill} />)}
          </div>
          {!recent.length && (
            <div className="mx-auto flex max-w-sm flex-col items-center px-5 py-10 text-center sm:py-20">
              <div className="mb-4 rounded-xl bg-secondary p-3 text-primary"><BookOpen size={24} /></div>
              <h2 className="panel-heading">No skills yet</h2>
              <p className="mb-5 mt-1.5 text-[13px] leading-relaxed text-muted-foreground">Paste a source above or start with a saved config. Your latest skills will appear here.</p>
              <Button variant="outline" onClick={() => navigate('/configs')}>Browse configs <ArrowUpRight /></Button>
            </div>
          )}
          {needsWork > 0 && <button className="mt-1 flex w-full items-center justify-between border-t px-5 pb-1.5 pt-3.5 text-[13px] text-muted-foreground hover:text-foreground"
            onClick={() => navigate('/skills?quality=low')}>
            {needsWork} {needsWork === 1 ? 'skill' : 'skills'} with a quality score below 70 <span className="text-action">Review <ArrowRight size={14} /></span>
          </button>}
        </Panel>
        <div className="space-y-6">
          {jobs.length ? <RecentJobs /> : <Shortcuts />}
          <Panel className="pb-3">
            <ListHeading title="Local agents" to="/settings" action="Manage" />
            {!installed.length && <p className="px-5 pb-2 pt-1 text-[13px] leading-relaxed text-muted-foreground">No supported CLIs detected. You can still build skills and download packages.</p>}
            {installed.map(cli => (
              <button key={cli.id} className="mx-2 flex w-[calc(100%-1rem)] items-center gap-3 rounded-lg px-3 py-2 text-[13px] hover:bg-secondary"
                onClick={() => navigate('/skills?agent=' + cli.id)}>
                <CliChip id={cli.id} />
                <span className="truncate font-medium">{cli.name}</span>
                <span className="ml-auto text-muted-foreground">{cli.skillCount} {cli.skillCount === 1 ? 'skill' : 'skills'}</span>
              </button>
            ))}
          </Panel>
        </div>
      </div>
    </div>
  );
}
