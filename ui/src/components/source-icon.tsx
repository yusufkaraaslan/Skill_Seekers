import {
  BookOpen, Braces, CodeXml, Database, FileCode2, FileText, FileType2, FolderGit2, Github,
  Globe2, MessagesSquare, Notebook, Presentation, Rss, SquareTerminal, Video,
} from 'lucide-react';
import type { SourceType } from '@/lib/data';
import { cn } from '@/lib/utils';

const sources = {
  docs: [Globe2, 'text-sky-300 bg-sky-400/10'],
  github: [Github, 'text-violet-300 bg-violet-400/10'],
  local: [FolderGit2, 'text-amber-300 bg-amber-400/10'],
  pdf: [FileText, 'text-rose-300 bg-rose-400/10'],
  video: [Video, 'text-red-300 bg-red-400/10'],
  notebook: [Notebook, 'text-orange-300 bg-orange-400/10'],
  wiki: [BookOpen, 'text-indigo-300 bg-indigo-400/10'],
  openapi: [Braces, 'text-emerald-300 bg-emerald-400/10'],
  chat: [MessagesSquare, 'text-pink-300 bg-pink-400/10'],
  docx: [FileType2, 'text-blue-300 bg-blue-400/10'],
  epub: [BookOpen, 'text-teal-300 bg-teal-400/10'],
  pptx: [Presentation, 'text-orange-300 bg-orange-400/10'],
  asciidoc: [FileCode2, 'text-lime-300 bg-lime-400/10'],
  html: [CodeXml, 'text-orange-300 bg-orange-400/10'],
  rss: [Rss, 'text-amber-300 bg-amber-400/10'],
  manpage: [SquareTerminal, 'text-lime-300 bg-lime-400/10'],
  confluence: [Database, 'text-blue-300 bg-blue-400/10'],
  notion: [Notebook, 'text-stone-200 bg-stone-400/10'],
  config: [Braces, 'text-teal-300 bg-teal-400/10'],
} as const;

export function SourceIcon({ type, className }: { type: SourceType; className?: string }) {
  const [Icon, color] = sources[type] ?? sources.docs;
  return <span aria-hidden="true" className={cn('flex size-9 shrink-0 items-center justify-center rounded-[10px]', color, className)}>
    <Icon size={18} strokeWidth={1.75} />
  </span>;
}
