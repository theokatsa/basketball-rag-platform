import { useEffect, useMemo, useState } from 'react';
import { SeasonPicker } from './SeasonPicker';
import { KIND_LABEL, setScope, useSeasonView } from '../season';
import { playedIn, scopeRow, SeasonHistory } from './SeasonHistory';
import { useApp } from '../AppContext';
import { formatStat, qualifies, statByKey, minGames } from '../stats';
import type { Fit, Matchup, PartStat, PlayerDetailData, SeasonWeight, SimilarPlayerResult } from '../types';
import { useApi } from '../useApi';
import { teamVars } from '../teamColors';
import { fractionPct, radarMetrics, rankLabel } from '../utils';
import { Avatar } from './Avatar';
import { simulatedNote } from './MostViewed';
import { Loading, PlayerCell, RookieTag, Segmented, TeamLogo } from './Common';
import { signed } from './CourtZones';
import { MatchFeedback } from './Feedback';
import type { Verdict } from './Feedback';
import { useTeamList } from './Dropdown';
import { GameLogs } from './GameLogs';
import { BackIcon, CompareIcon, HeartIcon } from './Icons';
import { RadarChart, toneFor } from './RadarChart';
import { ShotChart } from './ShotChart';
import { Replacements } from './Replacements';
import { Comparables } from './Comparables';

type Props = { detail: PlayerDetailData | null; loading: boolean; error: string | null; onBack: () => void; onRetry?: () => void };
type Section = 'overview' | 'seasons' | 'shots' | 'games' | 'similar' | 'fit';
const SECTIONS: [Section, string][] = [['overview', 'Overview'], ['seasons', 'Seasons'], ['shots', 'Shot chart'], ['games', 'Game log'], ['similar', 'Similar players'], ['fit', 'Teammates and opponents']];

/** The bars show other things than the radar: efficiency, rates and impact. */
const BARS: [string, string[]][] = [
  ['Scoring', ['ts', 'efg', 'usage', 'fta', 'threes']],
  ['Creating', ['ast_pct', 'ast_to', 'turnovers']],
  ['Rebounding', ['oreb_pct', 'dreb_pct']],
  ['Defense', ['dfg_diff', 'def_rating', 'pf']],
  ['Impact', ['net_rating', 'pie', 'production']],
];
const formatHeight = (h: string) => (/^\d+-\d+$/.test(h) ? `${h.replace('-', "'")}"` : h);

/** Percentile ranks among rotation players (20 games, 12 minutes), optionally at one position. */
function Strengths({ detail }: { detail: PlayerDetailData }) {
  const { players, totals, byId } = useApp();
  const [scope, setScope] = useState<'position' | 'all'>('position');
  const { player, profile, stats } = detail;
  const view = useSeasonView();
  const latest = scopeRow(stats, view);
  const position = profile.position;
  const main = position?.split('-')[0] ?? '';
  const active = position ? scope : 'all';
  const row = byId.get(player.id);
  const groups = useMemo(() => {
    if (!row) return [];
    const pool = players.filter((p) => (p.games_played ?? 0) >= minGames(20) && (p.minutes ?? 0) >= 12 && (active === 'all' || (p.position ?? '').split('-')[0] === main));
    return BARS.map(([title, keys]) => [title, keys.flatMap((key) => {
      const s = statByKey(key), t = totals[player.id], v = s.get(row, t);
      if (v == null || !qualifies(s, t)) return [];
      const values = pool.filter((p) => qualifies(s, totals[p.player_id])).map((p) => s.get(p, totals[p.player_id])).filter((x): x is number => x != null);
      const beaten = values.filter((x) => (s.lowerIsBetter ? x > v : x < v)).length;
      return [{ s, v, share: values.length ? beaten / values.length : 0, rank: values.length - beaten, of: values.length }];
    })] as const).filter(([, list]) => list.length);
  }, [players, totals, row, player.id, active, main]);
  if (!latest) return null;
  return (
    <section className="panel wide">
      <div className="panel-header">
        <div><h2>Strengths</h2><p>{active === 'position' ? `Compared with other ${main.toLowerCase()}s` : 'Compared with every player'}</p></div>
        {position && <Segmented label="Comparison group" value={scope} options={[['position', `${main}s`], ['all', 'League']]} onChange={setScope} />}
      </div>
      <div className="profile-body wide">
        <div><h3 className="sub-head">Production</h3><RadarChart series={[{ name: player.full_name, color: '#ff6a13', metrics: radarMetrics(latest, active) }]} label={`Percentile radar chart for ${player.full_name}`} /><p className="radar-note">Box score totals per game.</p></div>
        <div><h3 className="sub-head">Efficiency and impact</h3>
          <div className="strength-groups">
            {groups.map(([title, list]) => (
              <div key={title}><h4>{title}</h4>{list.map(({ s, v, share, rank, of }) => <div key={s.key} className="strength-row" title={`${rank} of ${of}`}><span>{s.label}</span><b>{formatStat(s, v)}<small>{share >= 0.5 ? `top ${Math.max(1, Math.round((1 - share) * 100))}%` : `bottom ${Math.max(1, Math.round(share * 100))}%`}</small></b><i><em style={{ width: `${Math.max(2, share * 100)}%`, background: toneFor(share) }} /></i></div>)}</div>
            ))}
            {!groups.length && <p className="status">Too few minutes for these rates.</p>}
          </div>
        </div>
      </div>
    </section>
  );
}

