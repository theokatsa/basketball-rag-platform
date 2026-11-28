import { useEffect, useMemo, useState } from 'react';
import { useSeasonView } from '../season';
import { useApp } from '../AppContext';
import { Avatar } from '../components/Avatar';
import { LoadError, Loading, PlayerCell, RowActions, Segmented, TeamLogo } from '../components/Common';
import { SeasonPicker } from '../components/SeasonPicker';
import { TeamSelect } from '../components/Dropdown';
import { Pagination, usePaged } from '../components/Pagination';
import { formatStat, hasRate, playsPosition, POSITIONS, qualifies, RATE_NOTE, rateQualifies, RATES, rateValue, STAT_GROUPS, statByKey, STATS } from '../stats';
import type { Rate, StatDef } from '../stats';
import { teamVars } from '../teamColors';
import type { PlayerDirectoryRow } from '../types';
import { usePersisted } from '../usePersisted';

const SIZE = 25;
/** What to read next to a statistic: volume beside efficiency, risk beside reward. */
const BESIDE: Record<string, string[]> = {
  Scoring: ['ts', 'usage', 'assists'], Shooting: ['points', 'three', 'ft', 'usage'], Playmaking: ['ast_to', 'turnovers', 'usage', 'points'],
  Rebounding: ['oreb', 'dreb', 'dreb_pct', 'blocks'], Defense: ['steals', 'blocks', 'dfg_diff', 'def_rating'], Impact: ['points', 'ts', 'net_rating', 'plus_minus'], Other: ['points', 'rebounds', 'assists'],
};
const mainPosition = (p: PlayerDirectoryRow) => (p.position ?? '').split('-')[0];
/** The address names the ranking (#top/assists, #top/assists/rookies/per36), so it can be bookmarked and shared. */
function readHash() {
  const [, stat, ...flags] = window.location.hash.slice(1).split('/');
  const rate = flags.find((f): f is Rate => f === 'per36' || f === 'per100') ?? 'game';
  return { stat: STATS.some((s) => s.key === stat) ? stat : null, rookies: flags.includes('rookies'), rate };
}
const rateSuffix = (rate: Rate) => (rate === 'per36' ? '/36' : rate === 'per100' ? '/100' : '');
const mean = (values: number[]) => (values.length ? values.reduce((s, v) => s + v, 0) / values.length : null);

