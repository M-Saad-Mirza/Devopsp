import { useCallback, useEffect, useRef, useState } from 'react';
import { errorText } from './api';
export function useResource<T>(loader: () => Promise<T>, dependencies: unknown[] = []) {
  const [data, setData] = useState<T | null>(null),
    [loading, setLoading] = useState(true),
    [error, setError] = useState('');
  const loaderRef = useRef(loader);
  loaderRef.current = loader;
  const sequence = useRef(0);
  const refresh = useCallback(async () => {
    const ticket = ++sequence.current;
    setLoading(true);
    setError('');
    try {
      const result = await loaderRef.current();
      if (ticket === sequence.current) setData(result);
    } catch (e) {
      if (ticket === sequence.current) setError(errorText(e));
    } finally {
      if (ticket === sequence.current) setLoading(false);
    }
  }, []);
  useEffect(() => {
    setData(null);
    void refresh();
    return () => {
      sequence.current++;
    };
  }, [refresh, ...dependencies]);
  return { data, loading, error, refresh, setData };
}
export const dateTime = (value?: string) =>
  value
    ? new Intl.DateTimeFormat(undefined, {
        month: 'short',
        day: 'numeric',
        hour: 'numeric',
        minute: '2-digit',
      }).format(new Date(value))
    : '—';
export const shortDate = (value?: string) =>
  value
    ? new Intl.DateTimeFormat(undefined, {
        month: 'short',
        day: 'numeric',
        year: 'numeric',
      }).format(new Date(value))
    : '—';
export const roleName = (role: string) =>
  ({ admin: 'Administrator', pm: 'Project manager', employee: 'Employee' })[role] || role;
export const humanize = (value: string) =>
  value.replace(/[_-]/g, ' ').replace(/^./, (s) => s.toUpperCase());
