import { useMemo } from 'react';
import { useSeasonView } from '../season';
import { useApp } from '../AppContext';
import { Avatar } from '../components/Avatar';
import { ChevronIcon } from '../components/Icons';
import { LoadError, Loading, PageHead, PlayerCell, RowActions, Segmented, TeamLogo } from '../components/Common';
import { TeamSelect } from '../components/Dropdown';
import { Pagination, usePaged } from '../components/Pagination';
import { formatStat, playsPosition, POSITIONS, qualifies, statByKey, minGames } from '../stats';
import { teamVars } from '../teamColors';
import type { PlayerDirectoryRow, ProjectionBand, ProjectionKey, Projections } from '../types';
import { useApi } from '../useApi';
import { usePersisted } from '../usePersisted';

const COLS = ['minutes', 'points', 'rebounds', 'assists', 'ts', 'usage', 'net_rating'];
const RANK_BY: [string, string][] = [['production', 'Game Score'], ['points', 'Points'], ['rebounds', 'Rebounds'], ['assists', 'Assists'], ['ts', 'TS%'], ['net_rating', 'Net rating']];
const AGES = [19, 20, 21, 22, 23, 24];

type Row = { p: PlayerDirectoryRow; age: number; v: number };
/** The numbers training/train_projections.py projects; any other ranking shows projected Game Score. */
const PROJECTED: ProjectionKey[] = ['production', 'points', 'rebounds', 'assists', 'ts', 'minutes'];
type Call = { row: Row; band: ProjectionBand; now: number | null; real: number | null };

/** A projection: the projected number, its likely range, and either the change from now or (checking) what happened. */
function ProjectionCell({ call, stat, checking }: { call?: Call; stat: ReturnType<typeof statByKey>; checking: boolean }) {
  if (!call) return <td><span className="proj-none">{checking ? 'No call a year ago' : '–'}</span></td>;
  const [lo, mid, hi] = call.band;
  const change = call.now == null ? null : mid - call.now;
  const inside = call.real != null && call.real >= lo && call.real <= hi;
  return (
    <td>
      <div className="proj-cell">
        <b>{formatStat(stat, mid)}</b>
        {checking
          ? call.real != null && <small className={`proj-real ${inside ? 'hit' : 'miss'}`}>real {formatStat(stat, call.real)}</small>
          : change != null && <small className={`proj-delta ${change >= 0 ? 'up' : 'down'}`}>{change >= 0 ? '▲' : '▼'} {Math.abs(change).toFixed(stat.digits)}</small>}
        <i className="proj-range" title="Likely range">{formatStat(stat, lo)} to {formatStat(stat, hi)}</i>
      </div>
    </td>
  );
}

