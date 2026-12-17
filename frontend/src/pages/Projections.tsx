import { useMemo } from 'react';
import { useApp } from '../AppContext';
import { Avatar } from '../components/Avatar';
import { LoadError, Loading, PageHead, PlayerCell, RowActions, Segmented, TeamLogo } from '../components/Common';
import { TeamSelect } from '../components/Dropdown';
import { Pagination, usePaged } from '../components/Pagination';
import { formatStat, playsPosition, POSITIONS, statByKey } from '../stats';
import { teamVars } from '../teamColors';
import type { PlayerDirectoryRow, ProjectionBand, ProjectionKey, Projections as ProjectionData } from '../types';
import { useApi } from '../useApi';
import { usePersisted } from '../usePersisted';

/** The numbers training/train_projections.py projects, in the order the page offers them. */
const TARGETS: [ProjectionKey, string][] = [['production', 'Game Score'], ['points', 'Points'], ['rebounds', 'Rebounds'], ['assists', 'Assists'], ['ts', 'TS%'], ['minutes', 'Minutes']];
const LABEL = Object.fromEntries(TARGETS) as Record<ProjectionKey, string>;
const AGES: [string, string][] = [['', 'All ages'], ['young', '24 and under'], ['prime', '25 to 29'], ['veteran', '30 and over']];
const SORTS: [string, string][] = [['projected', 'Projected'], ['rise', 'Biggest rise'], ['drop', 'Biggest drop']];
/** Risers and fallers are counted among players on 20+ minutes: below that a "jump" is mostly a small sample drifting back. */
const REGULAR_MINUTES = 20;

type Line = { p: PlayerDirectoryRow; age: number; band: ProjectionBand; now: number | null; real: number | null; change: number | null; minutes: number };

const inAgeGroup = (age: number, group: string) => !group || (group === 'young' ? age <= 24 : group === 'prime' ? age >= 25 && age <= 29 : age >= 30);

/** The likely range as a bar on one scale for the whole table: the band, the projection (tick), this season (dot), and,
 * when checking last year's calls, what really happened (diamond: green inside the range, gold outside). */
function RangeBar({ line, scale, stat }: { line: Line; scale: [number, number]; stat: ReturnType<typeof statByKey> }) {
  const [lo, mid, hi] = line.band;
  const at = (v: number) => `${Math.min(100, Math.max(0, ((v - scale[0]) / (scale[1] - scale[0] || 1)) * 100))}%`;
  const hit = line.real != null && line.real >= lo && line.real <= hi;
  const title = `Likely range ${formatStat(stat, lo)} to ${formatStat(stat, hi)}; projected ${formatStat(stat, mid)}` +
    (line.now != null ? `; this season ${formatStat(stat, line.now)}` : '') + (line.real != null ? `; real ${formatStat(stat, line.real)}` : '');
  return (
    <span className="range-viz" title={title} role="img" aria-label={title}>
      <i className="rv-track" />
      <i className="rv-band" style={{ left: at(lo), width: `calc(${at(hi)} - ${at(lo)})` }} />
      <i className="rv-mid" style={{ left: at(mid) }} />
      {line.now != null && <i className="rv-now" style={{ left: at(line.now) }} />}
      {line.real != null && <i className={`rv-real ${hit ? 'hit' : 'miss'}`} style={{ left: at(line.real) }} />}
    </span>
  );
}

/** Last year's calls against what happened: projected (across) and real (up), one dot per player. On the diagonal the
 * call was exact; green: the real number fell inside the likely range. */
