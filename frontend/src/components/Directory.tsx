import { useCallback, useEffect, useId, useLayoutEffect, useMemo, useRef, useState } from 'react';
import type { FormEvent, KeyboardEvent, ReactNode, RefObject } from 'react';
import { createPortal } from 'react-dom';
import { useApp } from '../AppContext';
import { useApi } from '../useApi';
import { formatStat, minGames, POSITIONS, qualifies, STATS, statByKey } from '../stats';
import type { StatDef } from '../stats';
import { PAGE_SIZE } from '../useDirectory';
import type { ColumnSet, DirectoryState } from '../useDirectory';
import { teamVars } from '../teamColors';
import { plain } from '../utils';
import type { FilterRule, PlayerDirectoryRow, PlayerTotals, SortKey } from '../types';
import { Avatar } from './Avatar';
import { RookieTag, RowActions, Segmented, TeamLogo } from './Common';
import { Dropdown, StatSelect, TeamSelect } from './Dropdown';
import { ChevronIcon, CloseIcon, SearchIcon } from './Icons';
import { Pagination } from './Pagination';
import { PlayerLink } from './PlayerLink';
import { SeasonPicker } from './SeasonPicker';

const MAIN = ['games_played', 'minutes', 'points', 'rebounds', 'assists', 'fg', 'three', 'ft'];
const DETAILED = ['games_played', 'minutes', 'points', 'rebounds', 'oreb', 'dreb', 'assists', 'turnovers', 'steals', 'blocks', 'pf', 'fg', 'three', 'ft', 'threes', 'ts', 'efg', 'usage', 'ast_pct', 'dfg_diff', 'off_rating', 'def_rating', 'net_rating', 'plus_minus', 'production', 'double_doubles', 'age'];

/** Every statistic in one fixed order, so hand-picked columns always line up the same way. */
const ORDER = [...DETAILED, ...STATS.map((s) => s.key).filter((k) => !DETAILED.includes(k))];
const GROUPS = [...new Set(ORDER.map((k) => statByKey(k).group))];
const sameKeys = (a: string[], b: string[]) => a.length === b.length && a.every((k) => b.includes(k));
/** The statistic columns for a table view. */
const columnKeys = (set: ColumnSet, custom: string[]) => (set === 'all' ? DETAILED : set === 'custom' ? ORDER.filter((k) => custom.includes(k)) : MAIN);

type Rule = Omit<FilterRule, 'id'>;
/** One click: sort by a statistic among regular players, with a filter or two. Minimums follow the season's length. */
const VIEWS: { key: string; label: string; badge: string; sort: SortKey; rules?: () => Rule[]; rookies?: boolean }[] = [
  { key: 'scorers', badge: 'PTS', label: 'Top scorers', sort: 'points' },
  { key: 'playmakers', badge: 'AST', label: 'Playmakers', sort: 'assists' },
  { key: 'rebounders', badge: 'REB', label: 'Rebounders', sort: 'rebounds' },
  { key: 'rim', badge: 'BLK', label: 'Rim protectors', sort: 'blocks' },
  { key: 'hawks', badge: 'STL', label: 'Ball hawks', sort: 'steals' },
  { key: 'shooters', badge: '3P%', label: 'Sharpshooters', sort: 'three', rules: () => [{ stat: 'threes', op: 'min', value: 1.5 }] },
  { key: 'young', badge: 'U23', label: 'Under 23', sort: 'points', rules: () => [{ stat: 'age', op: 'max', value: 22 }] },
  { key: 'rookies', badge: 'ROY', label: 'Rookies', sort: 'points', rookies: true },
];
const viewRules = (v: (typeof VIEWS)[number]): Rule[] => [{ stat: 'games_played', op: 'min', value: minGames(20) }, ...(v.rules?.() ?? [])];

/** Shown as a count or an age, not a quality: no medals. */
const NEUTRAL = new Set(['games_played', 'minutes', 'age']);

/** Shooting totals read "made/attempted" (693/1457), so their column needs more room than a single number. */
const isFraction = (s: StatDef, totalsMode: boolean) => totalsMode && !!s.total && s.suffix === '%';
/** Column widths in pixels; a cell's value (and its medal) always fits inside its own column. */
const STAT_WIDTH = 68, FRACTION_WIDTH = 88;
const statWidth = (s: StatDef, totalsMode: boolean) => (isFraction(s, totalsMode) ? FRACTION_WIDTH : STAT_WIDTH);
const PEEK = ['points', 'rebounds', 'assists', 'ts'];
type Standing = { rank: number; share: number };

/**
 * Where a player stands in a statistic among regular players (the season's games minimum) with enough
 * attempts: rank 1 is the league's best (ties share a rank), share 0 the worst, 1 the best. null when
 * the player does not qualify.
 */
