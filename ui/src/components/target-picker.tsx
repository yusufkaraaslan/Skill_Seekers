import { useState } from 'react';
import { Search, X } from 'lucide-react';
import { Checkbox } from '@/components/ui/checkbox';
import { Input } from '@/components/ui/input';
import { EXPORT_TARGETS } from '@/lib/data';

const groupLabels: Record<string, string> = {
  skill: 'Skills and documents', rag: 'Retrieval pipelines', vector: 'Vector databases',
};

type Selection = { selected: string[]; onChange: (next: string[]) => void };

export function SelectedItems({ selected, onChange, label = id => id }: Selection & { label?: (id: string) => string }) {
  if (!selected.length) return null;
  return <div className="flex flex-wrap gap-2">
    {selected.map(id => <button key={id} type="button" aria-label={'Remove ' + label(id)}
      className="flex min-w-0 items-center gap-1.5 rounded-md bg-primary/10 px-2 py-1 text-xs font-medium text-primary hover:bg-primary/20"
      onClick={() => onChange(selected.filter(v => v !== id))}>
      <span className="truncate">{label(id)}</span><X size={13} />
    </button>)}
  </div>;
}

export function TargetPicker({ available, selected, onChange }: Selection & { available: string[] }) {
  const [query, setQuery] = useState('');
  const targets = available.map(id => EXPORT_TARGETS.find(t => t.id === id) ?? { id, label: id, group: 'skill' })
    .filter(t => (t.id + ' ' + t.label).toLowerCase().includes(query.trim().toLowerCase()));
  return (
    <div className="space-y-3">
      <div className="relative">
        <Search className="absolute left-3 top-2.5 size-4 text-muted-foreground" />
        <Input type="search" aria-label="Find a package format" placeholder="Find a package format" className="bg-background pl-9"
          value={query} onChange={e => setQuery(e.target.value)}
          onKeyDown={e => { if (e.key === 'Enter') e.preventDefault(); }} />
      </div>
      <div className="max-h-64 space-y-3 overflow-y-auto">
        {Object.entries(groupLabels).map(([group, title]) => {
          const options = targets.filter(t => t.group === group);
          return options.length ? <fieldset key={group}>
            <legend className="mb-1 text-[13px] font-medium text-muted-foreground">{title}</legend>
            <div className="grid sm:grid-cols-2">
              {options.map(t => <label className="choice" key={t.id}>
                <Checkbox checked={selected.includes(t.id)}
                  onCheckedChange={checked => onChange(checked ? [...selected, t.id] : selected.filter(id => id !== t.id))} />
                {t.label}
              </label>)}
            </div>
          </fieldset> : null;
        })}
        {!targets.length && <p className="py-3 text-sm text-muted-foreground">No matching formats</p>}
      </div>
    </div>
  );
}