const PART_ROWS: [string, string][] = [['q1', '1st quarter'], ['q2', '2nd quarter'], ['q3', '3rd quarter'], ['q4', '4th quarter'], ['overtime', 'Overtime'], ['first_half', '1st half'], ['second_half', '2nd half'], ['clutch', 'Clutch'], ['last_2_minutes', 'Last 2 min, close']];
const pct = (made: number, tried: number) => (tried ? `${((100 * made) / tried).toFixed(1)}%` : '–');
const each = (v: number, games: number, digits = 1) => (games ? (v / games).toFixed(digits) : '–');

/** Quarters, halves, overtime and clutch time: NBA.com's splits when loaded, else field goals from the shot chart. */
function GameParts({ playerId, shots, games }: { playerId: number; shots: PlayerDetailData['shots']; games: number }) {
  const { data, error } = useApi<PartStat[]>(`/players/${playerId}/parts`);
  const view = useSeasonView();
  const parts = new Map((data ?? []).map((p) => [p.part, p]));
  const fromShots = useMemo(() => {
    const out = new Map<number, { made: number; tried: number; points: number }>();
    for (const s of shots ?? []) {
      const key = Math.min(s.period, 5);
      const row = out.get(key) ?? { made: 0, tried: 0, points: 0 };
      row.tried += 1;
      if (s.shot_made) { row.made += 1; row.points += s.shot_type.startsWith('3') ? 3 : 2; }
      out.set(key, row);
    }
    return out;
  }, [shots]);
  if (error) return null;
  const loaded = parts.size > 0;
  const clutch = parts.get('clutch');
  return (
    <section className="panel wide parts-panel">
      <div className="panel-header"><div><h2>By quarter and in the clutch</h2><p>{loaded ? `${view.long}, NBA.com's quarter and clutch splits. Per game: over the games he played in that part.` : `${view.long}: field goals from the shot chart. Free throws and clutch time appear once NBA.com's splits are loaded.`}</p></div></div>
      {loaded && clutch && (
        <div className="parts-tiles">
          <div><span>Clutch points</span><b>{each(clutch.points, clutch.gp)}</b><small>per game, {clutch.points} in {clutch.gp} games</small></div>
          <div><span>Clutch shooting</span><b>{pct(clutch.fgm, clutch.fga)}</b><small>{clutch.fgm}/{clutch.fga} FG, {clutch.tpm}/{clutch.tpa} 3P, {clutch.ftm}/{clutch.fta} FT</small></div>
          <div><span>Clutch plus/minus</span><b className={clutch.plus_minus >= 0 ? 'up' : 'down'}>{clutch.plus_minus > 0 ? '+' : ''}{clutch.plus_minus}</b><small>{clutch.minutes.toFixed(0)} clutch minutes, {clutch.won}-{clutch.lost} in those games</small></div>
        </div>
      )}
      {!data ? <Loading height="12rem" /> : loaded ? (
        <div className="answer-table-wrap">
          <table className="answer-table parts-table">
            <thead><tr><th scope="col">Part</th><th scope="col" className="num">Games</th><th scope="col" className="num">Min</th><th scope="col" className="num">Pts</th><th scope="col" className="num">Reb</th><th scope="col" className="num">Ast</th><th scope="col" className="num">FG%</th><th scope="col" className="num">3P%</th><th scope="col" className="num">FT%</th><th scope="col" className="num">+/−</th></tr></thead>
            <tbody>{PART_ROWS.filter(([k]) => parts.has(k)).map(([k, label]) => { const p = parts.get(k)!; return (
              <tr key={k} className={k === 'clutch' || k === 'last_2_minutes' ? 'parts-clutch' : undefined}><th scope="row">{label}</th><td className="num">{p.gp}</td><td className="num">{each(p.minutes, p.gp)}</td><td className="num"><b>{each(p.points, p.gp)}</b></td><td className="num">{each(p.reb, p.gp)}</td><td className="num">{each(p.ast, p.gp)}</td><td className="num">{pct(p.fgm, p.fga)}</td><td className="num">{pct(p.tpm, p.tpa)}</td><td className="num">{pct(p.ftm, p.fta)}</td><td className="num">{each(p.plus_minus, p.gp)}</td></tr>
            ); })}</tbody>
          </table>
        </div>
      ) : shots == null ? <Loading height="10rem" /> : fromShots.size ? (
        <div className="parts-bars">
          {[1, 2, 3, 4, 5].filter((n) => fromShots.has(n)).map((n) => { const r = fromShots.get(n)!; const most = Math.max(...[...fromShots.values()].map((x) => x.points)); return (
            <div key={n}><span>{n <= 4 ? `Q${n}` : 'OT'}</span><i><em style={{ width: `${(100 * r.points) / (most || 1)}%` }} /></i><b>{each(r.points, games)}</b><small>{pct(r.made, r.tried)} FG</small></div>
          ); })}
          <p className="radar-note">Field-goal points per game by quarter ({games} games). Free throws are not in the shot chart.</p>
        </div>
      ) : <p className="status">No shots recorded in the {view.long}.</p>}
    </section>
  );
}