function useStanding(players: PlayerDirectoryRow[], totals: Record<number, PlayerTotals>, totalsMode: boolean) {
  return useMemo(() => {
    const pool = players.filter((p) => (p.games_played ?? 0) >= minGames(20));
    const regular = new Set(pool.map((p) => p.player_id));
    const sorted = new Map<string, number[]>();
    const valueOf = (s: StatDef, p: PlayerDirectoryRow) => {
      const t = totals[p.player_id];
      return totalsMode && s.total ? (t ? parseFloat(String(s.total(t))) : null) : s.get(p, t);
    };
    return (s: StatDef, p: PlayerDirectoryRow): Standing | null => {
      if (NEUTRAL.has(s.key) || !regular.has(p.player_id) || !qualifies(s, totals[p.player_id])) return null;
      const v = valueOf(s, p);
      if (v == null || !Number.isFinite(v)) return null;
      let list = sorted.get(s.key);
      if (!list) {
        list = pool.filter((o) => qualifies(s, totals[o.player_id])).map((o) => valueOf(s, o)).filter((x): x is number => x != null && Number.isFinite(x)).sort((a, b) => a - b);
        sorted.set(s.key, list);
      }
      if (!list.length) return null;
      const worse = s.lowerIsBetter ? list.filter((x) => x > v).length : list.filter((x) => x < v).length;
      const better = s.lowerIsBetter ? list.filter((x) => x < v).length : list.filter((x) => x > v).length;
      return { rank: better + 1, share: worse / list.length };
    };
  }, [players, totals, totalsMode]);
}

const MEDALS = ['gold', 'silver', 'bronze'];
const ORDINAL = ['1st', '2nd', '3rd'];
/** Gold, silver and bronze for the league's top three; red for the worst 1%. */
const mark = (st: Standing | null): { className: string; title: string } | null => {
  if (!st) return null;
  if (st.rank <= 3) return { className: `medal ${MEDALS[st.rank - 1]}`, title: `${ORDINAL[st.rank - 1]} in the league` };
  if (st.share < 0.01) return { className: 'worst', title: 'In the league\'s worst 1%' };
  return null;
};
const standing = (st: Standing | null) => (!st ? '' : st.rank <= 3 ? `${ORDINAL[st.rank - 1]} in league` : st.share >= 0.5 ? `Top ${Math.max(1, Math.round((1 - st.share) * 100))}%` : `Bottom ${Math.max(1, Math.round(st.share * 100))}%`);

/** The colour of a standing under a number in the preview card: medals, the top tenth, the bottom tenth. */
const rankTone = (st: Standing | null) => (!st ? 'none' : st.rank <= 3 ? `medal ${MEDALS[st.rank - 1]}` : st.share >= 0.9 ? 'hot' : st.share < 0.1 ? 'cold' : '');

/** A small card beside the name on hover or focus: who the player is and four key numbers. */
function Peek({ player, totals, anchor, rankOf }: { player: PlayerDirectoryRow; totals?: PlayerTotals; anchor: DOMRect; rankOf: (s: StatDef, p: PlayerDirectoryRow) => Standing | null }) {
  const width = 340;
  // Placed by its real height once drawn, so a long team name never pushes it off screen.
  const card = useRef<HTMLDivElement>(null);
  const [height, setHeight] = useState(214);
  useLayoutEffect(() => { if (card.current) setHeight(card.current.offsetHeight); }, [player]);
  const left = Math.min(anchor.right + 12, window.innerWidth - width - 12);
  const top = Math.max(76, Math.min(anchor.top + anchor.height / 2 - height / 2, window.innerHeight - height - 12));
  const age = statByKey('age').get(player, totals);
  return createPortal(
    <div ref={card} className="peek" role="tooltip" style={{ left, top, width, ...teamVars(player.club_team_id) }}>
      <div className="peek-top">
        <Avatar key={player.nba_player_id} name={player.full_name} nbaPlayerId={player.nba_player_id} className="player-thumb peek-photo" />
        <div><b>{player.full_name}</b><small><TeamLogo teamId={player.club_team_id} size={18} />{[player.club_full_name, player.position, age != null && `${age} years old`, player.is_rookie && 'rookie'].filter(Boolean).join(' · ')}</small></div>
      </div>
      <dl className="peek-stats">
        {PEEK.map((k) => { const s = statByKey(k), st = rankOf(s, player); return <div key={k}><dt>{s.short}</dt><dd>{formatStat(s, s.get(player, totals))}</dd><small className={`peek-rank ${rankTone(st)}`}>{standing(st) || '–'}</small></div>; })}
      </dl>
      <p className="peek-foot">{player.games_played ?? 0} games, {(player.minutes ?? 0).toFixed(1)} minutes a game · click to open</p>
    </div>,
    document.body,
  );
}

