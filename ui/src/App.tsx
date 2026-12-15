import { lazy, Suspense, useCallback, useEffect, useLayoutEffect, useRef, useState } from 'react';
import { useBlocker, useLocation, useNavigate } from 'react-router';
import {
  ChevronRight, Folder, FolderGit2, HeartPulse, Layers, LayoutDashboard, LibraryBig,
  ListChecks, Menu, PanelLeft, Plus, ScanSearch, Search, Settings2, Store, Workflow,
} from 'lucide-react';
import { Toaster } from '@/components/ui/sonner';
import { TooltipProvider } from '@/components/ui/tooltip';
import { Button } from '@/components/ui/button';
import { Sheet, SheetContent, SheetDescription, SheetTitle } from '@/components/ui/sheet';
import {
  Command, CommandEmpty, CommandGroup, CommandInput, CommandItem, CommandList, CommandShortcut,
} from '@/components/ui/command';
import { Dialog, DialogContent, DialogDescription, DialogTitle } from '@/components/ui/dialog';
import { Kbd } from '@/components/hud';
import { SourceIcon } from '@/components/source-icon';
import { StoreProvider, useStore } from '@/lib/store';
import { isActiveJob, matchesSkillQuery, skillPath } from '@/lib/data';
import type { View } from '@/lib/data';
import { cn } from '@/lib/utils';

const Overview = lazy(() => import('@/sections/Overview'));
const Projects = lazy(() => import('@/sections/Projects'));
const Skills = lazy(() => import('@/sections/Skills'));
const SkillPage = lazy(() => import('@/sections/SkillPage'));
const Create = lazy(() => import('@/sections/Create'));
const Marketplace = lazy(() => import('@/sections/Marketplace'));
const Library = lazy(() => import('@/sections/Library'));
const ConfigPage = lazy(() => import('@/sections/ConfigPage'));
const Workflows = lazy(() => import('@/sections/Workflows'));
const Analyze = lazy(() => import('@/sections/Analyze'));
const Environment = lazy(() => import('@/sections/Environment'));
const Jobs = lazy(() => import('@/sections/Jobs'));
const Settings = lazy(() => import('@/sections/Settings'));

type Destination = { id: View; label: string; icon: typeof LayoutDashboard; key: string };

const NAV: Destination[] = [
  { id: 'create', label: 'Create skill', icon: Plus, key: '4' },
  { id: 'overview', label: 'Overview', icon: LayoutDashboard, key: '1' },
  { id: 'skills', label: 'Skills', icon: Layers, key: '3' },
  { id: 'projects', label: 'Projects', icon: FolderGit2, key: '2' },
  { id: 'jobs', label: 'Jobs', icon: ListChecks, key: '' },
  { id: 'library', label: 'Configs', icon: LibraryBig, key: '6' },
  { id: 'workflows', label: 'Workflows', icon: Workflow, key: '7' },
  { id: 'analyze', label: 'Analyze', icon: ScanSearch, key: '8' },
  { id: 'marketplace', label: 'Marketplace', icon: Store, key: '5' },
  { id: 'environment', label: 'Environment', icon: HeartPulse, key: '9' },
  { id: 'settings', label: 'Settings', icon: Settings2, key: '0' },
];
const pathFor = (id: View) => id === 'overview' ? '/' : id === 'library' ? '/configs' : '/' + id;
type Go = (path: string) => void;

