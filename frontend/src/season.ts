import { useEffect, useState, useSyncExternalStore } from 'react';

/**
 * Which season, and which games of it, the whole site shows.
 *
 * Kept in the address (`?season=2023-24&type=playoffs#games`), so a link or a reload keeps it. With
 * nothing in the address the API answers for its current season's regular season, so the site works
 * before /seasons has loaded. Every API request carries the scope (see `withScope`).
 */
export type GameKind = 'regular' | 'playoffs' | 'playin';
export type Scope = { season: string | null; kind: GameKind };
export type SeasonInfo = { season: string; current: boolean; shots: boolean; all_star_break: [string, string] | null; kinds: { key: GameKind; label: string; games: number }[] };
export type SeasonList = { current: string; seasons: SeasonInfo[] };

export const KIND_LABEL: Record<GameKind, string> = { regular: 'Regular season', playoffs: 'Playoffs', playin: 'Play-in' };
// The site offers the regular season and the playoffs; play-in games show only on the players who played them.
const KINDS: GameKind[] = ['regular', 'playoffs'];

function read(): Scope {
  const params = new URLSearchParams(window.location.search);
  const season = params.get('season');
  const kind = params.get('type') as GameKind | null;
  return { season: season && /^\d{4}-\d{2}$/.test(season) ? season : null, kind: kind && KINDS.includes(kind) ? kind : 'regular' };
}

let scope = read();
const listeners = new Set<() => void>();
const notify = () => listeners.forEach((l) => l());
window.addEventListener('popstate', () => {
  const next = read();
  if (next.season !== scope.season || next.kind !== scope.kind) { scope = next; notify(); }
});

/** The scope as query parameters, '' for the default (current season, regular season). */
export function scopeQuery(s: Scope = scope): string {
  const params = new URLSearchParams();
  if (s.season) params.set('season', s.season);
  if (s.kind !== 'regular') params.set('type', s.kind);
  return params.toString();
}

/** An API path with the scope added: /games -> /games?season=2023-24&type=playoffs. */
export function withScope(path: string, s: Scope = scope): string {
  const query = scopeQuery(s);
  return query ? `${path}${path.includes('?') ? '&' : '?'}${query}` : path;
}

export function getScope(): Scope { return scope; }

/*
 * Changing the season does not reload or remount anything: pages keep what they show and load the new
 * season beside it. `track` counts those loads, and `switching` is true from a change until they are
 * done, so the page can fade a little meanwhile instead of flashing empty.
 */
let pending = 0;
let switching = false;
const busyListeners = new Set<() => void>();
const busyNotify = () => busyListeners.forEach((l) => l());
export function track<T>(request: Promise<T>): Promise<T> {
  pending += 1;
  busyNotify();
  const done = () => { pending -= 1; if (pending <= 0) { pending = 0; switching = false; } busyNotify(); };
  request.then(done, done);
  return request;
}
const subscribeBusy = (listener: () => void) => { busyListeners.add(listener); return () => { busyListeners.delete(listener); }; };
/** True while the page is loading the season just chosen. */
export function useSwitching(): boolean { return useSyncExternalStore(subscribeBusy, () => switching); }

/** current: the season the site opens on; choosing it removes the season from the address. */
/**
 * Home and the Analysis pages always show the current regular season, with no picker: opening one
 * resets the choice (the page the visitor came from keeps it in its own address, so Back restores it).
 */
export const CURRENT_ONLY = ['home', 'explorer', 'shotlab', 'young', 'projections', 'form', 'lineup'];
export function resetScope() { setScope({ season: null, kind: 'regular' }, undefined, true); }

/** quiet: no fading, for a reset that comes with opening another page. */
export function setScope(next: Scope, current?: string, quiet = false) {
  const clean: Scope = { season: next.season && next.season !== current ? next.season : null, kind: next.kind };
  if (clean.season === scope.season && clean.kind === scope.kind) return;
  scope = clean;
  const query = scopeQuery(clean);
  // replaceState: the address keeps the choice for links and reloads, without a history entry per click.
  window.history.replaceState(window.history.state, '', `${window.location.pathname}${query ? `?${query}` : ''}${window.location.hash}`);
  switching = !quiet;
  busyNotify();
  notify();
  // Loads start on the next render; if none does (nothing on the page depends on the season), stop fading.
  window.setTimeout(() => { if (pending === 0 && switching) { switching = false; busyNotify(); } }, 400);
}

const subscribe = (listener: () => void) => { listeners.add(listener); return () => { listeners.delete(listener); }; };
/** Re-renders when the scope changes. */
export function useScope(): Scope { return useSyncExternalStore(subscribe, getScope); }
/** A string that changes with the scope, for keys and effect dependencies. */
export function useScopeKey(): string { const s = useScope(); return `${s.season ?? ''}|${s.kind}`; }

let seasonList: Promise<SeasonList> | null = null;
function loadSeasons(): Promise<SeasonList> {
  seasonList ??= fetch('/api/seasons').then(async (r) => {
    if (!r.ok) throw new Error('Unable to load the seasons.');
    return (await r.json()) as SeasonList;
  });
  seasonList.catch(() => { seasonList = null; });
  return seasonList;
}

/** The seasons on the site; null while loading or when the API is offline. */
export function useSeasons(): SeasonList | null {
  const [list, setList] = useState<SeasonList | null>(null);
  useEffect(() => { let on = true; loadSeasons().then((l) => { if (on) setList(l); }).catch(() => undefined); return () => { on = false; }; }, []);
  return list;
}

export type ScopeView = {
  season: string;
  kind: GameKind;
  /** "2025-26", "2024-25 playoffs", "2023-24 play-in". */
  label: string;
  /** "2025-26 regular season", "2024-25 playoffs". */
  long: string;
  isCurrent: boolean;
  /** The current season's regular season: what the site opens on. */
  isDefault: boolean;
  regular: boolean;
  info: SeasonInfo | null;
  list: SeasonList | null;
};

/** The scope with its season resolved (the current one while the address names none). */
export function useSeasonView(): ScopeView {
  const s = useScope();
  const list = useSeasons();
  const current = list?.current ?? '2025-26';
  const season = s.season ?? current;
  const kindText = s.kind === 'regular' ? '' : ` ${KIND_LABEL[s.kind].toLowerCase()}`;
  return {
    season, kind: s.kind, label: `${season}${kindText}`, long: `${season} ${s.kind === 'regular' ? 'regular season' : KIND_LABEL[s.kind].toLowerCase()}`,
    isCurrent: season === current, isDefault: season === current && s.kind === 'regular', regular: s.kind === 'regular',
    info: list?.seasons.find((x) => x.season === season) ?? null, list,
  };
}