function SortHeader({ dir, column, label, title, left }: { dir: DirectoryState; column: SortKey; label: string; title?: string; left?: boolean }) {
  const active = dir.sortKey === column;
  return (
    <th scope="col" title={title} aria-sort={active ? (dir.sortDirection === 'asc' ? 'ascending' : 'descending') : 'none'} className={`${active ? 'sorted' : ''} ${left ? 'left' : ''}`}>
      <button type="button" className="sort-heading" onClick={() => dir.sortBy(column)}>
        {label}<span className="sort-arrow" aria-hidden="true">{active ? (dir.sortDirection === 'asc' ? '▲' : '▼') : '▼'}</span>
      </button>
    </th>
  );
}

/** "Points at least 20": one line at a time, stacked in the side panel. */
function FilterBuilder({ dir }: { dir: DirectoryState }) {
  const [stat, setStat] = useState('points');
  const [op, setOp] = useState<'min' | 'max'>('min');
  const [value, setValue] = useState('');
  const def = statByKey(stat);
  const number = Number(value.replace(',', '.'));
  const valid = value.trim() !== '' && Number.isFinite(number);
  const add = (e: FormEvent) => {
    e.preventDefault();
    if (!valid) return;
    dir.setRules((rules) => [...rules.filter((r) => r.stat !== stat || r.op !== op), { id: Date.now(), stat, op, value: number }]);
    setValue('');
  };
  return (
    <form className="fp-builder" onSubmit={add}>
      <StatSelect label="Statistic" value={stat} onChange={setStat} />
      <div className="fp-builder-row">
        <Dropdown label="Condition" value={op} options={[{ value: 'min', label: 'at least' }, { value: 'max', label: 'at most' }]} onChange={(v) => setOp(v as 'min' | 'max')} />
        <span className="rule-value"><input className="control-input" inputMode="decimal" aria-label={`Value for ${def.label}`} placeholder="Value" value={value} onChange={(e) => setValue(e.target.value)} />{def.suffix && <i>{def.suffix}</i>}</span>
      </div>
      <button type="submit" className="ghost-button" disabled={!valid}>Add filter</button>
    </form>
  );
}

/** The quick views: the first group of the filter panel, as a grid of tiles. */
function QuickViews({ dir }: { dir: DirectoryState }) {
  const active = VIEWS.find((v) => dir.sortKey === v.sort && dir.sortDirection === 'desc' && !dir.club && !dir.position && !!v.rookies === dir.rookies
    && JSON.stringify(dir.rules.map(({ stat, op, value }) => ({ stat, op, value }))) === JSON.stringify(viewRules(v)));
  return (
    <div className="fp-group">
      <h3>Quick views</h3>
      <div className="qv-tiles">
        {VIEWS.map((v) => (
          <button type="button" key={v.key} className={active === v ? 'on' : ''} aria-pressed={active === v} onClick={() => dir.applyView(v.sort, viewRules(v), { rookies: v.rookies })}>
            <i aria-hidden="true">{v.badge}</i><span>{v.label}</span>
          </button>
        ))}
      </div>
    </div>
  );
}

/**
 * Main stats, All stats or Custom. Custom opens a picker for any statistics, from one to all of them
 * (or none: then only the sorted one shows). Ticks apply at once; a whole group toggles from its heading.
 */