export function TopPlayers() {
  const { players, totals, loading, error, open } = useApp();
  const [storedKey, setStoredKey] = usePersisted('top-stat', 'points');
  const [position, setPosition] = usePersisted('top-position', '');
  const [club, setClub] = usePersisted('top-club', '');
  /** 'rookies': the ranking among the season's rookies; standings and averages still measure the whole league. */
  const [storedGroup, setStoredGroup] = usePersisted<'' | 'rookies'>('top-group', '');
  const [storedRate, setStoredRate] = usePersisted<Rate>('top-rate', 'game');
  // The address wins when it names a ranking (a shared or bookmarked link, or one edited by hand); otherwise the
  // page shows what this tab chose last. Every choice is written back to the address, replacing the entry, so Back
  // still leaves the page instead of stepping through statistics.
  const [url, setUrl] = useState(readHash);
  useEffect(() => {
    const sync = () => setUrl(readHash());
    window.addEventListener('hashchange', sync);
    return () => window.removeEventListener('hashchange', sync);
  }, []);
  const key = url.stat ?? storedKey;
  const group: '' | 'rookies' = url.stat ? (url.rookies ? 'rookies' : '') : storedGroup;
  const rateChoice: Rate = url.stat ? url.rate : storedRate;
  const choose = (next: { key?: string; group?: '' | 'rookies'; rate?: Rate }) => {
    const k = next.key ?? key, g = next.group ?? group, r = next.rate ?? rateChoice;
    setStoredKey(k); setStoredGroup(g); setStoredRate(r);
    window.history.replaceState(window.history.state, '', `#top/${k}${g ? '/rookies' : ''}${r !== 'game' ? `/${r}` : ''}`);
    setUrl(readHash());
  };
  const setKey = (k: string) => choose({ key: k });
  const setGroup = (g: '' | 'rookies') => choose({ group: g });
  const setRate = (r: Rate) => choose({ rate: r });
  const rookies = group === 'rookies';
  const { kind, label: seasonLabel } = useSeasonView();
  // Each kind of games keeps its own minimum; the slider ends at the longest run of games in it.
  const most = useMemo(() => Math.max(1, ...players.map((p) => p.games_played ?? 0)), [players]);
  // One minimum per kind of games. Until someone moves the slider: 40 of 82 games, or a third of the longest playoff run.
  const [chosen, setChosen] = usePersisted<Partial<Record<string, number>>>('top-games-by-kind', {});
  const minGames = Math.min(chosen[kind] ?? (kind === 'regular' ? 40 : Math.max(1, Math.round(most / 3))), most);
  const setMinGames = (n: number) => setChosen((all) => ({ ...all, [kind]: n }));
  const gamesWord = minGames === 1 ? 'game' : 'games';
  const stat = statByKey(key);
  /** Per game, per 36 minutes or per 100 possessions: only counting statistics have a rate to change. */
  const rate: Rate = hasRate(stat) ? rateChoice : 'game';
  const valueOf = (p: PlayerDirectoryRow) => rateValue(stat, p, totals[p.player_id], rate);
  /** Everyone who qualifies, before the team and position filters: the yardstick for the comparison. */
  const pool = useMemo(() => players
    .filter((p) => (p.games_played ?? 0) >= minGames && qualifies(stat, totals[p.player_id]) && rateQualifies(rate, totals[p.player_id]))
    .map((p) => ({ p, v: valueOf(p) }))
    .filter((r): r is { p: typeof r.p; v: number } => r.v != null), [players, totals, stat, minGames, rate]); // eslint-disable-line react-hooks/exhaustive-deps
  const ranked = useMemo(() => pool.filter(({ p }) => (!rookies || p.is_rookie) && playsPosition(p, position) && (!club || p.club_full_name === club)).sort((a, b) => (stat.lowerIsBetter ? a.v - b.v : b.v - a.v)), [pool, stat, position, club, rookies]);
  const base = useMemo(() => {
    const values = pool.map((r) => r.v), average = mean(values);
    const spread = average == null ? 0 : Math.sqrt(mean(values.map((v) => (v - average) ** 2)) ?? 0);
    const byPosition = Object.fromEntries(POSITIONS.map((name) => [name, mean(pool.filter((r) => mainPosition(r.p) === name).map((r) => r.v))]));
    const rookieAverage = mean(pool.filter((r) => r.p.is_rookie).map((r) => r.v));
    // The league's range, for the bars: the worst qualified value is an empty bar, the best a full one.
    const low = values.length ? Math.min(...values) : 0, high = values.length ? Math.max(...values) : 0;
    return { average, spread, rookieAverage, low, high, byPosition: byPosition as Record<string, number | null> };
  }, [pool]);
  const paged = usePaged(ranked, SIZE, [key, position, club, minGames, group, rate].join('|'));
  if (error) return <LoadError message={error} />;
  const rows = paged.items.filter((_, i) => paged.offset + i >= 3);
  const beside = (BESIDE[stat.group] ?? []).filter((k) => k !== key).map(statByKey).filter((s, i, all) => s.key !== key && all.findIndex((x) => x.key === s.key) === i).slice(0, 3);
  const better = (gap: number) => (stat.lowerIsBetter ? gap < 0 : gap > 0);
  const gapText = (v: number, from: number | null) => { if (from == null) return null; const gap = v - from; return { gap, text: `${gap > 0 ? '+' : ''}${gap.toFixed(stat.digits || 1)}` }; };
  const standing = (v: number) => { const beaten = pool.filter((r) => (stat.lowerIsBetter ? r.v > v : r.v < v)).length; return Math.max(1, Math.round((1 - beaten / Math.max(1, pool.length)) * 100)); };
  const shown = (s: StatDef, p: PlayerDirectoryRow) => formatStat(s, rateValue(s, p, totals[p.player_id], rate));
  const short = (s: StatDef) => `${s.short}${hasRate(s) ? rateSuffix(rate) : ''}`;
  const gapCell = (v: number, from: number | null) => { const g = gapText(v, from); return g ? <span className={`gap ${Math.abs(g.gap) < 0.05 ? '' : better(g.gap) ? 'good' : 'bad'}`}>{g.text}</span> : <span className="gap">–</span>; };
  /** How far along the league's range a value sits, 0 to 1, the better end full (lower-is-better statistics flip). */
  const reach = (v: number) => { const span = base.high - base.low; if (span <= 0) return 1; const share = (v - base.low) / span; return Math.min(1, Math.max(0, stat.lowerIsBetter ? 1 - share : share)); };
  const leader = ranked[0], runnerUp = ranked[1];
  const margin = leader && runnerUp ? Math.abs(leader.v - runnerUp.v) : null;
  const intro = `${rookies ? 'The season’s rookies, ranked among themselves and measured against the whole league.' : 'The league’s best in every category, measured against everyone who qualifies.'}${stat.lowerIsBetter ? ' Lower is better for this statistic.' : ''}`;
  return (
    <div className="top-page">
      <header className="top-head">
        <div className="top-head-main">
          <span className="hero-kicker">{rookies ? 'Top rookies' : 'Top players'} · {stat.group}</span>
          <div className="page-title"><h1>{stat.label}{rate !== 'game' && <small className="top-rate">{RATE_NOTE[rate]}</small>}</h1><SeasonPicker /></div>
          <p>{intro}</p>
        </div>
        {!loading && leader && (
          <dl className="hero-proof top-proof">
            <div><dt>{formatStat(stat, leader.v)}</dt><dd>{rookies ? 'best rookie' : 'league leader'}</dd></div>
            {margin != null && <div><dt>{margin.toFixed(stat.digits || 1)}{stat.suffix ?? ''}</dt><dd>ahead of 2nd</dd></div>}
            {base.average != null && <div><dt>{formatStat(stat, base.average)}</dt><dd>league average</dd></div>}
            <div><dt>{ranked.length}</dt><dd>{rookies ? 'rookies' : 'players'} qualified</dd></div>
          </dl>
        )}
      </header>

      <section className="top-controls" aria-label="Choose the ranking">
        <div className="stat-board">
          <Segmented label="Category" value={stat.group} options={STAT_GROUPS.map((g) => [g, g])} onChange={(g) => setKey(STATS.find((s) => s.group === g)!.key)} />
          <div className="stat-tabs" role="group" aria-label="Statistic">{STATS.filter((s) => s.group === stat.group).map((s) => <button key={s.key} type="button" aria-pressed={s.key === key} onClick={() => setKey(s.key)}>{s.label}</button>)}</div>
        </div>
        <div className="filter-bar">
          <Segmented label="Players" value={group} options={[['', 'Everyone'], ['rookies', 'Rookies']]} onChange={setGroup} />
          {hasRate(stat) && <Segmented label="Rate" value={rate} options={RATES} onChange={setRate} />}
          <TeamSelect value={club} onChange={setClub} />
          <Segmented label="Position" value={position} options={[['', 'All'], ...POSITIONS.map((p) => [p, `${p}s`] as [string, string])]} onChange={setPosition} />
          <label className="inline-range">At least {minGames} {gamesWord}<input type="range" min={1} max={most} value={minGames} onChange={(e) => setMinGames(Number(e.target.value))} /></label>
          <span className="count-label">{ranked.length} {rookies ? 'rookies ' : ''}qualified{stat.attempts ? `, minimum ${stat.attempts[1]} ${stat.unit ?? 'attempts'}` : ''}{rate !== 'game' ? ', 500+ minutes' : ''}</span>
        </div>
      </section>

      {loading ? <Loading /> : !ranked.length ? <div className="empty-state"><p>{rookies ? 'No rookie qualifies.' : 'Nobody qualifies.'}</p><small>Lower the minimum games or widen the filters.</small></div> : (
        <>
          {paged.page === 1 && (
            <section className="top-podium-band" aria-label={`The top three, ${seasonLabel}`}>
              <div className="podium">
                {ranked.slice(0, 3).map(({ p, v }, i) => {
                  const g = gapText(v, base.average);
                  return (
                    <button type="button" key={p.player_id} className={`podium-card team-tint place-${i + 1}`} style={teamVars(p.club_team_id)} onClick={() => open(p.player_id)}>
                      <span className="podium-rank">{i + 1}</span>
                      <span className="podium-team"><TeamLogo teamId={p.club_team_id} size={44} /></span>
                      <span className="podium-photo-wrap">
                        <Avatar key={p.nba_player_id} name={p.full_name} nbaPlayerId={p.nba_player_id} className="podium-photo" />
                        {i === 0 && <span className="slide-crown" title={rookies ? 'Best rookie' : 'League leader'}><svg viewBox="0 0 24 16" aria-hidden="true"><path d="M2 14 1 3l6 5 5-7 5 7 6-5-1 11z" /><path d="M2 15.2h20" /></svg><span className="visually-hidden">{rookies ? 'Best rookie' : 'League leader'}</span></span>}
                      </span>
                      <span className="podium-info">
                        <b>{p.full_name}</b><small>{p.club_full_name}</small>
                        <strong>{formatStat(stat, v)}</strong>
                        <i className="reach" aria-hidden="true"><em style={{ width: `${reach(v) * 100}%` }} /></i>
                        {g && <small className="podium-gap">{g.text} against the league average</small>}
                        {beside.length > 0 && <span className="podium-beside">{beside.map((s) => <span key={s.key} title={s.label}><b>{shown(s, p)}</b>{short(s)}</span>)}</span>}
                      </span>
                    </button>
                  );
                })}
              </div>
              {base.average != null && (
                <p className="league-line">
                  <span>League average <b>{formatStat(stat, base.average)}</b></span>
                  {base.rookieAverage != null && <span>Rookies <b>{formatStat(stat, base.rookieAverage)}</b></span>}
                  {POSITIONS.map((name) => base.byPosition[name] != null && <span key={name}>{name}s <b>{formatStat(stat, base.byPosition[name])}</b></span>)}
                  <span>{pool.length} players with at least {minGames} {gamesWord}</span>
                </p>
              )}
            </section>
          )}
          {rows.length > 0 && (
            <section className="panel top-board">
              <div className="top-board-head">
                <h2>{paged.page === 1 ? `Ranks 4 to ${paged.offset + paged.items.length}` : `Ranks ${paged.offset + 1} to ${paged.offset + paged.items.length}`}</h2>
                <p>The bar shows where each value sits between the league’s worst and best qualified player.</p>
              </div>
              <div className="detail-records-scroll open">
                <table className="detail-records-table top-table">
                  <thead><tr><th scope="col">Player</th><th scope="col" className="main" title={`${stat.label} ${RATE_NOTE[rate]}`}>{short(stat)}</th><th scope="col">vs league</th><th scope="col">vs position</th><th scope="col">Standing</th>{beside.map((s) => <th scope="col" key={s.key} title={hasRate(s) ? `${s.label} ${RATE_NOTE[rate]}` : s.label}>{short(s)}</th>)}<th scope="col" title="Games played">GP</th><th scope="col"><span className="visually-hidden">Actions</span></th></tr></thead>
                  <tbody>
                    {rows.map(({ p, v }, i) => {
                      const top = standing(v);
                      return (
                        <tr key={p.player_id} style={teamVars(p.club_team_id)} className="team-row">
                          <th scope="row"><div className="ranked-cell"><span className="rank-badge">{paged.offset + i + (paged.page === 1 ? 4 : 1)}</span><TeamLogo teamId={p.club_team_id} size={30} /><PlayerCell player={p} rookieTag={!rookies} /></div></th>
                          <td className="main"><span className="main-value">{formatStat(stat, v)}</span><i className="reach" aria-hidden="true"><em style={{ width: `${reach(v) * 100}%` }} /></i></td>
                          <td>{gapCell(v, base.average)}</td><td>{gapCell(v, base.byPosition[mainPosition(p)] ?? null)}</td>
                          <td><span className={`standing ${top <= 10 ? 'elite' : top <= 33 ? 'good' : ''}`}>{top <= 50 ? `Top ${top}%` : `Bottom ${Math.max(1, 101 - top)}%`}</span></td>
                          {beside.map((s) => <td key={s.key}>{shown(s, p)}</td>)}
                          <td>{p.games_played}</td>
                          <td><RowActions player={p} /></td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
              <p className="radar-note">Averages count every qualified player once. {base.spread > 0 && `About two thirds of them are within ${base.spread.toFixed(stat.digits || 1)}${stat.suffix ?? ''} of the league average.`}{rate === 'per36' && ' Per 36 minutes scales each player’s season to 36 minutes on court; it needs 500 minutes.'}{rate === 'per100' && ' Per 100 possessions uses the pace while each player was on court, so fast and slow teams compare fairly; it needs 500 minutes.'}{stat.key === 'production' && ' Game Score sums scoring, rebounds, assists and defense, minus misses, turnovers and fouls.'}{stat.key === 'dfg_diff' && ' This is how much worse (minus) or better (plus) opponents shoot than usual when this player guards them.'}</p>
            </section>
          )}
          <Pagination page={paged.page} pageCount={paged.pageCount} onPage={(p) => { paged.onPage(p); window.scrollTo({ top: 0 }); }} label="Ranking pages" />
        </>
      )}
    </div>
  );
}