type Kind = 'overall' | 'style' | 'production';
const KINDS: [Kind, string][] = [['overall', 'Overall'], ['style', 'Playing style'], ['production', 'Production']];
const KIND_NOTES: Record<Kind, string> = {
  overall: 'The match compares 42 numbers: role, scoring, shot locations and types, shooting touch, passing, rebounding and defense. Which of them count most was learned from the data.',
  style: 'Only how a player plays: shot locations and types, passing, rebounding and defense. Minutes, volume and accuracy are left out.',
  production: 'The match compares twelve averages measured against the league. Percentages on few attempts are pulled toward average.',
};

function Similar({ similar: first, playerId }: { similar: SimilarPlayerResult[]; playerId: number }) {
  const [kind, setKind] = useState<Kind>('overall');
  const [variant, setVariant] = useState<'any' | 'younger' | 'better'>('any');
  const [span, setSpan] = useState<'seasons' | 'season'>('seasons');
  const [place, setPlace] = useState<'same' | 'any'>('same');
  const plain = kind === 'overall' && variant === 'any' && span === 'seasons' && place === 'same';
  const audience = useApi<{ viewers: number; rank: number | null; players: number; users: number; simulated: number }>(`/players/${playerId}/audience`);
  const alternative = useApi<SimilarPlayerResult[]>(plain ? null : `/players/${playerId}/similar?limit=6&kind=${kind}&variant=${variant}&span=${span}&position=${place}`);
  const similar = plain ? first : alternative.data ?? [];
  const { byId, user, compareIds, setCompareIds, go } = useApp();
  const [chosen, setChosen] = useState(0);
  const [votes, setVotes] = useState<Record<string, Verdict>>({});
  const [viewed, setViewed] = useState<{ player_id: number; viewers: number; audience: number }[] | null>(null);
  useEffect(() => {
    let cancelled = false;
    // Asked fresh every time: this list changes as people use the site.
    fetch(`/api/players/${playerId}/also-viewed`).then((r) => (r.ok ? r.json() : [])).then((list) => { if (!cancelled) setViewed(list); }).catch(() => { if (!cancelled) setViewed([]); });
    return () => { cancelled = true; };
  }, [playerId]);
  const own = byId.get(playerId);
  const focus = similar[chosen];
  const other = focus && byId.get(focus.player_id);
  const show = (v: number, percent: boolean) => `${v.toFixed(1)}${percent ? '%' : ''}`;
  const weights = (list: SeasonWeight[]) => list.map((w) => `${w.season} ${Math.round(w.weight * 100)}%`).join(', ');
  const compare = (id: number) => { setCompareIds([playerId, id, ...compareIds.filter((c) => c !== playerId && c !== id)].slice(0, 2)); go('compare'); };
  return (
    <>
      <section className="panel wide">
        <div className="panel-header"><div><h2>Similar players</h2><p>Pick one to see why.</p></div><div className="panel-tools similar-tools"><Segmented label="Compare by" value={kind} options={KINDS} onChange={(k) => { setKind(k); setChosen(0); }} /><Segmented label="Show" value={variant} options={[['any', 'Anyone'], ['younger', 'Younger'], ['better', 'Better']]} onChange={(v) => { setVariant(v); setChosen(0); }} /><Segmented label="Position" value={place} options={[['same', 'Same position'], ['any', 'Any position']]} onChange={(v) => { setPlace(v); setChosen(0); }} />{kind !== 'production' && <Segmented label="Seasons" value={span} options={[['seasons', 'All seasons'], ['season', 'This season']]} onChange={(v) => { setSpan(v); setChosen(0); }} />}</div></div>
        {kind !== 'production' && span === 'seasons' && (similar[0]?.own_seasons?.length ?? 0) > 0 && <p className="radar-note similar-span-note">Every player is described by his seasons up to this one, the latest counting most: {own?.full_name ?? 'this player'} is {weights(similar[0].own_seasons ?? [])}. The weights were measured: they are the mix that best finds a player’s own next season.</p>}
        {!plain && alternative.error ? <p className="status error">{alternative.error}</p> : !plain && !alternative.data ? <Loading height="18rem" /> : !similar.length ? <p className="status">No player matches.</p> : (
          <div className="similar-split">
            <div className="similar-pick" role="group" aria-label="Similar players">
              {similar.map((r, i) => { const p = byId.get(r.player_id); return p && <button type="button" key={r.player_id} style={teamVars(p.club_team_id)} aria-pressed={i === chosen} onClick={() => setChosen(i)}><Avatar key={p.nba_player_id} name={p.full_name} nbaPlayerId={p.nba_player_id} className="player-thumb" /><span><b>{p.full_name}</b><small>{p.club}, {p.position}</small></span><strong>{Math.round(r.similarity * 100)}%</strong></button>; })}
            </div>
            {focus && other && own && (
              <div className="why">
                <div className="why-head"><h3>Why {other.full_name}?</h3><button type="button" className="ghost-button" onClick={() => compare(other.player_id)}><CompareIcon />Full comparison</button></div>
                {focus.archetype && <p>Type of player: {focus.archetype.toLowerCase()}.</p>}
                {focus.areas.length > 0 && <div className="simple-bars">{focus.areas.map((a) => <div key={a.label}><span>{a.label}</span><b>{Math.round(a.closeness * 100)}%</b><i><em style={{ width: `${a.closeness * 100}%` }} /></i></div>)}</div>}
                {focus.shared_traits.length > 0 && <p>Shared strengths: {focus.shared_traits.join(', ')}.</p>}
                <table className="why-table">
                  <thead><tr><th scope="col">Closest numbers</th><th scope="col">{own.full_name}</th><th scope="col">{other.full_name}</th><th scope="col">Match</th></tr></thead>
                  <tbody>{focus.alike.map((t) => <tr key={t.label}><th scope="row">{t.label}</th><td>{show(t.own, t.percent)}</td><td>{show(t.other, t.percent)}</td><td><i><em style={{ width: `${t.closeness * 100}%` }} /></i></td></tr>)}</tbody>
                  {focus.apart.length > 0 && <><thead><tr><th scope="col" colSpan={4}>Where they differ</th></tr></thead><tbody>{focus.apart.map((t) => <tr key={t.label}><th scope="row">{t.label}</th><td>{show(t.own, t.percent)}</td><td>{show(t.other, t.percent)}</td><td><i className="low"><em style={{ width: `${Math.max(4, t.closeness * 100)}%` }} /></i></td></tr>)}</tbody></>}
                </table>
                <p className="radar-note">{KIND_NOTES[kind]} A typical pair of players scores 10%.{span === 'seasons' && kind !== 'production' && focus.seasons?.length ? ` ${other.full_name}: ${weights(focus.seasons)}. Numbers are weighted the same way.` : ''}</p>
                <MatchFeedback playerId={playerId} otherId={other.player_id} otherName={other.full_name} kind={kind} variant={variant} rank={chosen + 1} similarity={focus.similarity} votes={votes} onVote={(key, v) => setVotes((all) => ({ ...all, [key]: v }))} />
                <PlayerCell player={other} note="Open profile" />
              </div>
            )}
          </div>
        )}
      </section>
      <section className="panel wide">
        <div className="panel-header"><div><h2>Users who viewed {own?.full_name ?? 'this player'} also viewed</h2><p>Learned from which pages are opened in the same visit{audience.data ? `. ${audience.data.viewers} users viewed this player${audience.data.rank ? `, number ${audience.data.rank} of ${audience.data.players}` : ''}. ${simulatedNote(audience.data)}` : ''}</p></div></div>
        {viewed == null ? <Loading height="5rem" /> : viewed.length ? <div className="suggest-grid">{viewed.map((v) => { const p = byId.get(v.player_id); return p && <PlayerCell key={v.player_id} player={p} note={`${v.viewers} of ${v.audience} ${v.audience === 1 ? 'viewer' : 'viewers'}`} />; })}</div> : <p className="status">{user ? 'Nothing yet. It fills up as people look at several players in one visit.' : 'Nothing yet. Sign in and your visits help build this list.'}</p>}
      </section>
    </>
  );
}

