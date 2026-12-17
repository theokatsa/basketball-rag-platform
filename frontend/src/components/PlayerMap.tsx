import { useMemo, useState } from 'react';
import { useApp } from '../AppContext';
import { useApi } from '../useApi';
import { Avatar } from './Avatar';
import { LoadError, Loading, Segmented, TeamLogo } from './Common';
import type { PlayerDirectoryRow } from '../types';

type MapPoint = { id: number; x: number; y: number; role: string | null; near: number[] };
type MapData = { season: string; kind: string; dims: number; explained: number[]; points: MapPoint[]; axes: { low: string[]; high: string[] }[] };

/** One colour per learned role (k-means groups of the style vectors), told apart on the dark background. */
const ROLE_COLOURS: Record<string, string> = {
  'Shot creator': '#ff6a13', Playmaker: '#ffc247', Slasher: '#ff5a8a', 'Rim runner': '#5bd68a',
  'Hustle big': '#2fb7a3', 'Spot-up wing': '#5ccfe6', 'Floor spacer': '#7b8cff', 'Interior force': '#c58cff',
};
const colour = (role: string | null) => (role && ROLE_COLOURS[role]) || '#8a857e';
const W = 1000, H = 650, PAD = 34, TOP = 66, BOTTOM = 58;
const LABELLED = 10;

/** Names beside their dots, skipping one that would overlap a name already placed (stars cluster together). The first
 * names win, so the chosen player and the closest neighbours are always shown. */
function placeLabels(items: { id: number; x: number; y: number; text: string }[]) {
  const placed: { id: number; x: number; y: number; text: string; anchor: 'start' | 'end'; box: [number, number, number, number] }[] = [];
  const overlaps = (b: [number, number, number, number]) => placed.some(({ box: o }) => b[0] < o[2] && b[2] > o[0] && b[1] < o[3] && b[3] > o[1]);
  for (const it of items) {
    const width = it.text.length * 8.4 + 4;
    for (const [dx, dy, anchor] of [[8, -8, 'start'], [-8, -8, 'end'], [8, 18, 'start'], [-8, 18, 'end']] as [number, number, 'start' | 'end'][]) {
      const x = it.x + dx, y = it.y + dy;
      const box: [number, number, number, number] = anchor === 'start' ? [x, y - 14, x + width, y + 3] : [x - width, y - 14, x, y + 3];
      if (box[0] < 0 || box[2] > W || box[1] < 40 || overlaps(box)) continue;
      placed.push({ ...it, x, y, anchor, box });
      break;
    }
  }
  return placed;
}

/**
 * Every qualified player of the season on a flat map of the learned style vectors (How it works page).
 * The 32 numbers are flattened to two by principal component analysis; the nearest players drawn for a chosen one
 * come from all 32 numbers, so they are not always the closest dots.
 */