function ColumnControls({ dir, shown }: { dir: DirectoryState; shown: string[] }) {
  const [open, setOpen] = useState(false);
  const [query, setQuery] = useState('');
  const root = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (!open) return;
    const close = (e: MouseEvent) => { if (!root.current?.contains(e.target as Node)) setOpen(false); };
    const escape = (e: globalThis.KeyboardEvent) => { if (e.key === 'Escape') { setOpen(false); root.current?.querySelector<HTMLButtonElement>('.segment.active')?.focus(); } };
    document.addEventListener('mousedown', close);
    document.addEventListener('keydown', escape);
    return () => { document.removeEventListener('mousedown', close); document.removeEventListener('keydown', escape); };
  }, [open]);
  useEffect(() => { if (!open) setQuery(''); }, [open]);
  const choose = (set: ColumnSet) => {
    if (set !== 'custom') { dir.setColumnSet(set); setOpen(false); return; }
    // Custom starts from what is on screen; pressing it again shows or hides the picker.
    if (dir.columnSet !== 'custom') { dir.chooseColumns(shown); setOpen(true); } else setOpen(!open);
  };
  const chosen = new Set(shown);
  const pick = (keys: Set<string>) => {
    const list = ORDER.filter((k) => keys.has(k));
    if (sameKeys(list, MAIN)) dir.setColumnSet('main');
    else if (sameKeys(list, DETAILED)) dir.setColumnSet('all');
    else dir.chooseColumns(list);
  };
  const toggle = (key: string) => { const next = new Set(chosen); if (next.has(key)) next.delete(key); else next.add(key); pick(next); };
  const toggleGroup = (keys: string[]) => { const next = new Set(chosen); const all = keys.every((k) => next.has(k)); keys.forEach((k) => (all ? next.delete(k) : next.add(k))); pick(next); };
  const term = query.trim().toLowerCase();
  const matches = (k: string) => { const s = statByKey(k); return !term || `${s.label} ${s.short}`.toLowerCase().includes(term); };
  return (
    <div className={`cp ${open ? 'open' : ''}`} ref={root}>
      <Segmented label="Columns" value={dir.columnSet} options={[['main', 'Main stats'], ['all', 'All stats'], ['custom', dir.columnSet === 'custom' ? `Custom · ${shown.length}` : 'Custom']]} onChange={choose} />
      {open && (
        <div className="cp-pop" role="dialog" aria-label="Choose the statistics to show">
          <div className="cp-head">
            <div><b>Statistics to show</b><small>{shown.length ? `${shown.length} of ${ORDER.length} chosen` : 'None chosen: only the sorted statistic shows'}</small></div>
            <div className="cp-presets">
              <button type="button" onClick={() => dir.setColumnSet('main')}>Main</button>
              <button type="button" onClick={() => dir.setColumnSet('all')}>All</button>
              <button type="button" onClick={() => dir.chooseColumns([])}>Clear</button>
            </div>
          </div>
          <div className="search-field"><SearchIcon /><input autoFocus className="control-input" placeholder="Search statistics" aria-label="Search statistics" value={query} onChange={(e) => setQuery(e.target.value)} /></div>
          <div className="cp-groups">
            {GROUPS.map((g) => {
              const keys = ORDER.filter((k) => statByKey(k).group === g);
              const visible = keys.filter(matches);
              if (!visible.length) return null;
              const count = keys.filter((k) => chosen.has(k)).length;
              return (
                <fieldset key={g} className="cp-group">
                  <legend>
                    <button type="button" className="cp-group-toggle" aria-pressed={count === keys.length} onClick={() => toggleGroup(keys)} title={count === keys.length ? `Remove all ${g.toLowerCase()} columns` : `Add all ${g.toLowerCase()} columns`}>
                      <span className={`cp-tick ${count === keys.length ? 'all' : count ? 'some' : ''}`} aria-hidden="true" />{g}<small>{count}/{keys.length}</small>
                    </button>
                  </legend>
                  <div className="cp-items">
                    {visible.map((k) => {
                      const st = statByKey(k);
                      return (
                        <label key={k} className={chosen.has(k) ? 'on' : ''}>
                          <input type="checkbox" checked={chosen.has(k)} onChange={() => toggle(k)} />
                          <b>{st.short}</b><span>{st.label}</span>{dir.sortKey === k && !chosen.has(k) && <em title="Shown while the table is sorted by it">sorted</em>}
                        </label>
                      );
                    })}
                  </div>
                </fieldset>
              );
            })}
            {!ORDER.some(matches) && <p className="cp-none">No statistic matches “{query}”.</p>}
          </div>
        </div>
      )}
    </div>
  );
}

/** Every filter in use, above the table, each removable on its own: visible even when the filter panel is folded away. */
function ActiveFilters({ dir }: { dir: DirectoryState }) {
  if (!dir.filterCount) return null;
  const chip = (key: string, text: ReactNode, remove: () => void, label: string) => (
    <button type="button" className="rule-chip" key={key} aria-label={`Remove filter: ${label}`} onClick={remove}>{text}<CloseIcon /></button>
  );
  return (
    <div className="pt-filters" aria-label="Filters in use">
      {dir.club && chip('club', <>Team <b>{dir.club}</b></>, () => dir.setClub(''), 'team')}
      {dir.position && chip('pos', <>Position <b>{dir.position}s</b></>, () => dir.setPosition(''), 'position')}
      {dir.rookies && chip('rookies', <><b>Rookies</b> only</>, () => dir.setRookies(false), 'rookies only')}
      {dir.rules.map((r) => { const s = statByKey(r.stat); return chip(`r${r.id}`, <>{s.label} {r.op === 'min' ? '≥' : '≤'} <b>{r.value}{s.suffix}</b></>, () => dir.setRules((rules) => rules.filter((x) => x.id !== r.id)), s.label); })}
      {dir.filterCount > 1 && <button type="button" className="link-button" onClick={dir.clearFilters}>Clear all</button>}
    </div>
  );
}

/** The matched part of a name in bold; accents are ignored when matching. */
function Highlight({ name, term }: { name: string; term: string }) {
  const flat = plain(name), at = term ? flat.indexOf(term) : -1;
  if (at < 0 || flat.length !== name.length) return <>{name}</>;
  return <>{name.slice(0, at)}<mark>{name.slice(at, at + term.length)}</mark>{name.slice(at + term.length)}</>;
}