function FitPanels({ playerId }: { playerId: number }) {
  const { byId } = useApp();
  const teams = useTeamList();
  const { data, error } = useApi<Fit>(`/insights/players/${playerId}/fit`);
  if (error) return <section className="panel wide"><p className="status">No teammate and opponent data for this player.</p></section>;
  if (!data) return <div className="wide"><Loading height="24rem" /></div>;
  const matchups = (title: string, note: string, rows: Matchup[]) => (
    <div className="fit-list"><h3>{title}</h3><p>{note}</p>
      {rows.length ? <ul>{rows.slice(0, 5).map((m) => { const p = byId.get(m.other_id); return p && <li key={m.other_id}><PlayerCell player={p} note={`${m.points.toFixed(0)} pts, ${m.fgm}/${m.fga} FG in ${m.possessions.toFixed(0)} possessions`} /><span className="fit-figure"><b>{m.per100.toFixed(0)}</b><small>usually {m.expected.toFixed(0)}</small></span></li>; })}</ul> : <p className="status">Not enough tracked possessions.</p>}
    </div>
  );
  const pairs = [...data.pairs];
  const teamRow = (t: Fit['teams'][number]) => { const team = teams.find((x) => x.id === t.team_id); return <li key={t.team_id}><span className="team-inline"><TeamLogo teamId={t.team_id} size={30} /><span><b>{team?.name}</b><small>{t.games} games, {t.points.toFixed(1)} pts, {t.rebounds.toFixed(1)} reb, {t.assists.toFixed(1)} ast</small></span></span><span className="fit-figure"><b>{t.game_score.toFixed(1)}</b><small>Game Score</small></span></li>; };
  const pairRow = (x: Fit['pairs'][number]) => { const p = byId.get(x.other_id); return p && <li key={`${x.other_id}${x.nba_team_id}`}><PlayerCell player={p} note={`${x.minutes.toFixed(0)} minutes together`} /><span className="fit-figure"><b className={x.net_rating > 0 ? 'up' : 'down'}>{signed(x.net_rating)}</b><small>net per 100</small></span></li>; };
  return (
    <>
      <section className="panel wide">
        <div className="panel-header"><div><h2>Ideal teammates</h2><p>Players on other teams who cover weaker skills without needing the same ball</p></div></div>
        <div className="ideal-grid">{data.ideal_teammates.map((t) => { const p = byId.get(t.player_id); return p && <article key={t.player_id} style={teamVars(p.club_team_id)}><PlayerCell player={p} /><p>{t.reasons.length ? `Brings ${t.reasons.join(', ')}.` : 'Strong all-round fit.'}</p><small>{t.usage.toFixed(0)}% usage, overall score {t.score}</small></article>; })}</div>
        <p className="radar-note">Skills below average that a teammate should cover: {data.skills.filter((s) => s.z < -0.25).sort((a, b) => a.z - b.z).slice(0, 4).map((s) => s.label).join(', ') || 'none stand out'}. This is a statistical fit, not a trained model.</p>
      </section>
      <section className="panel wide">
        <div className="panel-header"><div><h2>Who could replace him</h2><p>Players on other teams who play like him, are as good, and fit next to his best teammates</p></div></div>
        <Replacements playerId={playerId} heading={false} />
      </section>
      {pairs.length > 0 && (
        <section className="panel wide">
          <div className="panel-header"><div><h2>Actual pairings</h2><p>Team net rating with both on the court, at least 200 minutes</p></div></div>
          <div className="fit-cols"><div className="fit-list"><h3>Best</h3><ul>{pairs.slice(0, 5).map(pairRow)}</ul></div><div className="fit-list"><h3>Worst</h3><ul>{pairs.slice(Math.max(5, pairs.length - 5)).reverse().map(pairRow)}</ul></div></div>
        </section>
      )}
      <section className="panel wide">
        <div className="panel-header"><div><h2>Best and worst opponents</h2><p>Points per 100 possessions in tracked matchups of at least 25 possessions. Small samples count less in the order.</p></div></div>
        <div className="fit-cols four">
          {matchups('Easiest defenders', 'Scores more than usual against them', data.easiest_defenders)}
          {matchups('Toughest defenders', 'Scores less than usual against them', data.toughest_defenders)}
          {matchups('Defends well', 'They score less than usual', data.best_stops)}
          {matchups('Struggles to defend', 'They score more than usual', data.worst_stops)}
        </div>
      </section>
      {data.teams.length > 5 && (
        <section className="panel wide">
          <div className="panel-header"><div><h2>Teams faced</h2><p>Average Game Score, at least 2 games</p></div></div>
          <div className="fit-cols"><div className="fit-list"><h3>Best against</h3><ul>{data.teams.slice(0, 5).map(teamRow)}</ul></div><div className="fit-list"><h3>Worst against</h3><ul>{data.teams.slice(-5).reverse().map(teamRow)}</ul></div></div>
        </section>
      )}
    </>
  );
}

