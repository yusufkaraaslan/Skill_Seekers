import { useEffect, useRef, useState } from 'react';
import { useNavigate } from 'react-router';
import { toast } from 'sonner';
import { ArrowLeft, ArrowUpRight, ChevronRight, Copy, Download, History, ListChecks, RotateCcw } from 'lucide-react';
import { Panel, SectionHeader, StatusPill, Pager } from '@/components/hud';
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle, DialogTrigger } from '@/components/ui/dialog';
import { Button } from '@/components/ui/button';
import { usePagination } from '@/hooks/use-pagination';
import { isActiveJob, jobLabel, jobSkill, skillPath } from '@/lib/data';
import type { Job } from '@/lib/data';
import { useStore } from '@/lib/store';

const statuses = ['all', 'queued', 'running', 'done', 'failed', 'cancelling', 'cancelled'];

function failureReason(job: Job) {
  if (job.status !== 'failed' || (job.error && !job.error.startsWith('exit code'))) return job.error;
  // A worker may only return a process exit code. Surface its last concrete
  // diagnostic and leave the full traceback available in the expandable log.
  const message = [...job.log].reverse().find(line => /error[:\s]|exception:|not found|no such file|permission denied|invalid argument/i.test(line));
  return message || job.error;
}

function WorkerLog({ job, focused }: { job: Job; focused: boolean }) {
  const log = useRef<HTMLPreElement>(null);
  const follow = useRef(true);
  const [open, setOpen] = useState(focused || isActiveJob(job) || job.status === 'failed' || job.meta?.preview);
  const lastLine = job.log.at(-1);
  useEffect(() => {
    if (open && follow.current && log.current) log.current.scrollTop = log.current.scrollHeight;
  }, [open, lastLine]);
  return <details open={!!open} onToggle={e => setOpen(e.currentTarget.open)}>
    <summary className="details-toggle flex w-fit items-center gap-1.5 text-[13px] text-muted-foreground hover:text-foreground">
      <ChevronRight size={15} className="caret" />Worker log ({job.log.length} lines)
    </summary>
    <pre ref={log} tabIndex={0} className="mt-2 max-h-72 overflow-auto whitespace-pre-wrap break-words rounded-lg border bg-background p-3 text-[13px] leading-relaxed"
      onScroll={e => {
        const el = e.currentTarget;
        follow.current = el.scrollHeight - el.clientHeight - el.scrollTop < 16;
      }}>{job.log.join('\n') || 'Waiting for output…'}</pre>
  </details>;
}

function JobRow({ job, focused }: { job: Job; focused: boolean }) {
  const navigate = useNavigate();
  const { skills, pending, cancelJob, retryJob } = useStore();
  const retry = async () => {
    const next = await retryJob(job.id);
    if (next) navigate('/jobs/' + encodeURIComponent(next));
  };
  const active = isActiveJob(job);
  const skill = job.status === 'done' && jobSkill(job, skills);
  const reason = failureReason(job);
  const title = jobLabel(job, skills);
  return <article className="space-y-3 p-4 sm:p-5">
    <div className="flex flex-wrap items-center gap-3">
      <div className="min-w-0 flex-1 basis-60">
        <div className="flex flex-wrap items-center gap-x-2.5 gap-y-1">
          <span className="rounded-md bg-secondary px-2 py-0.5 text-xs capitalize text-secondary-foreground">{job.meta?.preview ? 'Preview' : job.type}</span>
          <button className="min-w-0 break-all text-left text-[15px] font-semibold hover:text-primary"
            onClick={() => navigate('/jobs/' + encodeURIComponent(job.id))}>{title}</button>
          <StatusPill status={job.status} />
        </div>
        <p className="mt-1.5 flex flex-wrap items-center gap-x-3 gap-y-1 text-[13px] text-muted-foreground">
          <time>{job.startedAt}</time><span className="min-w-0 break-words">{job.detail}</span>
        </p>
      </div>
      <div className="flex flex-wrap items-center gap-2">
        {skill && <Button size="sm" variant="outline" onClick={() => navigate(skillPath(skill.id))}>Open skill<ArrowUpRight /></Button>}
        {job.meta?.preview && <Button size="sm" variant="outline" onClick={() => navigate('/create')}>Return to Create</Button>}
        {active ? (
          <Button size="sm" variant="outline" disabled={pending || job.status === 'cancelling'} onClick={() => cancelJob(job.id)}>Cancel</Button>
        ) : (
          <Button size="sm" variant="ghost" disabled={pending} onClick={retry}><RotateCcw />{job.status === 'done' ? 'Run again' : 'Retry'}</Button>
        )}
      </div>
    </div>
    {reason && <p role="alert" className="text-[13px] text-destructive">{reason}</p>}
    {active && <div className="flex items-center gap-3 text-xs tabular-nums text-muted-foreground">
      <progress aria-label={title + ' progress'} max={100} value={job.progress} className="h-1.5 min-w-0 flex-1 overflow-hidden rounded-full accent-primary" />
      {Math.round(job.progress)}%
    </div>}
    {(job.artifacts ?? []).map((artifact, i) =>
      <div key={i} className="flex flex-wrap items-center gap-2 rounded-lg border bg-background/60 px-3 py-2 text-[13px]">
        <code className="mr-auto min-w-0 break-all">{artifact}</code>
        <button className="icon-button" aria-label="Copy path" title="Copy path"
          onClick={() => navigator.clipboard.writeText(artifact).then(() => toast.success('Path copied')).catch(() => toast.error('Copy unavailable', { description: artifact }))}><Copy size={15} /></button>
        {job.downloadableArtifacts?.includes(i) && <a className="text-action" href={'/api/jobs/' + encodeURIComponent(job.id) + '/artifacts/' + i} download><Download size={15} />Download file</a>}
      </div>
    )}
    <WorkerLog job={job} focused={focused} />
  </article>;
}

