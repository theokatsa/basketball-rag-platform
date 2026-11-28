import { useMemo, useRef } from 'react';
import { useApp } from '../AppContext';
import { Avatar } from '../components/Avatar';
import { LoadError, Loading, RowActions, Segmented, TeamLogo } from '../components/Common';
import { Pagination, usePaged } from '../components/Pagination';
import { SeasonPicker } from '../components/SeasonPicker';
import { formatStat, hasRate, minGames, playsPosition, POSITIONS, production, qualifies, RATE_NOTE, RATES, rateValue, statByKey } from '../stats';
import type { Rate, StatDef } from '../stats';
import { useSeasonView } from '../season';
import { teamVars } from '../teamColors';
import type { PlayerDirectoryRow } from '../types';
import { usePersisted } from '../usePersisted';

/** The categories of the rookie leaders, as NBA.com lists them. */
const LEADERS = ['points', 'rebounds', 'assists', 'steals', 'blocks', 'threes', 'fg', 'minutes'];
/** The columns of the rookie table: every leader category and the shooting and impact numbers beside them. */
const COLUMNS = ['games_played', 'minutes', 'points', 'rebounds', 'assists', 'steals', 'blocks', 'threes', 'fg', 'three', 'ft', 'ts', 'production'];
/** Counts and playing time are not achievements: no medals in their columns. */
const NEUTRAL = new Set(['games_played', 'minutes']);
const MEDALS = ['gold', 'silver', 'bronze'];
const LADDER = 10;
const SIZE = 15;
const mean = (values: number[]) => (values.length ? values.reduce((s, v) => s + v, 0) / values.length : null);

/**
 * The season's rookie class: the ladder (by Game Score, a box-score measure, not a forecast of the award), the
 * leaders in each category, and every rookie in one sortable table, so no statistic needs another page.
 * Rookies are the NBA's own list for the season.
 */