export function PlayerDetail({ detail, loading, error, onBack, onRetry }: Props) {
  const { favoriteIds, toggleFavorite, compareWith, byId, go, user } = useApp();
  const view = useSeasonView();
  const [section, setSection] = useState<Section>('overview');
  // A player who did not reach these playoffs is shown with that season's regular season instead.
  const missedPlayoffs = detail != null && view.kind === 'playoffs' && !scopeRow(detail.stats, view) && detail.stats.some((s) => s.season === view.season && s.kind === 'regular');
  useEffect(() => { if (missedPlayoffs) setScope({ season: view.season, kind: 'regular' }, view.list?.current); }, [missedPlayoffs, view.season, view.list]);
  if (!detail) {
    return (
      <section className="player-detail">
        <div className="detail-topbar"><button type="button" className="back-button" onClick={onBack}><BackIcon />Back</button></div>
        {loading && !error
          ? <div className="skeleton-block" aria-busy="true" aria-label="Loading player"><span className="skeleton" style={{ height: '13rem' }} /><span className="skeleton" style={{ height: '6rem' }} /><span className="skeleton" style={{ height: '20rem' }} /></div>
          : <div className="panel load-failed"><p className="status error" role="alert">{error ?? 'Player not found.'}</p>{error && onRetry && <button type="button" className="ghost-button accent" onClick={onRetry}>Try again</button>}</div>}
      </section>
    );
  }
  const { player, profile, stats, logs, shots, similar } = detail;
  const favorite = favoriteIds.includes(player.id);
  const row = byId.get(player.id);
  // The row of the season and kind of games the site shows; a player may have none (no playoffs).
  const latest = scopeRow(stats, view);
  const facts = [row?.club_full_name, profile.position, profile.age != null && `${profile.age} years old`, profile.height && formatHeight(profile.height), profile.weight && `${profile.weight} lb`].filter(Boolean);
  const tiles: [string, string, number | null][] = latest
    ? [
        ['Points', latest.points.toFixed(1), latest.points_rank], ['Rebounds', latest.rebounds.toFixed(1), latest.rebounds_rank], ['Assists', latest.assists.toFixed(1), latest.assists_rank],
        ['Steals', latest.steals.toFixed(1), latest.steals_rank], ['Blocks', latest.blocks.toFixed(1), latest.blocks_rank], ['Turnovers', latest.turnovers.toFixed(1), null],
        ['Minutes', latest.minutes.toFixed(1), null], ['FG%', fractionPct(latest.field_goal_pct), latest.field_goal_rank], ['3P%', fractionPct(latest.three_point_pct), latest.three_point_rank], ['FT%', fractionPct(latest.free_throw_pct), latest.free_throw_rank],
      ]
    : [];
  return (
    <section className={`player-detail tab-${section}`} style={teamVars(row?.club_team_id)}>
      <div className="detail-topbar">
        <div className="detail-topbar-left"><button type="button" className="back-button" onClick={onBack}><BackIcon />Back</button><SeasonPicker played={playedIn(stats)} /></div>
        <div className="detail-actions">
          <button type="button" className="ghost-button accent" onClick={() => setSection('shots')}>Shot chart</button>
          <button type="button" className="ghost-button" onClick={() => go('report', player.id)}>Scouting report</button>
          <button type="button" className="ghost-button" onClick={() => compareWith(player.id)}><CompareIcon />Compare with…</button>
          {user && <button type="button" className="ghost-button" aria-pressed={favorite} onClick={() => toggleFavorite(player.id)}><HeartIcon filled={favorite} />{favorite ? 'Shortlisted' : 'Shortlist'}</button>}
        </div>
      </div>

      <header className="detail-hero team-tint" style={teamVars(row?.club_team_id)}>
        <span className="detail-hero-logo"><TeamLogo teamId={row?.club_team_id ?? null} size={360} /></span>
        <div className="detail-hero-main">
          <Avatar name={player.full_name} nbaPlayerId={player.nba_player_id} className="detail-mark" />
          <div className="detail-title">
            <h2>{player.full_name}</h2>
            <ul className="fact-list">{facts.map((fact) => <li key={String(fact)}>{fact}</li>)}</ul>
          </div>
          {latest && <p className="hero-season">{latest.season}{latest.kind !== 'regular' && <span className="kind-tag">{KIND_LABEL[latest.kind]}</span>}{latest.is_rookie && <RookieTag season={latest.season} long />}<span>{latest.games_played} {latest.games_played === 1 ? 'game' : 'games'}</span></p>}
        </div>
        {latest
          ? <dl className="stat-tiles">{tiles.map(([label, value, rank]) => <div key={label} className={rank != null && rank <= 25 ? 'elite' : ''}><dt>{label}</dt><dd>{value}</dd><dd className="tile-note">{rank != null ? `${rankLabel(rank)} in league` : 'per game'}</dd></div>)}</dl>
          : <p className="scope-missing">{player.full_name} did not play in the {view.long}.{stats.length > 0 && <button type="button" className="link-button" onClick={() => setSection('seasons')}>See all seasons</button>}</p>}
      </header>

      <nav className="section-tabs" aria-label="Profile sections">{SECTIONS.map(([key, label]) => <button type="button" key={key} aria-current={section === key ? 'true' : undefined} onClick={() => setSection(key)}>{label}</button>)}</nav>

      <div className="detail-grid">
        {section === 'overview' && <Strengths detail={detail} />}
        {section === 'overview' && latest && <GameParts playerId={player.id} shots={shots} games={latest.games_played} />}
        {section === 'seasons' && <SeasonHistory stats={stats} />}
        {section === 'shots' && <section className="panel wide"><div className="panel-header"><div><h2>Shot chart</h2></div></div>{shots ? <ShotChart shots={shots} /> : <span className="skeleton" style={{ height: '30rem' }} />}</section>}
        {section === 'games' && (logs ? <GameLogs logs={logs} /> : <section className="panel wide"><span className="skeleton" style={{ height: '20rem' }} /></section>)}
        {section === 'similar' && <Similar similar={similar} playerId={player.id} />}
        {section === 'similar' && <Comparables playerId={player.id} />}
        {section === 'fit' && <FitPanels playerId={player.id} />}
      </div>
    </section>
  );
}
