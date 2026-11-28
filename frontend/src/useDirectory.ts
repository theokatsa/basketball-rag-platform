import { useEffect, useMemo, useState } from 'react';
import { setSeasonLength, STATS, statByKey } from './stats';
import type { FilterRule, PlayerDirectoryRow, PlayerTotals, SortDirection, SortKey } from './types';
import { loadStored, saveStored } from './utils';
import { track, withScope } from './season';
import { fetchRetry } from './useApi';

export const PAGE_SIZE = 25;

/** Which statistics the table shows: a preset, or the visitor's own pick (any number, even none). */
export type ColumnSet = 'main' | 'all' | 'custom';
type TableView = { set: ColumnSet; custom: string[]; mode: 'pergame' | 'totals' };
const VIEW_KEY = 'players-table-view';
/** The table view is remembered in this browser; anything unknown in storage falls back to the defaults. */
function storedView(): TableView {
  const v = loadStored<Partial<TableView>>(VIEW_KEY, {});
  const custom = Array.isArray(v.custom) ? v.custom.filter((k) => typeof k === 'string' && STATS.some((s) => s.key === k)) : [];
  return { set: v.set === 'all' || v.set === 'custom' ? v.set : 'main', custom, mode: v.mode === 'totals' ? 'totals' : 'pergame' };
}

/** Text columns sort A-Z first; numeric columns start with the biggest value. */
const defaultDirection = (key: SortKey): SortDirection => (key === 'name' || key === 'club' ? 'asc' : 'desc');

/** scopeKey: the season and kind of games; the lists load again when it changes. */
export function useDirectory(scopeKey = '') {
  const [players, setPlayers] = useState<PlayerDirectoryRow[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [club, setClub] = useState('');
  const [position, setPosition] = useState('');
  /** Only the season's rookies. */
  const [rookies, setRookies] = useState(false);
  const [rules, setRules] = useState<FilterRule[]>([]);
  const [sortKey, setSortKey] = useState<SortKey>('points');
  const [sortDirection, setSortDirection] = useState<SortDirection>('desc');
  const [page, setPage] = useState(1);
  const [view, setView] = useState<TableView>(storedView);
  useEffect(() => { saveStored(VIEW_KEY, view); }, [view]);
  const { mode, set: columnSet, custom: customColumns } = view;
  const setMode = (m: 'pergame' | 'totals') => setView((v) => ({ ...v, mode: m }));
  const setColumnSet = (set: ColumnSet) => setView((v) => ({ ...v, set }));
  /** A hand-picked set of columns; switches the table to it. */
  const chooseColumns = (keys: string[]) => setView((v) => ({ ...v, set: 'custom', custom: keys }));
  const [totals, setTotals] = useState<Record<number, PlayerTotals>>({});

  useEffect(() => {
    let cancelled = false;
    setError(null);  // another season: the list on screen stays until the new one arrives
    (async () => {
      try {
        const response = await track(fetchRetry(`/api${withScope('/players/directory')}`));
        if (!response.ok) throw new Error('Unable to load players from API.');
        const rows = (await response.json()) as PlayerDirectoryRow[];
        if (!cancelled) { setSeasonLength(Math.max(0, ...rows.map((r) => r.games_played ?? 0))); setPlayers(rows); }
      } catch (err) {
        if (!cancelled) setError(err instanceof Error ? err.message : 'Unknown error while loading players.');
      } finally {
        if (!cancelled) setLoading(false);
      }
    })();
    (async () => {
      try {
        const response = await track(fetchRetry(`/api${withScope('/players/totals')}`));
        if (!response.ok) return;
        const rows = (await response.json()) as PlayerTotals[];
        if (!cancelled) setTotals(Object.fromEntries(rows.map((row) => [row.player_id, row])));
      } catch { /* totals are optional; cells show a dash */ }
    })();
    return () => { cancelled = true; };
  }, [scopeKey]);

  const filtered = useMemo(() => {
    const matches = players.filter((player) => {
      if (club && player.club_full_name !== club) return false;
      if (position && !(player.position ?? '').includes(position)) return false;
      if (rookies && !player.is_rookie) return false;
      return rules.every(({ stat, op, value }) => {
        const own = statByKey(stat).get(player, totals[player.player_id]);
        return own != null && (op === 'min' ? own >= value : own <= value);
      });
    });
    const valueOf = (player: PlayerDirectoryRow): string | number | null => {
      if (sortKey === 'name') return player.full_name;
      if (sortKey === 'club') return player.club_full_name ?? '';
      const stat = statByKey(sortKey), t = totals[player.player_id];
      if (mode === 'pergame' || !stat.total) return stat.get(player, t);
      return t ? parseFloat(String(stat.total(t))) : null;
    };
    const sign = sortDirection === 'asc' ? 1 : -1;
    return matches.map((player) => ({ player, value: valueOf(player) })).sort((a, b) => {
      if (a.value == null || b.value == null) return (a.value == null ? 1 : 0) - (b.value == null ? 1 : 0); // missing values last, both ways
      return sign * (typeof a.value === 'string' ? a.value.localeCompare(b.value as string) : a.value - (b.value as number));
    }).map((entry) => entry.player);
  }, [players, totals, mode, club, position, rookies, rules, sortKey, sortDirection]);

  const pageCount = Math.max(1, Math.ceil(filtered.length / PAGE_SIZE));
  const safePage = Math.min(page, pageCount);
  const paged = useMemo(() => filtered.slice((safePage - 1) * PAGE_SIZE, safePage * PAGE_SIZE), [filtered, safePage]);
  const filterCount = (club ? 1 : 0) + (position ? 1 : 0) + (rookies ? 1 : 0) + rules.length;

  useEffect(() => { setPage(1); }, [mode, club, position, rookies, rules, sortKey, sortDirection]);

  const sortBy = (key: SortKey) => {
    if (sortKey === key) setSortDirection((d) => (d === 'asc' ? 'desc' : 'asc'));
    else { setSortKey(key); setSortDirection(defaultDirection(key)); }
  };
  const clearFilters = () => { setClub(''); setPosition(''); setRookies(false); setRules([]); };
  /** A quick view: everyone (or only the rookies), sorted by one statistic (highest first), with only these filters. */
  const applyView = (sort: SortKey, viewRules: Omit<FilterRule, 'id'>[] = [], only: { rookies?: boolean } = {}) => {
    clearFilters();
    setRookies(!!only.rookies);
    setRules(viewRules.map((r, i) => ({ ...r, id: i + 1 })));
    setSortKey(sort); setSortDirection('desc'); setPage(1);
  };
  /** The directory as it first opens: no filters, sorted by points, first page. The table view (columns, per game or totals) is kept. */
  const reset = () => { clearFilters(); setSortKey('points'); setSortDirection('desc'); setPage(1); };

  return { applyView, players, loading, error, club, setClub, position, setPosition, rookies, setRookies, rules, setRules, sortKey, sortDirection, sortBy, page: safePage, setPage, pageCount, filtered, paged, filterCount, clearFilters, reset, columnSet, setColumnSet, customColumns, chooseColumns, mode, setMode, totals };
}

export type DirectoryState = ReturnType<typeof useDirectory>;