function Navigation({ view, go }: { view: View; go: Go }) {
  const store = useStore();
  const activeJobs = store.jobs.filter(isActiveJob).length;
  const item = ({ id, label, icon: Icon, key }: Destination) => {
    const count = id === 'jobs' ? activeJobs : id === 'skills' ? store.skills.length : 0;
    return (
      <button key={id} onClick={() => go(pathFor(id))} aria-current={id === view ? 'page' : undefined}
        aria-keyshortcuts={key || undefined} className="nav-item group">
        <Icon strokeWidth={1.8} />{label}
        {count > 0 ? (
          <span className={cn('ml-auto rounded-md bg-secondary px-1.5 text-xs tabular-nums',
            id === 'jobs' ? 'text-primary' : 'text-muted-foreground')}>{count}</span>
        ) : <span aria-hidden="true" className="nav-key">{key}</span>}
      </button>
    );
  };

  return (
    <div className="flex h-full flex-col">
      <div className="flex h-[64px] shrink-0 items-center gap-2.5 px-5">
        <img src="/skill-seekers.svg" alt="" className="size-8" />
        <span className="text-[17px] font-semibold tracking-tight">Skill Seekers</span>
      </div>
      <nav aria-label="Main navigation" className="flex flex-1 flex-col overflow-y-auto px-3 pb-4 pt-3">
        <Button aria-current={view === 'create' ? 'page' : undefined} aria-keyshortcuts="4"
          onClick={() => go('/create')} className="mx-1 mb-6 h-10 rounded-lg">
          <Plus /> Create skill
        </Button>
        <div className="nav-label">Workspace</div>
        <div className="space-y-1">{NAV.slice(1, 5).map(item)}</div>
        <div className="nav-label mt-6">Tools</div>
        <div className="space-y-1">{NAV.slice(5, 9).map(item)}</div>
        <div className="mt-auto space-y-1 pt-8">{NAV.slice(9).map(item)}</div>
      </nav>
      <div className="flex shrink-0 items-center gap-2.5 border-t px-5 py-4 text-[13px] text-muted-foreground" title={store.root}>
        <span className={cn('size-2 rounded-full', !store.ready ? 'bg-muted-foreground' : store.backendDown ? 'bg-destructive' : 'bg-emerald-400')} />
        {!store.ready ? 'Connecting…' : store.backendDown ? 'Backend offline' : 'Local workspace'}
        <span className="ml-auto rounded-md border px-1.5 py-0.5 text-[11px]">Beta</span>
      </div>
    </div>
  );
}

function WorkspaceSearch({ open, onOpenChange, go }: { open: boolean; onOpenChange: (open: boolean) => void; go: Go }) {
  const [query, setQuery] = useState('');
  const { skills } = useStore();
  const results = skills.filter(s => matchesSkillQuery(s, query));
  const pages = NAV.filter(n => n.label.toLowerCase().includes(query.trim().toLowerCase()));
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent showCloseButton={false} className="gap-0 overflow-hidden bg-popover p-0 sm:max-w-xl">
        <DialogTitle className="sr-only">Search workspace</DialogTitle>
        <DialogDescription className="sr-only">Find a skill or go to another page.</DialogDescription>
        <Command shouldFilter={false} loop>
          <CommandInput aria-label="Search skills and pages" placeholder="Search skills and pages…" value={query} onValueChange={setQuery} />
          <CommandList className="max-h-[min(60vh,420px)] p-1">
            <CommandEmpty>No skills or pages found.</CommandEmpty>
            {!!results.length && <CommandGroup heading="Skills">
              {results.slice(0, 30).map(s => (
                <CommandItem key={s.id} value={s.id} onSelect={() => go(skillPath(s.id))} className="gap-3">
                  <SourceIcon type={s.sourceType} className="size-8" />
                  <span className="min-w-0"><span className="block truncate">{s.name}</span>
                    <span className="block truncate text-xs text-muted-foreground">{s.dir || s.description}</span>
                  </span>
                </CommandItem>
              ))}
              {results.length > 30 && <CommandItem value="all-results" onSelect={() => go('/skills?q=' + encodeURIComponent(query))}>
                View all {results.length} skills
              </CommandItem>}
            </CommandGroup>}
            {!!pages.length && <CommandGroup heading="Pages">
              {pages.map(n => <CommandItem key={n.id} value={n.id} onSelect={() => go(pathFor(n.id))}>
                <n.icon />{n.label}<CommandShortcut>{n.key}</CommandShortcut>
              </CommandItem>)}
            </CommandGroup>}
          </CommandList>
        </Command>
      </DialogContent>
    </Dialog>
  );
}

export default function App() {
  return <StoreProvider><Workspace /></StoreProvider>;
}

