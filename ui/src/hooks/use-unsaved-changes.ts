import { useEffect } from 'react';
import { useStore } from '@/lib/store';

/** Share the active editor's unsaved state with the sidebar and workspace search. */
export function useUnsavedChanges(dirty: boolean) {
  const { setDirty } = useStore();
  useEffect(() => {
    if (!dirty) return;
    setDirty(true);
    const warn = (event: BeforeUnloadEvent) => { event.preventDefault(); event.returnValue = ''; };
    window.addEventListener('beforeunload', warn);
    return () => {
      window.removeEventListener('beforeunload', warn);
      setDirty(false);
    };
  }, [dirty, setDirty]);
}