function CalledVsReal({ lines, stat, label, miss }: { lines: Line[]; stat: ReturnType<typeof statByKey>; label: string; miss: { model: number; same: number } | null }) {
  const { open } = useApp();
  const judged = lines.filter((l) => l.real != null);
  if (judged.length < 5) return null;
  const values = judged.flatMap((l) => [l.band[1], l.real!]);
  const lo = Math.min(...values), hi = Math.max(...values), span = hi - lo || 1;
  const S = 420, P = 40;
  const at = (v: number) => P + ((v - lo) / span) * (S - 2 * P);
  const inside = judged.filter((l) => l.real! >= l.band[0] && l.real! <= l.band[2]).length;
  const r = (() => { // correlation of called and real
    const xs = judged.map((l) => l.band[1]), ys = judged.map((l) => l.real!);
    const mx = xs.reduce((a, b) => a + b) / xs.length, my = ys.reduce((a, b) => a + b) / ys.length;
    const cov = xs.reduce((t, x, i) => t + (x - mx) * (ys[i] - my), 0);
    const sx = Math.sqrt(xs.reduce((t, x) => t + (x - mx) ** 2, 0)), sy = Math.sqrt(ys.reduce((t, y) => t + (y - my) ** 2, 0));
    return sx && sy ? cov / (sx * sy) : 0;
  })();
  const ticks = [lo, lo + span / 2, hi];
  return (
    <section className="proj-band called-real" aria-label="Called against real">
      <div className="section-head"><div>
        <h2>Called against real</h2>
        <p className="count-label">{label} per game: what the model called a year ago (across) and what happened (up), one dot per player. On the dashed line the call was exact; green dots finished inside the likely range, gold outside. Click a dot to open the player.</p>
        <div className="cvr-facts">
          <div><b>{Math.round((100 * inside) / judged.length)}%</b><span>inside the likely range ({inside} of {judged.length}); it is meant to hold 8 in 10</span></div>
          <div><b>{r.toFixed(2)}</b><span>correlation of called and real (1 would be a perfect line)</span></div>
          {miss && <div><b>{miss.model.toFixed(stat.digits || 1)}</b><span>average miss, against {miss.same.toFixed(stat.digits || 1)} for assuming nobody changes</span></div>}
        </div>
      </div></div>
      <svg viewBox={`0 0 ${S} ${S}`} className="cvr" role="img" aria-label={`Projected against real ${label}: ${inside} of ${judged.length} inside the likely range`}>
        {ticks.map((t) => <g key={t}><line className="cvr-grid" x1={P} x2={S - P} y1={S - at(t)} y2={S - at(t)} /><text className="cvr-tick" x={P - 6} y={S - at(t) + 4} textAnchor="end">{formatStat(stat, t)}</text><text className="cvr-tick" x={at(t)} y={S - P + 16} textAnchor="middle">{formatStat(stat, t)}</text></g>)}
        <line className="cvr-diag" x1={at(lo)} y1={S - at(lo)} x2={at(hi)} y2={S - at(hi)} />
        {judged.map((l) => {
          const hit = l.real! >= l.band[0] && l.real! <= l.band[2];
          return <circle key={l.p.player_id} cx={at(l.band[1])} cy={S - at(l.real!)} r={3.6} className={`cvr-dot ${hit ? 'hit' : 'miss'}`} onClick={() => open(l.p.player_id)}>
            <title>{`${l.p.full_name}: called ${formatStat(stat, l.band[1])}, real ${formatStat(stat, l.real!)}`}</title></circle>;
        })}
        <text className="cvr-axis" x={S / 2} y={S - 6} textAnchor="middle">Called</text>
        <text className="cvr-axis" x={12} y={S / 2} textAnchor="middle" transform={`rotate(-90 12 ${S / 2})`}>Real</text>
      </svg>
    </section>
  );
}

function Mover({ line, stat, checking, rank }: { line: Line; stat: ReturnType<typeof statByKey>; checking: boolean; rank: number }) {
  const { open } = useApp();
  const { p, band, now, real, change } = line;
  return (
    <button type="button" className="mover" style={teamVars(p.club_team_id)} onClick={() => open(p.player_id)}>
      <span className="mover-rank">{rank}</span>
      <Avatar key={p.nba_player_id} name={p.full_name} nbaPlayerId={p.nba_player_id} className="player-thumb" />
      <span className="mover-name"><b>{p.full_name}</b><small><TeamLogo teamId={p.club_team_id} size={14} />{p.club} · age {line.age}</small></span>
      <span className="mover-line">
        <small>{formatStat(stat, now)}</small><span aria-hidden="true">→</span><strong>{formatStat(stat, band[1])}</strong>
        {change != null && <em className={change >= 0 ? 'up' : 'down'}>{change >= 0 ? '+' : '−'}{Math.abs(change).toFixed(stat.digits)}</em>}
      </span>
      <span className="proj-range">{formatStat(stat, band[0])} to {formatStat(stat, band[2])}{checking && real != null && <b className={real >= band[0] && real <= band[2] ? 'hit' : 'miss'}> · real {formatStat(stat, real)}</b>}</span>
    </button>
  );
}