function ActivityLog() {
  const { activity } = useStore();
  return <Dialog>
    <DialogTrigger asChild><Button variant="outline"><History />Activity</Button></DialogTrigger>
    <DialogContent className="sm:max-w-xl">
      <DialogHeader>
        <DialogTitle>Recent activity</DialogTitle>
        <DialogDescription>Builds, installs, moves, and other recorded operations.</DialogDescription>
      </DialogHeader>
      <ol className="max-h-[60dvh] divide-y overflow-auto">
        {activity.map(item => <li key={item.id} className="flex items-start gap-3 py-2.5 text-[13px]">
          <time className="shrink-0 tabular-nums text-muted-foreground">{item.time}</time>
          <span className="min-w-0 break-words">{item.text}</span>
        </li>)}
      </ol>
      {!activity.length && <p className="text-sm text-muted-foreground">No activity recorded yet.</p>}
    </DialogContent>
  </Dialog>;
}

export default function Jobs({ id }: { id: string | null }) {
  const { jobs } = useStore();
  const navigate = useNavigate();
  const [status, setStatus] = useState('all');
  const filtered = jobs.filter(j => id ? j.id === id : status === 'all' || j.status === status);
  const pager = usePagination(filtered, 'jobs', id ?? status);
  return <div className="space-y-5">
    <SectionHeader title={id ? 'Job details' : 'Jobs'}
      sub={id ? undefined : jobs.filter(isActiveJob).length + ' active · ' + jobs.length + ' retained jobs'}
      right={id
        ? <Button variant="outline" onClick={() => navigate('/jobs')}><ArrowLeft />All jobs</Button>
        : <div className="flex flex-wrap items-center gap-2">
          <ActivityLog />
          <select aria-label="Filter job status" value={status} onChange={e => setStatus(e.target.value)} className="field-select w-auto bg-card capitalize">
            {statuses.map(s => <option key={s} value={s}>{s === 'all' ? 'All statuses' : s}</option>)}
          </select>
        </div>}
    />
    <Panel className="divide-y">
      {!filtered.length && <div className="space-y-3 p-10 text-center">
        <ListChecks className="mx-auto text-muted-foreground" />
        <h2 className="panel-heading">{id ? 'This job is no longer in the recent history' : jobs.length ? 'No matching jobs' : 'No jobs yet'}</h2>
        {!jobs.length && !id && <button className="text-action" onClick={() => navigate('/create')}>Create a skill to get started</button>}
        {!id && !!jobs.length && <button className="text-action" onClick={() => setStatus('all')}>Show all jobs</button>}
      </div>}
      {pager.slice.map(job => <JobRow key={job.id + (id ?? '')} job={job} focused={!!id} />)}
      <Pager page={pager.page} pageCount={pager.pageCount} pageSize={pager.pageSize} total={pager.total} onPage={pager.setPage} onPageSize={pager.setPageSize} />
    </Panel>
  </div>;
}
