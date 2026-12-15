import { useEffect, useState } from 'react';
import type { SourceType } from '@/lib/data';
import { api } from '@/lib/api';
import { useDraft } from './use-draft';

export type SourceChoice = SourceType | 'auto';
export type SourceEntry = { id: string; type: SourceChoice; input: string };
type Suggestion = { type?: SourceType; name?: string; error?: string; checking?: boolean };

export const sourceExamples: Record<SourceChoice, string> = {
  auto: 'URL, GitHub repo, or local path',
  docs: 'https://docs.example.com/',
  github: 'owner/repository',
  local: './my-project',
  pdf: './manual.pdf',
  video: 'YouTube or Vimeo URL, or a video file',
  notebook: './analysis.ipynb',
  openapi: './openapi.yaml',
  wiki: 'https://wiki.example.com/',
  confluence: 'https://team.atlassian.net/wiki/spaces/TEAM',
  notion: 'Notion page URL or export path',
  chat: './slack-export',
  docx: './report.docx',
  epub: './book.epub',
  pptx: './slides.pptx',
  asciidoc: './guide.adoc',
  html: './index.html or ./mirror/',
  rss: './feed.rss or a feed URL',
  manpage: './curl.1',
  config: './configs/react.json',
};

export const draftPrefix = (root: string) => 'seeker.create.' + root + '.';

// Overview and Create edit the same draft. Other sources survive a trip back home.
export function useSources(root: string) {
  const [entries, setEntries] = useDraft<SourceEntry[]>(draftPrefix(root) + 'entries', [
    { id: 'initial', type: 'auto', input: '' },
  ]);
  const update = (id: string, change: Partial<SourceEntry>) =>
    setEntries(rows => rows.map(row => row.id === id ? { ...row, ...change } : row));
  const add = () => setEntries(rows => [...rows, { id: crypto.randomUUID(), type: 'auto', input: '' }]);
  const remove = (id: string) => setEntries(rows => rows.length === 1 ? rows : rows.filter(row => row.id !== id));
  return { entries, update, add, remove };
}

export function useSuggestions(entries: SourceEntry[]): Suggestion[] {
  const [results, setResults] = useState<Record<string, { entry: SourceEntry; suggestion: Suggestion }>>({});
  useEffect(() => {
    const controller = new AbortController();
    const timer = window.setTimeout(async () => {
      const replies = await Promise.all(entries.map(async entry => {
        const input = entry.input.trim();
        let suggestion: Suggestion = {};
        if (input) {
          try {
            suggestion = await api.detectSource(input, entry.type, controller.signal);
          } catch (error) {
            suggestion = { error: (error as Error).message };
          }
        }
        return [entry.id, { entry, suggestion }] as const;
      }));
      if (!controller.signal.aborted) setResults(Object.fromEntries(replies));
    }, 300);
    return () => { clearTimeout(timer); controller.abort(); };
  }, [entries]);

  // Updates replace only the affected entry. Never use a response for an older value.
  return entries.map(entry => {
    const result = results[entry.id];
    const suggestion = result?.entry === entry ? result.suggestion : { checking: !!entry.input.trim() };
    return entry.type === 'auto' ? suggestion : { ...suggestion, type: entry.type };
  });
}