const SUGGESTIONS = 30;
/**
 * The name search: a lookup, not a filter. Typing opens a list of matching players of the season (photo, name,
 * team, age), whatever the table's filters; the table itself never changes. Arrow keys and Enter, or a click,
 * open a profile; Escape closes the list, and again clears the search.
 */
function PlayerSearch({ dir, onOpen, inputRef }: { dir: DirectoryState; onOpen: (playerId: number) => void; inputRef: RefObject<HTMLInputElement> }) {
  const [query, setQuery] = useState('');
  const [open, setOpen] = useState(false);
  const listRef = useRef<HTMLUListElement>(null);
  const [active, setActive] = useState(-1);
  const listId = useId();
  const term = plain(query.trim());
  const matches = useMemo(() => {
    if (!term) return [];
    // Names that start with the search first (first or last name), then names that contain it.
    const score = (p: PlayerDirectoryRow) => { const n = plain(p.full_name); return n.startsWith(term) ? 0 : n.split(/[\s-]+/).some((w) => w.startsWith(term)) ? 1 : n.includes(term) ? 2 : 3; };
    return dir.players.map((p) => ({ p, s: score(p) })).filter((x) => x.s < 3)
      .sort((a, b) => a.s - b.s || Number(b.p.is_active) - Number(a.p.is_active) || (b.p.minutes ?? 0) - (a.p.minutes ?? 0)).map((x) => x.p);
  }, [dir.players, term]);
  const shown = matches.slice(0, SUGGESTIONS);
  useEffect(() => { setActive(-1); listRef.current?.scrollTo({ top: 0 }); }, [term]);
  useEffect(() => { if (active >= 0) listRef.current?.children[active]?.scrollIntoView({ block: 'nearest' }); }, [active]);
  const go = (p: PlayerDirectoryRow) => { setOpen(false); inputRef.current?.blur(); onOpen(p.player_id); };
  const onKey = (e: KeyboardEvent<HTMLInputElement>) => {
    if (e.key === 'Escape') { if (open && term) { e.preventDefault(); setOpen(false); } else if (query) setQuery(''); return; }
    if (!shown.length) return;
    if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
      e.preventDefault(); setOpen(true);
      setActive((i) => (e.key === 'ArrowDown' ? (i + 1) % shown.length : (i <= 0 ? shown.length : i) - 1));
    } else if (e.key === 'Enter') {
      e.preventDefault();
      if (open && active >= 0) go(shown[active]); else if (shown.length === 1) go(shown[0]); else setOpen(false);
    }
  };
  const expanded = open && term !== '';
  return (
    <div className={`search-field ph-search ${expanded ? 'open' : ''}`}>
      <SearchIcon />
      <input ref={inputRef} value={query} onChange={(e) => { setQuery(e.target.value); setOpen(true); }} onFocus={() => setOpen(true)} onBlur={() => setOpen(false)} onKeyDown={onKey}
        placeholder={`Find a player among ${dir.players.length.toLocaleString('en-US')}`} className="control-input" autoComplete="off" spellCheck={false}
        role="combobox" aria-label="Search players by name" aria-keyshortcuts="/" aria-expanded={expanded} aria-controls={listId} aria-autocomplete="list" aria-activedescendant={expanded && active >= 0 ? `${listId}-${active}` : undefined} />
      {query ? <button type="button" className="ph-clear" aria-label="Clear the search" onMouseDown={(e) => e.preventDefault()} onClick={() => { setQuery(''); inputRef.current?.focus(); }}><CloseIcon /></button>
        : <kbd className="ph-kbd" title="Press / to search" aria-hidden="true">/</kbd>}
      {expanded && (
        <div className="ps-pop">
          <ul id={listId} ref={listRef} role="listbox" aria-label="Matching players">
            {shown.map((p, i) => {
              const age = statByKey('age').get(p, dir.totals[p.player_id]);
              return (
                <li key={p.player_id} id={`${listId}-${i}`} role="option" aria-selected={i === active} className={i === active ? 'active' : ''} style={teamVars(p.club_team_id)}
                  onMouseDown={(e) => e.preventDefault()} onMouseEnter={() => setActive(i)} onClick={() => go(p)}>
                  <Avatar key={p.nba_player_id} name={p.full_name} nbaPlayerId={p.nba_player_id} className="player-thumb" />
                  <span className="ps-text">
                    <b><Highlight name={p.full_name} term={term} /></b>
                    <small><TeamLogo teamId={p.club_team_id} size={16} />{p.club_full_name ?? 'No team'}{age != null && <> · {age} years old</>}</small>
                  </span>
                  <ChevronIcon />
                </li>
              );
            })}
            {!shown.length && <li className="ps-none" role="presentation">No player called “{query.trim()}”</li>}
          </ul>
          {matches.length > SUGGESTIONS && <p className="ps-foot">The first {SUGGESTIONS} of {matches.length} players: keep typing to narrow the list</p>}
        </div>
      )}
    </div>
  );
}