function Workspace() {
  const store = useStore();
  const navigate = useNavigate();
  const location = useLocation();
  const [, segment = '', param = ''] = location.pathname.split('/');
  const candidate = segment === 'configs' ? 'library' : segment === 'mcp' ? 'environment' : segment;
  const current = NAV.find(n => n.id === candidate) ?? NAV[1];
  const view = current.id;
  const detailId = param ? decodeURIComponent(param) : null;
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [collapsed, setCollapsed] = useState(false);
  const [searchOpen, setSearchOpen] = useState(false);
  const main = useRef<HTMLElement>(null);
  const { confirmLeave } = store;
  // Back/Forward bypass the sidebar and command palette. Ask before allowing
  // that history transition, just as we do for explicit navigation below.
  const blocker = useBlocker(({ historyAction }) => historyAction === 'POP' && store.dirty);
  useEffect(() => {
    if (blocker.state !== 'blocked') return;
    if (confirmLeave()) blocker.proceed();
    else blocker.reset();
  }, [blocker, confirmLeave]);

  const go = useCallback((path: string) => {
    if (!confirmLeave()) return;
    navigate(path);
    setSidebarOpen(false);
    setSearchOpen(false);
  }, [navigate, confirmLeave]);

  useEffect(() => { if (segment === 'mcp') navigate('/environment', { replace: true }); }, [segment, navigate]);
  useLayoutEffect(() => {
    main.current?.scrollTo(0, 0);
    document.title = current.label + ' · Skill Seekers';
  }, [location.pathname, current]);
  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      if (event.altKey || document.querySelector('[role=dialog], [role=alertdialog], [role=menu]')) return;
      if (event.metaKey || event.ctrlKey) {
        if (event.key.toLowerCase() === 'k') {
          event.preventDefault();
          setSearchOpen(true);
        }
        return;
      }
      const target = event.target as HTMLElement;
      if (['INPUT', 'TEXTAREA', 'SELECT'].includes(target.tagName) || target.isContentEditable) return;
      const nav = NAV.find(n => n.key && n.key === event.key);
      if (nav) go(pathFor(nav.id));
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [go]);

  const errorKey = view === 'create' || view === 'overview' ? 'settings' : view;
  const retry = view === 'library' ? store.refreshLibrary : view === 'marketplace' ? store.refreshMarket : store.refreshSettings;
  const folder = store.root.split(/[/\\]/).filter(Boolean).pop() || 'Workspace';

  return (
    <TooltipProvider delayDuration={200}>
      <div className="flex h-dvh overflow-hidden bg-background">
        {!collapsed && <aside aria-label="Workspace navigation" className="hidden w-[224px] shrink-0 border-r bg-sidebar lg:block xl:w-[236px]">
          <Navigation view={view} go={go} />
        </aside>}
        {sidebarOpen && <Sheet open onOpenChange={setSidebarOpen}>
          <SheetContent side="left" className="w-[260px] bg-sidebar">
            <SheetTitle className="sr-only">Navigation</SheetTitle>
            <SheetDescription className="sr-only">Workspace and tools</SheetDescription>
            <Navigation view={view} go={go} />
          </SheetContent>
        </Sheet>}
        <div className="flex min-w-0 flex-1 flex-col">
          <header className="flex h-[60px] shrink-0 items-center gap-3 border-b px-3 md:px-6">
            <button aria-label="Open navigation" className="icon-button lg:hidden" onClick={() => setSidebarOpen(true)}><Menu size={19} /></button>
            <button aria-label={collapsed ? 'Show sidebar' : 'Hide sidebar'} className="icon-button hidden lg:inline-flex" onClick={() => setCollapsed(!collapsed)}><PanelLeft size={18} /></button>
            <div className="hidden min-w-0 items-center gap-2.5 border-l pl-5 text-[13px] text-muted-foreground sm:flex">
              <Folder size={16} className="shrink-0" />
              <span className="max-w-60 truncate" title={store.root}>{folder}</span>
              <ChevronRight size={14} className="shrink-0" />
            </div>
            <span className="truncate font-medium sm:hidden">Skill Seekers</span>
            <span className="hidden truncate font-medium sm:inline">{current.label}</span>
            <button className="ml-auto flex h-9 shrink-0 items-center gap-2.5 rounded-lg px-2 text-[13px] text-muted-foreground hover:bg-secondary hover:text-foreground sm:w-60 sm:border sm:bg-card sm:px-3"
              aria-keyshortcuts="Control+k Meta+k" onClick={() => setSearchOpen(true)}>
              <Search size={16} /><span className="sr-only sm:not-sr-only">Search workspace</span>
              <span aria-hidden="true" className="ml-auto hidden sm:block"><Kbd>{/Mac|iPhone/.test(navigator.platform) ? '⌘ K' : 'Ctrl K'}</Kbd></span>
            </button>
          </header>
          <main ref={main} id="main-content" className="min-w-0 flex-1 overflow-y-auto">
            <div className="mx-auto w-full max-w-[1440px] p-4 sm:p-6 xl:p-8 2xl:px-12">
              {store.backendDown && <div role="alert" className="mb-4 rounded-lg border border-destructive/60 p-3">Backend unavailable. <button className="underline" onClick={() => store.refresh()}>Retry connection</button></div>}
              {store.sectionErrors[errorKey] && <div role="alert" className="mb-4 rounded-lg border border-destructive/60 p-3">{store.sectionErrors[errorKey]} <button className="underline" onClick={() => retry()}>Retry</button></div>}
              {store.pending && <p role="status" className="sr-only">Saving request…</p>}
              {!store.ready || (view === 'create' && !store.settings && !store.sectionErrors.settings) ? <p role="status" className="text-muted-foreground">Loading workspace…</p> :
              <Suspense fallback={<p role="status" className="text-muted-foreground">Loading…</p>}>
                {view === 'overview' && <Overview />}
                {view === 'projects' && (
                  <Projects
                    projects={store.projects}
                    skills={store.skills}
                    onRescan={store.rescan}
                    onAdd={store.addProject}
                    onRemove={store.removeProject}
                    onViewConfigs={() => go('/configs')}
                    onViewSkills={pid => go('/skills?project=' + encodeURIComponent(pid))}
                  />
                )}
                {view === 'skills' && detailId && <SkillPage key={detailId} id={detailId} />}
                {view === 'skills' && !detailId && <Skills />}
                {view === 'create' && store.settings && (
                  <Create
                    workflows={store.workflows}
                    settings={store.settings}
                    onLaunch={async (spec) => {
                      const jobId = await store.create(spec);
                      if (jobId === null) return false;
                      go(jobId ? '/jobs/' + encodeURIComponent(jobId) : '/jobs');
                      return true;
                    }}
                  />
                )}
                {view === 'marketplace' && (
                  <Marketplace
                    markets={store.markets}
                    skills={store.marketSkills}
                    onAdd={store.addMarketplace}
                    onRemove={store.removeMarketplace}
                    onInstall={store.installMarketItem}
                    onPublish={store.publish}
                    onRefresh={store.refreshMarket}
                    onSync={store.syncMarket}
                    clis={store.clis}
                    localSkills={store.skills}
                  />
                )}
                {view === 'library' && detailId && <ConfigPage key={detailId} id={detailId} />}
                {view === 'library' && !detailId && (
                  <Library
                    sources={store.sources}
                    entries={store.entries}
                    onAddSource={store.addSource}
                    onFetchSource={store.fetchSource}
                    onFetchOfficial={store.fetchOfficial}
                    onRemoveSource={store.removeSource}
                    onBuild={store.buildConfig}
                    onOpenConfig={(id) => navigate(`/configs/${encodeURIComponent(id)}`)}
                  />
                )}
                {view === 'workflows' && <Workflows selected={detailId} />}
                {view === 'analyze' && <Analyze />}
                {view === 'environment' && <Environment />}
                {view === 'jobs' && <Jobs id={detailId} />}
                {view === 'settings' && (
                  <Settings
                    settings={store.settings}
                    onSetKey={store.setKey}
                    onSetDefaults={store.setDefaults}
                    onReprobe={store.reprobe}
                  />
                )}
              </Suspense>}
            </div>
          </main>
        </div>
      </div>
      {searchOpen && <WorkspaceSearch open onOpenChange={setSearchOpen} go={go} />}
      <Toaster position="bottom-right" theme="dark" />
    </TooltipProvider>
  );
}