export function YoungTalent() {
  const { players, totals, loading, error, open, navigate } = useApp();
  const season = useSeasonView();
  const [maxAge, setMaxAge] = usePersisted('young-age', '22');
  const [position, setPosition] = usePersisted('young-pos', '');
  const [club, setClub] = usePersisted('young-club', '');
  const [rankKey, setRankKey] = usePersisted('young-rank', 'production');
  const stat = statByKey(rankKey);
  const [view, setView] = usePersisted<'next' | 'check'>('young-proj', 'next');
  const { data: proj } = useApi<Projections>(`/players/projections?view=${view}`);
  const checking = view === 'check';
  const projKey: ProjectionKey = PROJECTED.includes(rankKey as ProjectionKey) ? (rankKey as ProjectionKey) : 'production';
  const projStat = statByKey(projKey);
  /** Everyone 24 or younger who passes the filters, best first by the chosen statistic. */
  const pool = useMemo(() => players.flatMap((p): Row[] => {
    const t = totals[p.player_id];
    const age = statByKey('age').get(p, t), v = stat.get(p, t);
    if (age == null || v == null || age > 24 || (p.games_played ?? 0) < minGames(20) || !qualifies(stat, t) || !playsPosition(p, position) || (club && p.club_full_name !== club)) return [];
    return [{ p, age, v }];
  }).sort((a, b) => (stat.lowerIsBetter ? a.v - b.v : b.v - a.v)), [players, totals, stat, position, club]);
  const rows = useMemo(() => pool.filter((r) => r.age <= Number(maxAge)), [pool, maxAge]);
  const bestByAge = useMemo(() => AGES.map((age) => ({ age, best: pool.find((r) => (age === 19 ? r.age <= 19 : r.age === age)) })), [pool]);
  const paged = usePaged(rows, 20, [maxAge, position, club, rankKey].join('|'));
  /** Each shown player's projection of the projected number, when the model made one. */
  const calls = useMemo(() => {
    const out = new Map<number, Call>();
    if (!proj) return out;
    for (const row of rows) {
      const id = String(row.p.player_id), held = proj.players[id], band = held?.[projKey];
      if (held && band) out.set(row.p.player_id, { row, band, now: held.now[projKey] ?? null, real: proj.actual?.[id]?.[projKey] ?? null });
    }
    return out;
  }, [proj, rows, projKey]);
  // Among players who already play 20 minutes a game: below that, a "jump" is mostly a small sample drifting back to normal.
  const jumps = useMemo(() => [...calls.values()].filter((c) => c.now != null && (c.row.p.minutes ?? 0) >= 20).sort((a, b) => (b.band[1] - b.now!) - (a.band[1] - a.now!)).slice(0, 4), [calls]);
  /** Checking last year's calls on the players shown: how many landed in range, and the average miss against "no change". */
  const check = useMemo(() => {
    const judged = [...calls.values()].filter((c) => c.real != null && c.now != null);
    if (!checking || !judged.length) return null;
    const inside = judged.filter((c) => c.real! >= c.band[0] && c.real! <= c.band[2]).length;
    const miss = (f: (c: Call) => number) => judged.reduce((t, c) => t + Math.abs(c.real! - f(c)), 0) / judged.length;
    return { n: judged.length, inside, model: miss((c) => c.band[1]), same: miss((c) => c.now!) };
  }, [calls, checking]);
  const tested = proj?.test_result[projKey];
  if (error) return <LoadError message={error} />;
  const values = rows.map((r) => r.v);
  const lo = Math.min(0, ...values), hi = Math.max(...values, 1e-9);
  const width = (v: number) => Math.max(2, ((v - lo) / (hi - lo || 1)) * 100);
  return (
    <>
      <PageHead season={false} title="Young talent" intro={`The best players by age in the ${season.long}, ranked by ${stat.label.toLowerCase()}. At least ${minGames(20)} ${minGames(20) === 1 ? 'game' : 'games'} played.`} />
      {!loading && (
        <section className="age-strip" aria-label="Best player at each age">
          {bestByAge.map(({ age, best }) => (
            <button type="button" key={age} className={`age-card ${Number(maxAge) >= age ? 'in' : ''}`} style={best ? teamVars(best.p.club_team_id) : undefined} disabled={!best} onClick={() => best && open(best.p.player_id)}>
              <span className="age-num">{age === 19 ? '≤19' : age}</span>
              {best ? <>
                <Avatar key={best.p.nba_player_id} name={best.p.full_name} nbaPlayerId={best.p.nba_player_id} className="age-photo" />
                <span className="age-name"><b>{best.p.full_name}</b><small><TeamLogo teamId={best.p.club_team_id} size={14} />{best.p.club}, {best.p.position}</small></span>
                <span className="age-value"><strong>{formatStat(stat, best.v)}</strong><small>{stat.short}</small></span>
              </> : <span className="age-name"><small>Nobody matches</small></span>}
            </button>
          ))}
        </section>
      )}
      <div className="filter-bar">
        <Segmented label="Maximum age" value={maxAge} options={[['20', '20 and under'], ['21', '21'], ['22', '22'], ['23', '23'], ['24', '24']]} onChange={setMaxAge} />
        <Segmented label="Rank by" value={rankKey} options={RANK_BY} onChange={setRankKey} />
        <Segmented label="Position" value={position} options={[['', 'All'], ...POSITIONS.map((p) => [p, `${p}s`] as [string, string])]} onChange={setPosition} />
        <TeamSelect value={club} onChange={setClub} />
        <span className="count-label">{rows.length} players</span>
      </div>
      {!loading && proj && (
        <section className="proj-band" aria-label="Next-season projections">
          <div className="section-head">
            <div>
              <h2>{checking ? `How last year's calls for ${proj.next} turned out` : `Biggest projected jumps in ${proj.next}`}</h2>
              <p className="count-label">{checking ? `Projected from ${proj.season}, before ${proj.next} was played, beside what really happened.` : `${projStat.label} per game, projected from ${proj.season} with a likely range, among players on 20 or more minutes a game.`}</p>
            </div>
            <div className="proj-head-actions">
              <Segmented label="Projections" value={view} options={[['next', 'Next season'], ['check', "Check last year's"]]} onChange={setView} />
              <button type="button" className="more-link" onClick={() => navigate('projections')}>Every player<ChevronIcon /></button>
            </div>
          </div>
          {jumps.length ? (
            <div className="jump-grid">
              {jumps.map(({ row: { p }, band, now, real }) => (
                <button type="button" key={p.player_id} className="age-card in jump-card" style={teamVars(p.club_team_id)} onClick={() => open(p.player_id)}>
                  <Avatar key={p.nba_player_id} name={p.full_name} nbaPlayerId={p.nba_player_id} className="age-photo" />
                  <span className="age-name"><b>{p.full_name}</b><small><TeamLogo teamId={p.club_team_id} size={14} />{p.club} · age {proj.players[String(p.player_id)].age}</small></span>
                  <span className="jump-line"><small>{formatStat(projStat, now)}</small><span aria-hidden="true">→</span><strong>{formatStat(projStat, band[1])}</strong><small>{projStat.short}</small></span>
                  <span className="proj-range">{formatStat(projStat, band[0])} to {formatStat(projStat, band[2])}{checking && real != null && <b className={real >= band[0] && real <= band[2] ? 'hit' : 'miss'}> · real {formatStat(projStat, real)}</b>}</span>
                </button>
              ))}
            </div>
          ) : <p className="status">No projections for the players shown.</p>}
          {check && <p className="proj-check">Of the {check.n} players shown with a call a year ago, <b>{check.inside}</b> ({Math.round((100 * check.inside) / check.n)}%) finished inside the likely range. Average miss: <b>{check.model.toFixed(projStat.digits)}</b> for the projection, {check.same.toFixed(projStat.digits)} for assuming nobody changes.</p>}
        </section>
      )}
      {loading ? <Loading /> : (
        <section className="panel">
          <div className="detail-records-scroll open">
            <table className="detail-records-table roster-table young-table">
              <thead><tr>{['Player', 'Age', ...COLS.filter((c) => c !== rankKey).map((c) => statByKey(c).short), stat.label, proj?.next ? `${proj.next} ${projStat.short}${checking ? ', called a year ago' : ', projected'}` : 'Projected', ''].map((h, i) => <th scope="col" key={i}>{h}</th>)}</tr></thead>
              <tbody>{paged.items.map(({ p, age, v }, i) => (
                <tr key={p.player_id}>
                  <th scope="row"><div className="ranked-cell"><span className="rank-no">{paged.offset + i + 1}</span><PlayerCell player={p} /></div></th>
                  <td><span className="age-pill">{age}</span></td>
                  {COLS.filter((c) => c !== rankKey).map((k) => <td key={k}>{formatStat(statByKey(k), statByKey(k).get(p, totals[p.player_id]))}</td>)}
                  <td><div className="score-cell"><b>{formatStat(stat, v)}</b><i className="rank-bar"><em style={{ width: `${width(v)}%` }} /></i></div></td>
                  <ProjectionCell call={calls.get(p.player_id)} stat={projStat} checking={checking} />
                  <td><RowActions player={p} /></td>
                </tr>
              ))}</tbody>
            </table>
            {!rows.length && <p className="status">Nobody matches these filters.</p>}
          </div>
          <Pagination page={paged.page} pageCount={paged.pageCount} onPage={paged.onPage} label="Young talent pages" />
        </section>
      )}
      {proj?.test && tested && (
        <p className="radar-note">How projections work: a model learned from {proj.trained_on.map((t) => t.replace(' -> ', ' → ')).join(' and ')} how players' numbers change from one season to the next, from their age, their season and their past seasons. Tested on {proj.test.replace(' -> ', ' → ')}, which it never saw, it missed {projStat.label.toLowerCase()} by {tested.mae.model.toFixed(2)} per game on average, against {tested.mae.same.toFixed(2)} for assuming nobody changes; the real number fell inside the likely range {Math.round(tested.range_80_inside * 100)}% of the time. A projection assumes the player plays next season.</p>
      )}
    </>
  );
}