export function PlayerMap() {
  const { byId, open } = useApp();
  const [kind, setKind] = useState<'overall' | 'style'>('overall');
  const { data, error } = useApi<MapData>(`/players/map?kind=${kind}`);
  const [chosen, setChosen] = useState<number | null>(null);
  const [hover, setHover] = useState<number | null>(null);
  const [role, setRole] = useState<string | null>(null);
  const [query, setQuery] = useState('');

  const view = useMemo(() => {
    if (!data?.points.length) return null;
    const xs = data.points.map((p) => p.x), ys = data.points.map((p) => p.y);
    const [x0, x1, y0, y1] = [Math.min(...xs), Math.max(...xs), Math.min(...ys), Math.max(...ys)];
    const sx = (x: number) => PAD + ((x - x0) / (x1 - x0 || 1)) * (W - 2 * PAD);
    const sy = (y: number) => H - BOTTOM - ((y - y0) / (y1 - y0 || 1)) * (H - TOP - BOTTOM); // up is "high"
    const at = new Map(data.points.map((p) => [p.id, { ...p, px: sx(p.x), py: sy(p.y) }]));
    const roles = [...new Set(data.points.map((p) => p.role).filter(Boolean))] as string[];
    const counts = Object.fromEntries(roles.map((r) => [r, data.points.filter((p) => p.role === r).length]));
    const scorers = data.points.map((p) => byId.get(p.id)).filter((p): p is PlayerDirectoryRow => !!p)
      .sort((a, b) => (b.points ?? 0) - (a.points ?? 0)).slice(0, LABELLED).map((p) => p.player_id);
    return { at, roles: roles.sort((a, b) => counts[b] - counts[a]), counts, scorers };
  }, [data, byId]);

  if (error) return <LoadError message={error} />;
  if (!data || !view) return <Loading height="26rem" />;

  const picked = chosen != null ? view.at.get(chosen) : undefined;
  const near = new Set(picked?.near ?? []);
  const lit = (id: number, r: string | null) => (picked ? id === picked.id || near.has(id) : !role || r === role);
  const shown = hover ?? chosen;
  const tip = shown != null ? view.at.get(shown) : undefined;
  const person = (id: number) => byId.get(id);
  const names = data.points.map((p) => person(p.id)).filter((p): p is PlayerDirectoryRow => !!p).sort((a, b) => a.full_name.localeCompare(b.full_name));
  const find = (name: string) => {
    setQuery(name);
    const hit = names.find((p) => p.full_name.toLowerCase() === name.trim().toLowerCase());
    if (hit) { setChosen(hit.player_id); setRole(null); }
  };
  const kept = Math.round(100 * ((data.explained[0] ?? 0) + (data.explained[1] ?? 0)));

  return (
    <div className="pmap">
      <div className="pmap-tools">
        <Segmented label="Vectors" value={kind} options={[['overall', 'Whole game (32 numbers)'], ['style', 'Style only (24)']]} onChange={(k) => { setKind(k); setChosen(null); }} />
        <label className="pmap-search">
          <span className="sr-only">Find a player on the map</span>
          <input list="pmap-names" placeholder="Find a player…" value={query} onChange={(e) => find(e.target.value)} />
          <datalist id="pmap-names">{names.map((p) => <option key={p.player_id} value={p.full_name} />)}</datalist>
        </label>
        {(chosen != null || role) && <button type="button" className="ghost-button" onClick={() => { setChosen(null); setRole(null); setQuery(''); }}>Clear</button>}
      </div>

      <div className="pmap-body">
        <div className="pmap-canvas">
          <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label={`Map of ${data.points.length} players of ${data.season} by playing style`} onMouseLeave={() => setHover(null)}>
            <line className="pmap-axis" x1={PAD} x2={W - PAD} y1={(TOP + H - BOTTOM) / 2} y2={(TOP + H - BOTTOM) / 2} />
            <line className="pmap-axis" x1={W / 2} x2={W / 2} y1={TOP} y2={H - BOTTOM} />
            {data.axes[1] && <text className="pmap-axis-label" x={W / 2} y={26} textAnchor="middle">↑ More {data.axes[1].high.slice(0, 2).join(', ').toLowerCase()}</text>}
            {data.axes[0] && <>
              <text className="pmap-axis-label" x={PAD} y={H - 16}>← More {data.axes[0].low.slice(0, 2).join(', ').toLowerCase()}</text>
              <text className="pmap-axis-label" x={W - PAD} y={H - 16} textAnchor="end">More {data.axes[0].high.slice(0, 2).join(', ').toLowerCase()} →</text>
            </>}
            {data.axes[1] && <text className="pmap-axis-label" x={W / 2} y={H - 38} textAnchor="middle">↓ More {data.axes[1].low.slice(0, 2).join(', ').toLowerCase()}</text>}
            {picked && picked.near.map((id) => { const q = view.at.get(id); return q ? <line key={id} className="pmap-link" x1={picked.px} y1={picked.py} x2={q.px} y2={q.py} /> : null; })}
            {data.points.map((p) => {
              const q = view.at.get(p.id)!;
              const on = lit(p.id, p.role);
              const big = p.id === chosen ? 9 : near.has(p.id) ? 6.5 : p.id === hover ? 7 : 4.2;
              return (
                <circle key={p.id} cx={q.px} cy={q.py} r={big} fill={colour(p.role)} className={`pmap-dot${on ? '' : ' dim'}${p.id === chosen ? ' chosen' : ''}`}
                  onMouseEnter={() => setHover(p.id)} onClick={() => { setChosen(p.id === chosen ? null : p.id); setQuery(person(p.id)?.full_name ?? ''); }}>
                  <title>{person(p.id)?.full_name ?? p.id}{p.role ? ` · ${p.role}` : ''}</title>
                </circle>
              );
            })}
            {placeLabels((picked ? [picked.id, ...picked.near] : view.scorers).flatMap((id) => {
              const q = view.at.get(id), who = person(id);
              return q && who && (picked || lit(id, q.role)) ? [{ id, x: q.px, y: q.py, text: who.full_name.split(' ').slice(-1)[0] }] : [];
            })).map((l) => <text key={`l-${l.id}`} className={`pmap-name${l.id === chosen ? ' chosen' : ''}`} x={l.x} y={l.y} textAnchor={l.anchor}>{l.text}</text>)}
          </svg>
          {tip && person(tip.id) && hover != null && (
            <div className="pmap-tip" style={{ left: `${(tip.px / W) * 100}%`, top: `${(tip.py / H) * 100}%` }}>
              <b>{person(tip.id)!.full_name}</b><small>{person(tip.id)!.club ?? ''}{tip.role ? ` · ${tip.role}` : ''}</small>
            </div>
          )}
        </div>

        <aside className="pmap-side">
          {picked && person(picked.id) ? (
            <div className="pmap-card">
              <div className="pmap-card-head">
                <Avatar name={person(picked.id)!.full_name} nbaPlayerId={person(picked.id)!.nba_player_id} className="player-thumb" />
                <span><b>{person(picked.id)!.full_name}</b><small><TeamLogo teamId={person(picked.id)!.club_team_id} size={14} /> {person(picked.id)!.club} · <i style={{ color: colour(picked.role) }}>{picked.role ?? 'no role'}</i></small></span>
              </div>
              <p className="pmap-note">Nearest in all {data.dims} numbers, closest first:</p>
              <ol className="pmap-near">
                {picked.near.map((id) => { const who = person(id), q = view.at.get(id); return who ? (
                  <li key={id}><button type="button" className="link-button" onClick={() => { setChosen(id); setQuery(who.full_name); }}><i style={{ background: colour(q?.role ?? null) }} />{who.full_name}</button><small>{who.club}</small></li>
                ) : null; })}
              </ol>
              <button type="button" className="ghost-button accent" onClick={() => open(picked.id)}>Open {person(picked.id)!.full_name.split(' ').slice(-1)[0]}’s page</button>
            </div>
          ) : (
            <div className="pmap-legend">
              <p className="pmap-note">Roles found by grouping the vectors (k-means, 8 groups). Pick one to light it up, or click a dot.</p>
              {view.roles.map((r) => (
                <button type="button" key={r} className={`pmap-role${role === r ? ' on' : ''}`} aria-pressed={role === r} onClick={() => setRole(role === r ? null : r)}>
                  <i style={{ background: colour(r) }} />{r}<small>{view.counts[r]}</small>
                </button>
              ))}
            </div>
          )}
        </aside>
      </div>
      <p className="pmap-foot">
        {data.points.length} qualified players of {data.season}. Each is a vector of {data.dims} numbers learned from 42 features of his game; the map flattens them to two
        directions (principal component analysis) that keep {kept}% of the differences between players. The rest is lost on a flat map, so the lines to a chosen
        player come from all {data.dims} numbers, the same distance the Similar players search uses in pgvector.
      </p>
    </div>
  );
}
