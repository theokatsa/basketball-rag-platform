import { useEffect, useState } from 'react';
import { track, useScopeKey, withScope } from './season';

const cache = new Map<string, Promise<unknown>>();

/**
 * fetch, asked again (twice, after a short wait) when the server fails (5xx) or the network drops: the database
 * connection blips now and then, and one failed request should not blank a page. Answers like 404 return at once.
 */
export async function fetchRetry(input: string, init?: RequestInit, tries = 3): Promise<Response> {
  for (let attempt = 1; ; attempt += 1) {
    try {
      const response = await fetch(input, init);
      if (response.status < 500 || attempt >= tries) return response;
    } catch (error) {
      if (attempt >= tries) throw error;
    }
    await new Promise((done) => setTimeout(done, 400 * attempt));
  }
}

/** GET once per page load and share the result between pages; the season scope is part of the key. */
function load<T>(path: string): Promise<T> {
  const url = withScope(path);
  let request = cache.get(url) as Promise<T> | undefined;
  if (!request) {
    request = fetchRetry(`/api${url}`).then(async (response) => {
      if (!response.ok) throw new Error('Unable to load this data from the API.');
      return (await response.json()) as T;
    });
    request.catch(() => cache.delete(url));
    cache.set(url, request);
    track(request);
  }
  return request;
}
/** Forget an answer that changed, so the next page asks again. */
export const forget = (start: string) => { for (const key of cache.keys()) if (key.startsWith(start)) cache.delete(key); };

/**
 * A null path loads nothing yet. Loads again when the season or the kind of games changes, and keeps
 * showing the last season's answer for the same path until the new one arrives (no empty flash).
 */
export function useApi<T>(path: string | null): { data: T | null; error: string | null } {
  const scope = useScopeKey();
  const [state, setState] = useState<{ path: string | null; scope: string; data: T | null; error: string | null }>({ path, scope, data: null, error: null });
  useEffect(() => {
    if (path == null) return;
    let cancelled = false;
    load<T>(path)
      .then((data) => { if (!cancelled) setState({ path, scope, data, error: null }); })
      .catch((err: Error) => { if (!cancelled) setState({ path, scope, data: null, error: err.message }); });
    return () => { cancelled = true; };
  }, [path, scope]);
  if (state.path !== path) return { data: null, error: null };
  return state.scope === scope ? state : { data: state.data, error: null };
}

/** POST/PUT/DELETE with JSON; throws the server's own message. */
export async function send<T>(method: string, path: string, body?: unknown): Promise<T> {
  const response = await fetch(`/api${withScope(path)}`, { method, headers: body === undefined ? undefined : { 'Content-Type': 'application/json' }, body: body === undefined ? undefined : JSON.stringify(body) });
  if (!response.ok) {
    const detail = ((await response.json().catch(() => null)) as { detail?: unknown } | null)?.detail;
    throw new Error(typeof detail === 'string' ? detail : 'The request failed. Check the values and try again.');
  }
  return (response.status === 204 ? undefined : await response.json()) as T;
}