export function Projections() {
  const { byId, loading, error } = useApp();
  const [view, setView] = usePersisted<'next' | 'check'>('proj-view', 'next');
  const [key, setKey] = usePersisted<ProjectionKey>('proj-stat', 'production');
  const [ages, setAges] = usePersisted('proj-ages', '');
  const [position, setPosition] = usePersisted('proj-pos', '');
  const [club, setClub] = usePersisted('proj-club', '');
  const [sort, setSort] = usePersisted('proj-sort', 'projected');
  const { data: proj, error: projError } = useApi<ProjectionData>(`/players/projections?view=${view}`);
  const checking = view === 'check';
  const stat = statByKey(key);

  /** Every projected player the directory knows, with this statistic's projection. */
  const all = useMemo(() => {
    if (!proj) return [] as Line[];
    return Object.entries(proj.players).flatMap(([id, held]): Line[] => {
      const p = byId.get(Number(id)), band = held[key];
      if (!p || !band) return [];
      const now = held.now[key] ?? null;
      return [{ p, age: held.age, band, now, real: proj.actual?.[id]?.[key] ?? null, change: now == null ? null : band[1] - now, minutes: held.now.minutes ?? 0 }];
    });
  }, [proj, byId, key]);
  const shown = useMemo(() => {
    const kept = all.filter((l) => inAgeGroup(l.age, ages) && playsPosition(l.p, position) && (!club || l.p.club_full_name === club));
    const by = sort === 'rise' ? (l: Line) => -(l.change ?? -1e9) : sort === 'drop' ? (l: Line) => l.change ?? 1e9 : (l: Line) => (stat.lowerIsBetter ? l.band[1] : -l.band[1]);
    return kept.sort((a, b) => by(a) - by(b));
  }, [all, ages, position, club, sort, stat]);
  const regulars = useMemo(() => shown.filter((l) => l.change != null && l.minutes >= REGULAR_MINUTES), [shown]);
  const risers = useMemo(() => [...regulars].sort((a, b) => b.change! - a.change!).slice(0, 5), [regulars]);
  const fallers = useMemo(() => [...regulars].sort((a, b) => a.change! - b.change!).slice(0, 5), [regulars]);
  /** Checking last year's calls on the players shown: how many landed in range, and the average miss against "no change". */
  const check = useMemo(() => {
    const judged = shown.filter((l) => l.real != null && l.now != null);
    if (!checking || !judged.length) return null;
    const miss = (f: (l: Line) => number) => judged.reduce((t, l) => t + Math.abs(l.real! - f(l)), 0) / judged.length;
    return { n: judged.length, inside: judged.filter((l) => l.real! >= l.band[0] && l.real! <= l.band[2]).length, model: miss((l) => l.band[1]), same: miss((l) => l.now!) };
  }, [shown, checking]);
  const paged = usePaged(shown, 25, [view, key, ages, position, club, sort].join('|'));
  /** One scale for the rows on this page, so the ranges are wide enough to compare. */
  const scale = useMemo((): [number, number] => {
    const values = paged.items.flatMap((l) => [l.band[0], l.band[2], l.now ?? l.band[0], l.real ?? l.band[0]]);
    return values.length ? [Math.min(...values), Math.max(...values)] : [0, 1];
  }, [paged.items]);

  if (error || projError) return <LoadError message={error || projError || ''} />;
  const from = proj?.season ?? '…', to = proj?.next ?? 'next season';
  return (
    <>
      <PageHead season={false} title="Next season"
        intro={checking
          ? `What the model said a year ago about ${to}, made from ${from} before ${to} was played, beside what really happened.`
          : `Every regular player's ${to}, projected from his ${from} season by a model that learned how players change from one season to the next. Each projection comes with a likely range.`}>
        <Segmented label="Projections" value={view} options={[['next', 'Next season'], ['check', "Check last year's calls"]]} onChange={setView} />
      </PageHead>

      {proj?.test && (
        <section className="proj-model" aria-label="How well the model projects">
          <div className="section-head">
            <div>
              <span className="ml-kicker">Machine learning · tested on a season it never saw</span>
              <h2>How close the projections come</h2>
              <p className="count-label">Trained on {proj.trained_on.map((t) => t.replace(' -> ', ' → ')).join(' and ')}; scored on {proj.test.replace(' -> ', ' → ')} by a copy trained without it. Average miss per player, lower is better.</p>
            </div>
          </div>
          <div className="model-grid">
            {TARGETS.map(([k, label]) => {
              const r = proj.test_result[k];
              if (!r) return null;
              const s = statByKey(k), gain = (r.mae.same - r.mae.model) / r.mae.same;
              const top = Math.max(r.mae.model, r.mae.same, r.mae.age);
              return (
                <button type="button" key={k} className={`model-card ${k === key ? 'on' : ''}`} aria-pressed={k === key} onClick={() => setKey(k)}>
                  <span className="model-card-head"><b>{label}</b><em>{gain > 0 ? `${Math.round(gain * 100)}% closer` : 'no gain'}</em></span>
                  {([['Model', r.mae.model, 'model'], ['No change', r.mae.same, 'same'], ['Age curve', r.mae.age, 'age']] as [string, number, string][]).map(([name, v, cls]) => (
                    <span key={name} className={`mae-row ${cls}`}><small>{name}</small><i><u style={{ width: `${(v / top) * 100}%` }} /></i><b>{v.toFixed(s.digits === 0 ? 1 : 2)}</b></span>
                  ))}
                  <span className="model-card-foot">Real number inside the likely range: <b>{Math.round(r.range_80_inside * 100)}%</b></span>
                </button>
              );
            })}
          </div>
        </section>
      )}

      <div className="filter-bar">
        <Segmented label="Statistic" value={key} options={TARGETS} onChange={setKey} />
        <Segmented label="Age" value={ages} options={AGES} onChange={setAges} />
        <Segmented label="Position" value={position} options={[['', 'All'], ...POSITIONS.map((p) => [p, `${p}s`] as [string, string])]} onChange={setPosition} />
        <TeamSelect value={club} onChange={setClub} />
        <span className="count-label">{shown.length} players</span>
      </div>

      {loading || !proj ? <Loading /> : (
        <>
          <section className="proj-band movers-band" aria-label="Biggest projected changes">
            <div className="section-head">
              <div>
                <h2>{checking ? `Biggest changes called for ${to}` : `Who moves most in ${to}`}</h2>
                <p className="count-label">{LABEL[key]} per game, {from} → {to}, among players on {REGULAR_MINUTES}+ minutes a game{checking ? ', with what really happened' : ''}.</p>
              </div>
            </div>
            {regulars.length ? (
              <div className="movers">
                <div className="movers-side up"><h3>Rising</h3>{risers.map((l, i) => <Mover key={l.p.player_id} line={l} stat={stat} checking={checking} rank={i + 1} />)}</div>
                <div className="movers-side down"><h3>Falling</h3>{fallers.map((l, i) => <Mover key={l.p.player_id} line={l} stat={stat} checking={checking} rank={i + 1} />)}</div>
              </div>
            ) : <p className="status">No regular players match these filters.</p>}
            {check && <p className="proj-check">Of the {check.n} players shown, <b>{check.inside}</b> ({Math.round((100 * check.inside) / check.n)}%) finished inside the likely range. Average miss: <b>{check.model.toFixed(stat.digits || 1)}</b> for the projection, {check.same.toFixed(stat.digits || 1)} for assuming nobody changes.</p>}
          </section>

          {checking && <CalledVsReal lines={shown} stat={stat} label={LABEL[key]} miss={check} />}

          <section className="panel">
            <div className="section-head proj-table-head">
              <p className="count-label">The bar is the likely range, on one scale for the players on this page: <span className="key-mid">projection</span> <span className="key-now">{from}</span>{checking && <span className="key-real">real {to}</span>}</p>
              <Segmented label="Sort" value={sort} options={SORTS} onChange={setSort} />
            </div>
            <div className="detail-records-scroll open">
              <table className="detail-records-table roster-table proj-table">
                <thead><tr>{['#', 'Player', 'Age', `${from}`, `${to}${checking ? ', called' : ''}`, 'Likely range', 'Change', ...(checking ? [`Real ${to}`] : []), ''].map((h, i) => <th scope="col" key={i}>{h}</th>)}</tr></thead>
                <tbody>{paged.items.map((l, i) => (
                  <tr key={l.p.player_id}>
                    <td><span className="rank-no">{paged.offset + i + 1}</span></td>
                    <th scope="row"><PlayerCell player={l.p} /></th>
                    <td><span className="age-pill">{l.age}</span></td>
                    <td>{formatStat(stat, l.now)}</td>
                    <td><b className="proj-mid">{formatStat(stat, l.band[1])}</b></td>
                    <td className="range-cell"><RangeBar line={l} scale={scale} stat={stat} /><i className="proj-range">{formatStat(stat, l.band[0])} to {formatStat(stat, l.band[2])}</i></td>
                    <td>{l.change == null ? '–' : <span className={`proj-delta ${l.change >= 0 ? 'up' : 'down'}`}>{l.change >= 0 ? '▲' : '▼'} {Math.abs(l.change).toFixed(stat.digits)}</span>}</td>
                    {checking && <td>{l.real == null ? <span className="proj-none">did not play</span> : <span className={`proj-real ${l.real >= l.band[0] && l.real <= l.band[2] ? 'hit' : 'miss'}`}>{formatStat(stat, l.real)}</span>}</td>}
                    <td><RowActions player={l.p} /></td>
                  </tr>
                ))}</tbody>
              </table>
              {!shown.length && <p className="status">Nobody matches these filters.</p>}
            </div>
            <Pagination page={paged.page} pageCount={paged.pageCount} onPage={paged.onPage} label="Projection pages" />
          </section>

          <section className="proj-about" aria-label="About the model">
            <h2>How the projections are made</h2>
            <ul>
              <li><b>What it learns.</b> For every player who played two seasons in a row since 2002-03 (about 8,000 cases), how each number changed from one season to the next. It learns that change from his age, games, per-game numbers, true shooting, usage and overall impact, and from his history: his level over the last three seasons, his best season so far and how long he has played.</li>
              <li><b>Stars and rising players.</b> How a player ages depends on how good he is, so the model has terms for age times level: an established star past 30 is not expected to fall like an average 34-year-old, and a young player already producing at a high level is expected to keep growing. Players also last longer now than in the 2000s, so recent seasons count more (a season six years older counts half) and the age effect can shift with the era. On a validation season these cut the under-projection of stars aged 32+ by more than half.</li>
              <li><b>How it was chosen.</b> Ridge regression or gradient-boosted trees, whichever had the lower error in cross-validation with players kept apart across folds, so one player never sits on both sides of a test. The extra features were chosen on 2023-24 → 2024-25, before looking at the test season.</li>
              <li><b>How it was tested.</b> A copy trained only on {proj.trained_on[0]?.replace(' -> ', ' → ')} projected {proj.test?.replace(' -> ', ' → ')}, a season it never saw, and is compared with two plain guesses: nobody changes, and the average change at each age.</li>
              <li><b>The likely range.</b> The 10th to 90th percentile of the misses on held-out players, measured separately for players 24 and under, whose seasons swing more. It is meant to hold the real number about 8 times in 10; on the test season it held {Math.round((proj.test_result[key]?.range_80_inside ?? 0) * 100)}% for {LABEL[key].toLowerCase()}.</li>
              <li><b>What it cannot know.</b> Injuries, trades, a new coach or role: a projection assumes the player plays next season in a similar situation.</li>
            </ul>
          </section>
        </>
      )}
    </>
  );
}
