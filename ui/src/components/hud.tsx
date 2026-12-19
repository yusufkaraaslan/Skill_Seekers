import type { ComponentProps, ReactNode } from 'react';
import { ChevronLeft, ChevronRight, Folder, Globe } from 'lucide-react';
import { cn } from '@/lib/utils';
import { cliById, PAGE_SIZES, qualityColor } from '@/lib/data';
import type { CliId, SkillOrigin } from '@/lib/data';

export function Panel({ children, className, ...rest }: ComponentProps<'div'>) {
  return <div className={cn('panel', className)} {...rest}>{children}</div>;
}

export function SectionHeader({ title, sub, right, compact = false }: {
  title: string; sub?: string; right?: ReactNode; compact?: boolean;
}) {
  const Heading = compact ? 'h2' : 'h1';
  return (
    <div className="flex flex-wrap items-center justify-between gap-3">
      <div className="min-w-0">
        <Heading className={compact ? 'panel-heading' : 'page-heading'}>{title}</Heading>
        {sub && <p className="mt-1 text-[13px] text-muted-foreground">{sub}</p>}
      </div>
      {right}
    </div>
  );
}

export function CliChip({ id, size = 'md' }: { id: CliId; size?: 'sm' | 'md' }) {
  const cli = cliById(id);
  return (
    <span
      title={cli.name}
      className={cn('inline-flex shrink-0 items-center justify-center rounded-md font-medium text-xs',
        size === 'sm' ? 'px-2 py-0.5' : 'size-8')}
      style={{ color: `hsl(${cli.color.split(' ')[0]} 75% 76%)`, background: `hsl(${cli.color} / 0.12)` }}
    >
      {size === 'sm' ? cli.name : cli.short}
    </span>
  );
}

export function InstallSet({ installs, limit = installs.length }: { installs: CliId[]; limit?: number }) {
  if (!installs.length) return <span className="text-[13px] text-muted-foreground">Not installed</span>;
  return (
    <div className="flex flex-wrap items-center gap-1.5">
      {installs.slice(0, limit).map(id => <CliChip key={id} id={id} size="sm" />)}
      {installs.length > limit && <span className="text-xs text-muted-foreground" title={installs.slice(limit).map(id => cliById(id).name).join(', ')}>
        +{installs.length - limit}
      </span>}
    </div>
  );
}

export function ScopeTag({ scope, project }: { scope: 'global' | 'project'; project?: string }) {
  const Icon = scope === 'global' ? Globe : Folder;
  return <span className="inline-flex min-w-0 items-center gap-1.5 text-[13px] text-muted-foreground">
    <Icon className="size-3.5 shrink-0" />
    <span className="truncate">{scope === 'global' ? 'Global' : project ?? 'Project'}</span>
  </span>;
}

export function OriginTag({ origin, pluginName }: { origin: SkillOrigin; pluginName?: string | null }) {
  const label = origin === 'plugin' && pluginName ? `Plugin · ${pluginName}` : origin;
  return <span title={label} className="max-w-40 truncate rounded-md bg-secondary px-2 py-0.5 text-xs capitalize text-secondary-foreground">{label}</span>;
}

export function QualityMeter({ q, showNum = true }: { q: number; showNum?: boolean }) {
  return (
    <div className="flex items-center gap-2" title={`Quality score: ${q}/100`}>
      <div className="h-1 w-12 overflow-hidden rounded-full bg-input">
        <div className="h-full rounded-full" style={{ width: `${q}%`, background: `hsl(${qualityColor(q)})` }} />
      </div>
      {showNum && <span className="text-[13px] tabular-nums">{q}</span>}
    </div>
  );
}

const STATUS_COLOR: Record<string, string> = {
  clean: 'text-emerald-300', stale: 'text-amber-300', scanning: 'text-primary',
  'new-configs': 'text-violet-300', running: 'text-primary', done: 'text-emerald-300',
  failed: 'text-destructive', cancelling: 'text-amber-300',
};

export function StatusPill({ status }: { status: string }) {
  return <span className={cn('inline-flex shrink-0 items-center gap-1.5 text-xs font-medium', STATUS_COLOR[status] ?? 'text-muted-foreground')}>
    <span className="size-1.5 rounded-full bg-current" />
    <span className="first-letter:uppercase">{status.replaceAll('-', ' ')}</span>
  </span>;
}

export function Kbd({ children }: { children: ReactNode }) {
  return <kbd className="rounded border border-input px-1.5 py-0.5 font-sans text-[11px] leading-none text-muted-foreground">{children}</kbd>;
}

export function Pager({ page, pageCount, pageSize, total, onPage, onPageSize }: {
  page: number; pageCount: number; pageSize: number; total: number;
  onPage: (p: number) => void; onPageSize: (n: number) => void;
}) {
  if (total <= PAGE_SIZES[0]) return null;
  const from = (page - 1) * pageSize + 1;
  const to = Math.min(total, page * pageSize);
  return (
    <div className="flex flex-wrap items-center justify-between gap-2 border-t px-4 py-2.5 text-[13px] text-muted-foreground">
      <label className="flex items-center gap-2">
        Per page
        <select className="rounded-md border bg-card p-1" value={pageSize} onChange={e => onPageSize(Number(e.target.value))}>
          {PAGE_SIZES.map(n => <option key={n}>{n}</option>)}
        </select>
      </label>
      <div className="flex items-center gap-2">
        <button aria-label="Previous page" disabled={page <= 1} onClick={() => onPage(page - 1)} className="icon-button"><ChevronLeft size={16} /></button>
        <span>{from}–{to} of {total}</span>
        <button aria-label="Next page" disabled={page >= pageCount} onClick={() => onPage(page + 1)} className="icon-button"><ChevronRight size={16} /></button>
      </div>
    </div>
  );
}