type Ranking = { items: { player_id: number; viewers: number }[] };

/** The players opened by the most people today (the week when today is quiet), and the visitor's shortlist. */
function PlayersStrip() {
  const { byId, open, go, user, favoriteIds } = useApp();
  const today = useApi<Ranking>('/audience/players?view=most&days=1&limit=6');
  const week = useApi<Ranking>(today.data && today.data.items.length < 6 ? '/audience/players?view=most&days=7&limit=6' : null);
  const ranking = today.data && today.data.items.length >= 6 ? today.data : week.data ?? today.data;
  const list = (ranking?.items ?? []).flatMap((item) => { const p = byId.get(item.player_id); return p ? [p] : []; });
  const saved = favoriteIds.map((id) => byId.get(id)).filter((p) => p != null).slice(0, 3);
  return (
    <div className="ph-strip">
      {list.length > 0 && (
        <div className="ph-searched">
          <span className="ph-label">Most searched {ranking === today.data ? 'today' : 'this week'}</span>
          <div className="ph-chips">
            {list.map((p) => (
              <button type="button" key={p.player_id} className="ph-chip" style={teamVars(p.club_team_id)} onClick={() => open(p.player_id)}>
                <Avatar key={p.nba_player_id} name={p.full_name} nbaPlayerId={p.nba_player_id} className="player-thumb" /><b>{p.full_name}</b><small>{p.club}</small>
              </button>
            ))}
          </div>
        </div>
      )}
      {user
        ? <button type="button" className="ph-shortlist" onClick={() => go('shortlist')}>
            <span className="ph-stack" aria-hidden="true">{saved.map((p) => <Avatar key={p.player_id} name={p.full_name} nbaPlayerId={p.nba_player_id} className="player-thumb" />)}</span>
            <span><b>Your shortlist</b><small>{favoriteIds.length} {favoriteIds.length === 1 ? 'player' : 'players'}</small></span><ChevronIcon />
          </button>
        : <button type="button" className="ph-shortlist" onClick={() => go('login')}><span><b>Keep a shortlist</b><small>Sign in to save players</small></span><ChevronIcon /></button>}
    </div>
  );
}

