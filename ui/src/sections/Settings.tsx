import { useState } from 'react';
import { CheckCircle2, Folder, KeyRound, RefreshCw } from 'lucide-react';
import { Panel, SectionHeader, CliChip } from '@/components/hud';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { useUnsavedChanges } from '@/hooks/use-unsaved-changes';
import { useStore } from '@/lib/store';
import type { SettingsPayload } from '@/lib/api';

const KEY_TARGETS: Record<string, string> = {
  ANTHROPIC_API_KEY: 'Claude enhancement and upload',
  GOOGLE_API_KEY: 'Gemini enhancement and upload',
  OPENAI_API_KEY: 'OpenAI',
  MOONSHOT_API_KEY: 'Kimi enhancement',
  MINIMAX_API_KEY: 'MiniMax enhancement',
  GITHUB_TOKEN: 'GitHub rate limits',
};

export default function Settings({ settings, onSetKey, onSetDefaults, onReprobe }: {
  settings: SettingsPayload | null;
  onSetKey: (name: string, value: string) => Promise<boolean>;
  onSetDefaults: (s: Record<string, unknown>) => Promise<boolean>;
  onReprobe: () => void;
}) {
  const { pending } = useStore();
  const [keyDrafts, setKeyDrafts] = useState<Record<string, string>>({});
  const [agentDraft, setAgentDraft] = useState<string | null>(null);
  const [outputDraft, setOutputDraft] = useState<string | null>(null);
  const [configDraft, setConfigDraft] = useState<string | null>(null);

  const defaultAgent = String(settings?.defaults.default_agent ?? 'claude');
  const defaultOutput = String(settings?.defaults.output_dir ?? 'output');
  const defaultConfig = String(settings?.defaults.configs_dir ?? 'configs');
  const agent = agentDraft ?? defaultAgent;
  const output = outputDraft ?? defaultOutput;
  const config = configDraft ?? defaultConfig;
  const modified = agent !== defaultAgent || output !== defaultOutput || config !== defaultConfig;
  useUnsavedChanges(modified || Object.values(keyDrafts).some(Boolean));

  if (!settings) return <p role="status">Loading settings…</p>;
  const clis = [...settings.clis].sort((a, b) => Number(b.detected) - Number(a.detected));

  const saveDefaults = async () => {
    if (await onSetDefaults({ default_agent: agent, output_dir: output.trim(), configs_dir: config.trim() })) {
      setAgentDraft(null);
      setOutputDraft(null);
      setConfigDraft(null);
    }
  };
  const saveKey = async (name: string) => {
    if (await onSetKey(name, keyDrafts[name].trim())) setKeyDrafts(current => ({ ...current, [name]: '' }));
  };

  return (
    <div className="space-y-5">
      <SectionHeader title="Settings" sub="Manage workspace defaults, local agents, and credentials." />
      <div className="grid items-start gap-5 xl:grid-cols-[minmax(0,1.7fr)_minmax(320px,1fr)]">
        <Panel className="space-y-5 p-5">
          <SectionHeader compact title="Workspace" sub="New jobs use these defaults. Existing drafts keep their selected agent." />
          <div className="flex items-center gap-2.5 rounded-lg border bg-background px-3 py-2.5">
            <Folder size={16} className="shrink-0 text-muted-foreground" />
            <code className="break-all text-[13px]">{settings.root}</code>
          </div>
          <div className="grid gap-4 sm:grid-cols-2">
            <label className="field-label sm:col-span-2">Default enhancement agent
              <select aria-label="Default enhancement agent" value={agent} className="field-select mt-1.5" onChange={e => setAgentDraft(e.target.value)}>
                {settings.capabilities.agents.filter(a => a !== 'custom').map(a => <option key={a}>{a}</option>)}
              </select>
            </label>
            <label className="field-label">Output directory
              <Input aria-label="Output directory" value={output} onChange={e => setOutputDraft(e.target.value)} className="mt-1.5 bg-background" />
            </label>
            <label className="field-label">Configs directory
              <Input aria-label="Configs directory" value={config} onChange={e => setConfigDraft(e.target.value)} className="mt-1.5 bg-background" />
            </label>
          </div>
          <div className="flex flex-wrap items-center gap-4">
            <p className="min-w-0 flex-1 basis-48 text-[13px] text-muted-foreground">Changing a directory updates the workspace view. Existing files stay where they are.</p>
            <Button size="sm" disabled={pending || !modified || !output.trim() || !config.trim()} onClick={saveDefaults}>Save defaults</Button>
          </div>
        </Panel>

        <Panel className="px-5 pb-1 pt-5 xl:col-start-2 xl:row-span-2 xl:row-start-1">
          <SectionHeader compact title="Local agents" sub={clis.filter(cli => cli.detected).length + ' detected on this machine'}
            right={<Button size="sm" variant="outline" disabled={pending} onClick={onReprobe}><RefreshCw />Check again</Button>} />
          <ul className="mt-3 divide-y">
            {clis.map(cli => <li key={cli.id} className="flex items-center gap-3 py-3.5">
              <CliChip id={cli.id} />
              <div className="min-w-0 flex-1">
                <div className="flex flex-wrap items-center gap-1.5 font-medium">
                  {cli.name}
                  {cli.detected && <CheckCircle2 size={14} className="text-emerald-300" aria-label="Detected" />}
                  {cli.detected && cli.version && cli.version !== '—' && <span className="text-xs font-normal text-muted-foreground">{cli.version}</span>}
                </div>
                <div className="mt-0.5 break-all text-xs text-muted-foreground">{cli.globalPath}</div>
              </div>
              <span className="text-xs text-muted-foreground">
                {cli.detected ? cli.skillCount + (cli.skillCount === 1 ? ' skill' : ' skills') : 'Not found'}
              </span>
            </li>)}
          </ul>
        </Panel>

        <Panel className="px-5 pb-1 pt-5">
          <SectionHeader compact title="Credentials" sub="Saved locally by the config manager. Stored values stay hidden." />
          <div className="mt-2 divide-y">
            {settings.keys.map(key => <form key={key.name} onSubmit={e => { e.preventDefault(); void saveKey(key.name); }}
              className="flex flex-wrap items-center gap-3 py-3.5">
              <div className="min-w-0 flex-1 basis-52">
                <label htmlFor={key.name} className="flex items-center gap-2 text-[13px] font-medium">
                  <KeyRound size={14} className={key.set ? 'text-emerald-300' : 'text-muted-foreground'} />
                  {key.name}
                </label>
                <p className="mt-0.5 pl-[22px] text-xs text-muted-foreground">{KEY_TARGETS[key.name]}</p>
              </div>
              <div className="flex min-w-0 flex-1 basis-60 items-center gap-2">
                <Input id={key.name} aria-label={key.name} type="password" autoComplete="new-password"
                  value={keyDrafts[key.name] ?? ''} onChange={e => setKeyDrafts({ ...keyDrafts, [key.name]: e.target.value })}
                  placeholder={key.set ? 'Set · enter to replace' : 'Not set'} className="bg-background" />
                <Button size="sm" type="submit" variant="outline" disabled={pending || !keyDrafts[key.name]?.trim()}>Save</Button>
              </div>
            </form>)}
          </div>
        </Panel>
      </div>
    </div>
  );
}