export function Rookies() {
  const { players, totals, loading, error, open, showRookies } = useApp();
  const season = useSeasonView();
  const [sortKey, setSortKey] = usePersisted('rk-sort', 'production');
  const [rate, setRate] = usePersisted<Rate>('rk-rate', 'game');
  const [position, setPosition] = usePersisted('rk-pos', '');
  const [chosenGames, setGames] = usePersisted<number | null>('rk-games', null);
  const table = useRef<HTMLElement>(null);
  const rookies = useMemo(() => players.filter((p) => p.is_rookie), [players]);
  const least = minGames(20);
  const regulars = useMemo(() => rookies.filter((p) => (p.games_played ?? 0) >= least), [rookies, least]);
  const ladder = useMemo(() => regulars
    .map((p) => ({ p, v: production(totals[p.player_id]) }))
    .filter((r): r is { p: PlayerDirectoryRow; v: number } => r.v != null)
    .sort((a, b) => b.v - a.v).slice(0, LADDER), [regulars, totals]);
  const leaders = useMemo(() => LEADERS.map((key) => {
    const s = statByKey(key);
    const list = regulars
      .filter((p) => qualifies(s, totals[p.player_id]))
      .map((p) => ({ p, v: s.get(p, totals[p.player_id]) }))
      .filter((r): r is { p: PlayerDirectoryRow; v: number } => r.v != null)
      .sort((a, b) => (s.lowerIsBetter ? a.v - b.v : b.v - a.v)).slice(0, 5);
    return { s, list };
  }), [regulars, totals]);

  // The table: every rookie with enough games, any column to sort by, per game or per minutes or possessions.
  const most = Math.max(1, ...rookies.map((p) => p.games_played ?? 0));
  const tableGames = Math.min(chosenGames ?? minGames(10), most);
  const sorted = statByKey(sortKey);
  /** A cell's value: a dash when a percentage has too few attempts, or a per-minute rate too few minutes. */
  const value = (s: StatDef, p: PlayerDirectoryRow) => {
    const t = totals[p.player_id];
    if (!qualifies(s, t)) return null;
    return rate !== 'game' && hasRate(s) && (!t || t.minutes < 100) ? null : rateValue(s, p, t, rate);
  };
  const rows = useMemo(() => rookies
    .filter((p) => (p.games_played ?? 0) >= tableGames && playsPosition(p, position))
    .map((p) => ({ p, v: value(sorted, p) }))
    .sort((a, b) => (a.v == null ? 1 : b.v == null ? -1 : sorted.lowerIsBetter ? a.v - b.v : b.v - a.v)),
  [rookies, tableGames, position, sorted, rate, totals]); // eslint-disable-line react-hooks/exhaustive-deps
  /** The best three values of each column among the table's rookies with the regular minimum of games (as the leader
   *  cards): they get medals, so a hot dozen games does not outshine a season. */
  const podium = useMemo(() => new Map(COLUMNS.filter((k) => !NEUTRAL.has(k)).map((k) => {
    const s = statByKey(k);
    const values = rows.filter(({ p }) => (p.games_played ?? 0) >= least).map(({ p }) => value(s, p)).filter((v): v is number => v != null).sort((a, b) => (s.lowerIsBetter ? a - b : b - a));
    return [k, values.slice(0, 3)];
  })), [rows, least]); // eslint-disable-line react-hooks/exhaustive-deps
  const paged = usePaged(rows, SIZE, [sortKey, rate, position, tableGames].join('|'));
  /** "See all" on a leader card: the table below, sorted by that statistic, scrolled into view. */
  const seeAll = (key: string) => { setSortKey(key); setPosition(''); table.current?.scrollIntoView({ behavior: 'smooth', block: 'start' }); };

  const ages = rookies.map((p) => statByKey('age').get(p, totals[p.player_id])).filter((a): a is number => a != null);
  const averageAge = mean(ages);
  const youngest = ages.length ? Math.min(...ages) : null;

  if (error) return <LoadError message={error} />;
  const gamesWord = (n: number) => (n === 1 ? 'game' : 'games');
  const line = (p: PlayerDirectoryRow) => ['points', 'rebounds', 'assists'].map((k) => { const s = statByKey(k); return `${formatStat(s, s.get(p, totals[p.player_id]))} ${s.short}`; }).join(' · ');
  const head = (s: StatDef) => `${s.short}${rate === 'per36' && hasRate(s) ? '/36' : rate === 'per100' && hasRate(s) ? '/100' : ''}`;
  return (
    <div className="top-page rookies-page">
      <header className="top-head">
        <div className="top-head-main">
          <span className="hero-kicker">Rookie class · {season.label}</span>
          <div className="page-title"><h1>Rookies</h1><SeasonPicker /></div>
          <p>Players in their first NBA season, as the NBA counts them: who leads the class, who leads each category, and every rookie’s numbers below.</p>
        </div>
        {!loading && rookies.length > 0 && (
          <dl className="hero-proof top-proof">
            <div><dt>{rookies.length}</dt><dd>rookies played</dd></div>
            <div><dt>{regulars.length}</dt><dd>with {least}+ {gamesWord(least)}</dd></div>
            {averageAge != null && <div><dt>{averageAge.toFixed(1)}</dt><dd>average age</dd></div>}
            {youngest != null && <div><dt>{youngest}</dt><dd>youngest</dd></div>}
          </dl>
        )}
      </header>

      {loading ? <Loading /> : !rookies.length ? (
        <div className="empty-state"><p>No rookies in the {season.long}.</p><small>Pick another season, or the regular season.</small></div>
      ) : (
        <>
          <section className="top-podium-band rk-band" aria-labelledby="rk-ladder-title">
            <div className="rk-head">
              <h2 id="rk-ladder-title">Rookie ladder</h2>
              <p>By Game Score per game (points, rebounds, assists, steals and blocks, minus misses, turnovers and fouls), among rookies with at least {least} {gamesWord(least)}. A box-score ranking, not a forecast of the award.</p>
            </div>
            {!ladder.length ? <p className="rk-none">No rookie has played {least} {gamesWord(least)} yet.</p> : (
              <>
                <div className="podium">
                  {ladder.slice(0, 3).map(({ p, v }, i) => (
                    <button type="button" key={p.player_id} className={`podium-card team-tint place-${i + 1}`} style={teamVars(p.club_team_id)} onClick={() => open(p.player_id)}>
                      <span className="podium-rank">{i + 1}</span>
                      <span className="podium-team"><TeamLogo teamId={p.club_team_id} size={44} /></span>
                      <span className="podium-photo-wrap">
                        <Avatar key={p.nba_player_id} name={p.full_name} nbaPlayerId={p.nba_player_id} className="podium-photo" />
                        {i === 0 && <span className="slide-crown" title="Top of the ladder"><svg viewBox="0 0 24 16" aria-hidden="true"><path d="M2 14 1 3l6 5 5-7 5 7 6-5-1 11z" /><path d="M2 15.2h20" /></svg><span className="visually-hidden">Top of the ladder</span></span>}
                      </span>
                      <span className="podium-info">
                        <b>{p.full_name}</b><small>{p.club_full_name}{p.position ? `, ${p.position}` : ''}</small>
                        <strong>{v.toFixed(1)}</strong><small className="podium-gap">Game Score per game</small>
                        <span className="podium-beside">{['points', 'rebounds', 'assists'].map((k) => { const s = statByKey(k); return <span key={k}><b>{formatStat(s, s.get(p, totals[p.player_id]))}</b>{s.short}</span>; })}</span>
                      </span>
                    </button>
                  ))}
                </div>
                {ladder.length > 3 && (
                  <ol className="rk-ladder-list" start={4}>
                    {ladder.slice(3).map(({ p, v }, i) => (
                      <li key={p.player_id} style={teamVars(p.club_team_id)}>
                        <button type="button" onClick={() => open(p.player_id)}>
                          <span className="rk-rank">{i + 4}</span>
                          <Avatar key={p.nba_player_id} name={p.full_name} nbaPlayerId={p.nba_player_id} className="rk-photo" />
                          <span className="rk-who"><b>{p.full_name}</b><small><TeamLogo teamId={p.club_team_id} size={16} />{[p.club, p.position].filter(Boolean).join(', ')}</small></span>
                          <span className="rk-line">{line(p)}</span>
                          <span className="rk-score"><strong>{v.toFixed(1)}</strong><small>GmSc</small></span>
                        </button>
                      </li>
                    ))}
                  </ol>
                )}
              </>
            )}
          </section>

          <section className="rk-leaders" aria-label="Rookie leaders">
            {leaders.map(({ s, list }) => (
              <article key={s.key} className="panel rk-board">
                <header><h3>{s.label}{s.suffix === '%' ? ' percentage' : ''}</h3><button type="button" className="link-button" onClick={() => seeAll(s.key)}>See all</button></header>
                {list.length ? (
                  <ol>
                    {list.map(({ p, v }, i) => (
                      <li key={p.player_id} style={teamVars(p.club_team_id)}>
                        <button type="button" onClick={() => open(p.player_id)}>
                          <span className="rk-pos">{i + 1}</span>
                          <Avatar key={p.nba_player_id} name={p.full_name} nbaPlayerId={p.nba_player_id} className="player-thumb" />
                          <span className="rk-who"><b>{p.full_name}</b><small>{p.club ?? '–'}</small></span>
                          <strong>{formatStat(s, v)}</strong>
                        </button>
                      </li>
                    ))}
                  </ol>
                ) : <p className="rk-none">Nobody qualifies{s.attempts ? ` (at least ${s.attempts[1]} ${s.unit ?? 'attempts'} over a full season)` : ''}.</p>}
              </article>
            ))}
          </section>

          <section className="panel top-board rk-table-panel" ref={table} aria-labelledby="rk-table-title">
            <div className="top-board-head">
              <h2 id="rk-table-title">Every rookie</h2>
              <p>Click a heading to sort. Gold, silver and bronze mark the class’s best three in each column, among rookies with {least}+ games.</p>
            </div>
            <div className="filter-bar rk-tools">
              <Segmented label="Rate" value={rate} options={RATES} onChange={setRate} />
              <Segmented label="Position" value={position} options={[['', 'All'], ...POSITIONS.map((p) => [p, `${p}s`] as [string, string])]} onChange={setPosition} />
              <label className="inline-range">At least {tableGames} {gamesWord(tableGames)}<input type="range" min={1} max={most} value={tableGames} onChange={(e) => setGames(Number(e.target.value))} /></label>
              <span className="count-label">{rows.length} rookies, sorted by {sorted.label.toLowerCase()}{hasRate(sorted) && rate !== 'game' ? ` ${RATE_NOTE[rate]}` : ''}</span>
            </div>
            {!rows.length ? <p className="status">No rookie matches. Lower the minimum games.</p> : (
              <div className="detail-records-scroll open">
                <table className="detail-records-table top-table rk-table">
                  <thead>
                    <tr>
                      <th scope="col">Rookie</th>
                      {COLUMNS.map((k) => { const s = statByKey(k), on = k === sortKey; return (
                        <th scope="col" key={k} className={on ? 'sorted' : undefined} aria-sort={on ? (s.lowerIsBetter ? 'ascending' : 'descending') : 'none'} title={s.label}>
                          <button type="button" className="sort-heading" onClick={() => setSortKey(k)}>{head(s)}{on && <span className="sort-mark" aria-hidden="true">▼</span>}</button>
                        </th>
                      ); })}
                      <th scope="col"><span className="visually-hidden">Actions</span></th>
                    </tr>
                  </thead>
                  <tbody>
                    {paged.items.map(({ p }, i) => (
                      <tr key={p.player_id} className="team-row" style={teamVars(p.club_team_id)}>
                        <th scope="row">
                          <div className="ranked-cell">
                            <span className="rank-badge">{paged.offset + i + 1}</span>
                            <button type="button" className="player-link player-cell" onClick={() => open(p.player_id)}>
                              <Avatar key={p.nba_player_id} name={p.full_name} nbaPlayerId={p.nba_player_id} className="player-thumb" />
                              <span className="player-cell-text"><span className="player-name">{p.full_name}</span><small>{[p.club, p.position].filter(Boolean).join(', ')}</small></span>
                            </button>
                          </div>
                        </th>
                        {COLUMNS.map((k) => {
                          const s = statByKey(k), v = value(s, p), place = v == null ? -1 : (podium.get(k) ?? []).indexOf(v);
                          return <td key={k} className={k === sortKey ? 'main' : undefined}>{place >= 0 ? <span className={`stat-badge medal ${MEDALS[place]}`}>{formatStat(s, v)}</span> : formatStat(s, v)}</td>;
                        })}
                        <td><RowActions player={p} /></td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
            <Pagination page={paged.page} pageCount={paged.pageCount} onPage={paged.onPage} label="Rookie pages" />
            <p className="radar-note">Percentages need enough attempts (as on the rest of the site) and per-minute rates 100 minutes, or they show a dash. <button type="button" className="link-button" onClick={() => showRookies()}>Open the rookies in the player table</button> for more columns and filters.</p>
          </section>
        </>
      )}
    </div>
  );
}