export function Directory({ dir, onOpen }: { dir: DirectoryState; onOpen: (playerId: number) => void }) {
  const totalsMode = dir.mode === 'totals';
  // A sort by a statistic the table does not show (a quick view by blocks) adds that column.
  const base = columnKeys(dir.columnSet, dir.customColumns);
  const columns = [...base, ...(dir.sortKey !== 'name' && dir.sortKey !== 'club' && !base.includes(dir.sortKey) ? [dir.sortKey] : [])].map(statByKey);
  const tableRef = useRef<HTMLDivElement>(null);
  const searchRef = useRef<HTMLInputElement>(null);
  // Statistic columns keep one width whatever their number. When they fit, an empty column after them takes the
  // spare room (no stretched gaps); when they do not, the table scrolls sideways in its box.
  const [boxWidth, setBoxWidth] = useState(Number.POSITIVE_INFINITY);
  useLayoutEffect(() => {
    const el = tableRef.current;
    if (!el) return;
    const measure = () => setBoxWidth(el.clientWidth);
    measure();
    const watch = new ResizeObserver(measure);
    watch.observe(el);
    return () => watch.disconnect();
  }, [dir.error]);
  const FIXED = 52 + 218 + 96 + 88;
  const widths = columns.map((s) => statWidth(s, totalsMode));
  const tableWidth = FIXED + widths.reduce((sum, w) => sum + w, 0);
  const wide = tableWidth > boxWidth;
  // "/" jumps to the name search from anywhere on the page, unless typing somewhere already.
  useEffect(() => {
    const onKey = (e: globalThis.KeyboardEvent) => {
      if (e.key !== '/' || e.ctrlKey || e.metaKey || e.altKey) return;
      const t = e.target as HTMLElement | null;
      if (t && (t.isContentEditable || ['INPUT', 'TEXTAREA', 'SELECT'].includes(t.tagName))) return;
      e.preventDefault();
      searchRef.current?.focus();
      searchRef.current?.select();
    };
    document.addEventListener('keydown', onKey);
    return () => document.removeEventListener('keydown', onKey);
  }, []);
  const [filtersOpen, setFiltersOpen] = useState(false);
  const rankOf = useStanding(dir.players, dir.totals, totalsMode);
  // The preview card: shown after a short pause on a name, gone on leaving or scrolling.
  const [peek, setPeek] = useState<{ player: PlayerDirectoryRow; anchor: DOMRect } | null>(null);
  const timer = useRef<number | undefined>(undefined);
  const showPeek = useCallback((player: PlayerDirectoryRow, el: HTMLElement) => {
    window.clearTimeout(timer.current);
    timer.current = window.setTimeout(() => setPeek({ player, anchor: el.getBoundingClientRect() }), 260);
  }, []);
  const hidePeek = useCallback(() => { window.clearTimeout(timer.current); setPeek(null); }, []);
  useEffect(() => {
    if (!peek) return;
    window.addEventListener('scroll', hidePeek, true);
    return () => window.removeEventListener('scroll', hidePeek, true);
  }, [peek, hidePeek]);
  useEffect(() => () => window.clearTimeout(timer.current), []);
  const turnPage = (page: number) => { dir.setPage(page); tableRef.current?.scrollIntoView({ block: 'start' }); };
  const columnCount = columns.length + 4 + (wide ? 0 : 1);
  const sorted = statByKey(dir.sortKey);
  const sortName = dir.sortKey === 'name' ? 'name' : dir.sortKey === 'club' ? 'team' : sorted.label.toLowerCase();

  // Medals on the row numbers only when the list is ordered best first by a statistic.
  const podium = dir.sortKey !== 'name' && dir.sortKey !== 'club' && dir.sortDirection === (sorted.lowerIsBetter ? 'asc' : 'desc');
  const renderRow = (player: PlayerDirectoryRow, index: number) => {
    const t = dir.totals[player.player_id];
    const rank = (dir.page - 1) * PAGE_SIZE + index + 1;
    return (
      <tr key={player.player_id} className="team-row" style={teamVars(player.club_team_id)}>
        <td className="rank-cell"><span className={`rank-badge ${podium && rank <= 3 ? MEDALS[rank - 1] : ''}`}>{rank}</span></td>
        <td className="sticky-col"><div className="cell-clip" onMouseEnter={(e) => showPeek(player, e.currentTarget)} onMouseLeave={hidePeek} onFocus={(e) => showPeek(player, e.currentTarget)} onBlur={hidePeek}><PlayerLink playerId={player.player_id} name={player.full_name} nbaPlayerId={player.nba_player_id} onOpen={onOpen} />{player.is_rookie && !dir.rookies && <RookieTag season={player.season} short />}{!player.is_active && <span className="inactive-tag">Inactive</span>}</div></td>
        <td className="left team-cell"><span className="club-cell" title={player.club_full_name ?? ''}><TeamLogo teamId={player.club_team_id} size={24} />{player.club ?? '–'}</span></td>
        {columns.map((s) => {
          const text = totalsMode && s.total ? (t ? s.total(t).toLocaleString() : '–') : formatStat(s, s.get(player, t));
          const badge = mark(rankOf(s, player));
          return (
            <td key={s.key} className={[dir.sortKey === s.key && 'sorted-cell', isFraction(s, totalsMode) && 'fraction'].filter(Boolean).join(' ') || undefined} title={badge ? `${s.label}: ${badge.title}` : undefined}>
              {badge ? <span className={`stat-badge ${badge.className}`}>{text}</span> : text}
            </td>
          );
        })}
        {!wide && <td className="fill-cell" aria-hidden="true" />}
        <td><RowActions player={player} /></td>
      </tr>
    );
  };

  return (
    <>
      <header className="players-head">
        <div className="ph-top">
          <div className="page-title"><h1>Players</h1><SeasonPicker /></div>
          <PlayerSearch dir={dir} onOpen={onOpen} inputRef={searchRef} />
        </div>
        <PlayersStrip />
      </header>

      <div className="players-layout">
        <aside className={`filter-panel ${filtersOpen ? 'open' : ''}`} aria-label="Filters">
          <button type="button" className="fp-toggle" aria-expanded={filtersOpen} onClick={() => setFiltersOpen(!filtersOpen)}>
            Filters{dir.filterCount > 0 && <span className="fp-count">{dir.filterCount}</span>}<i className="caret" aria-hidden="true" />
          </button>
          <div className="fp-body">
            <div className="fp-head"><h2>Filters</h2>{dir.filterCount > 0 && <button type="button" className="link-button" onClick={dir.clearFilters}>Clear all</button>}</div>
            <QuickViews dir={dir} />
            <div className="fp-group"><h3>Team</h3><TeamSelect value={dir.club} onChange={dir.setClub} label="Team" all="All teams" /></div>
            <div className="fp-group">
              <h3>Position</h3>
              <div className="fp-options" role="radiogroup" aria-label="Position">
                {[['', 'All positions'], ...POSITIONS.map((p) => [p, `${p}s`])].map(([value, label]) => (
                  <button type="button" key={value} role="radio" aria-checked={dir.position === value} className={dir.position === value ? 'on' : ''} onClick={() => dir.setPosition(value)}>{label}</button>
                ))}
              </div>
            </div>
            <div className="fp-group">
              <h3>Experience</h3>
              <div className="fp-options" role="radiogroup" aria-label="Experience">
                {([[false, 'All players'], [true, 'Rookies only']] as const).map(([value, label]) => (
                  <button type="button" key={label} role="radio" aria-checked={dir.rookies === value} className={dir.rookies === value ? 'on' : ''} onClick={() => dir.setRookies(value)}>{label}</button>
                ))}
              </div>
            </div>
            <div className="fp-group">
              <h3>Statistics</h3>
              <FilterBuilder dir={dir} />
              {dir.rules.length > 0 && (
                <div className="rule-list">
                  {dir.rules.map((r) => { const s = statByKey(r.stat); return <button type="button" className="rule-chip" key={r.id} aria-label={`Remove filter: ${s.label}`} onClick={() => dir.setRules((rules) => rules.filter((x) => x.id !== r.id))}>{s.label} {r.op === 'min' ? '≥' : '≤'} <b>{r.value}{s.suffix}</b><CloseIcon /></button>; })}
                </div>
              )}
            </div>
          </div>
        </aside>

        <section className="panel players-table">
          <div className="pt-head">
            <div className="pt-title">
              <h2>{dir.filtered.length.toLocaleString('en-US')} players</h2>
              <p aria-live="polite">Sorted by {sortName}, {dir.sortDirection === 'desc' ? 'highest' : 'lowest'} first{columns.length > MAIN.length ? '. Hover a heading for its full name.' : '.'}</p>
            </div>
            <div className="pt-tools" aria-label="Table view">
              <ColumnControls dir={dir} shown={base} />
              <Segmented label="Stats" value={dir.mode} options={[['pergame', 'Per game'], ['totals', 'Totals']]} onChange={dir.setMode} />
            </div>
          </div>
          <ActiveFilters dir={dir} />
          <ul className="medal-key" aria-label="Cell colours"><li className="gold">1st</li><li className="silver">2nd</li><li className="bronze">3rd in the league</li><li className="worst">Worst 1%</li>{!dir.rookies && <li className="rookie"><span className="rookie-tag short" aria-hidden="true">R</span>Rookie</li>}</ul>
          {dir.error && <p className="status error" role="alert">{dir.error}</p>}
          {!dir.error && (
            <>
              <div ref={tableRef} className={`table-wrap ${wide ? 'detailed' : ''}`} tabIndex={0} aria-label="Player statistics table">
                <table className="directory-table" style={{ minWidth: tableWidth }}>
                  <colgroup>
                    <col className="col-rank" /><col className="col-name" /><col className="col-club" />
                    {columns.map((s, i) => <col key={s.key} className="col-stat" style={{ width: widths[i] }} />)}
                    {!wide && <col className="col-fill" />}
                    <col className="col-actions" />
                  </colgroup>
                  <thead>
                    <tr>
                      <th scope="col" className="rank-head">#</th>
                      <SortHeader dir={dir} column="name" label="Player" left />
                      <SortHeader dir={dir} column="club" label="Team" left />
                      {columns.map((s) => <SortHeader key={s.key} dir={dir} column={s.key} title={isFraction(s, totalsMode) ? `${s.label}s made / attempted (sorts by made)` : s.label} label={isFraction(s, totalsMode) ? s.short.replace('%', '') : s.short} />)}
                      {!wide && <th aria-hidden="true" className="fill-head" />}
                      <th scope="col"><span className="visually-hidden">Actions</span></th>
                    </tr>
                  </thead>
                  <tbody>
                    {dir.loading
                      ? Array.from({ length: 8 }, (_, row) => <tr key={row} className="skeleton-row" aria-hidden="true">{Array.from({ length: columnCount }, (_, col) => <td key={col}><span className="skeleton" style={{ width: col === 1 ? '9rem' : '2.2rem' }} /></td>)}</tr>)
                      : dir.paged.map(renderRow)}
                    {!dir.loading && !dir.paged.length && <tr><td colSpan={columnCount} className="empty-cell">No players match these filters. <button type="button" className="link-button" onClick={dir.clearFilters}>Clear the filters</button></td></tr>}
                  </tbody>
                </table>
              </div>
              <Pagination page={dir.page} pageCount={dir.pageCount} onPage={turnPage} label="Player pages" />
            </>
          )}
        </section>
      </div>
      {peek && <Peek player={peek.player} totals={dir.totals[peek.player.player_id]} anchor={peek.anchor} rankOf={rankOf} />}
    </>
  );
}
