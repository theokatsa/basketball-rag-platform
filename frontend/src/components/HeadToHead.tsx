import { useMemo, useState } from 'react';
import { KIND_LABEL, useSeasonView } from '../season';
import type { GameKind } from '../season';
import type { CSSProperties } from 'react';
import { useApp } from '../AppContext';
import { teamVars } from '../teamColors';
import type { GameLog, HeadToHead as Duel, HeadToHeadHistory } from '../types';
import { useApi } from '../useApi';
import { formatDate } from '../utils';
import { Avatar } from './Avatar';
import { Loading, Segmented, TeamLogo } from './Common';
import type { Entry, Logs } from './CompareTrends';
import { logStat } from './logStats';

const AVERAGES = ['points', 'rebounds', 'assists', 'steals', 'blocks', 'turnovers', 'ts', 'minutes', 'game_score'];
/** Possessions at the scorer's own rate mixed in, the same as on the server. */
const PRIOR = 60;
const pct = (made: number, att: number) => (att ? `${((made / att) * 100).toFixed(0)}%` : '–');
const clock = (seconds: number) => `${Math.floor(seconds / 60)}:${String(seconds % 60).padStart(2, '0')}`;
const gameScore = (l: GameLog) => logStat('game_score').value(l) ?? 0;

type Meeting = { id: string; date: string; a: GameLog; b: GameLog; season?: string; kind?: GameKind };
/** Games both played on opposite teams. Ids say which team each was on that night. */
function meetingsOf(a: GameLog[], b: GameLog[]): Meeting[] {
  const other = new Map(b.map((l) => [l.nba_game_id, l]));
  return a.flatMap((l) => { const m = other.get(l.nba_game_id); return m && l.nba_game_id && m.opponent_id !== l.opponent_id ? [{ id: l.nba_game_id, date: l.game_date ?? '', a: l, b: m }] : []; });
}

/** Matchup tracking of every season added up; the usual rate is weighted by possessions. */
function totalDuel(list: Duel[]): Duel | undefined {
  if (!list.length) return undefined;
  const sum = (k: keyof Duel) => list.reduce((t, d) => t + (d[k] as number), 0);
  const possessions = sum('possessions');
  return { ...list[0], games: sum('games'), seconds: sum('seconds'), possessions, points: sum('points'), fgm: sum('fgm'), fga: sum('fga'), tpm: sum('tpm'), tpa: sum('tpa'), ftm: sum('ftm'), fta: sum('fta'), ast: sum('ast'), tov: sum('tov'), blk: sum('blk'),
    usual: possessions ? list.reduce((t, d) => t + d.usual * d.possessions, 0) / possessions : list[0].usual };
}
const kindText = (kind?: GameKind) => (kind && kind !== 'regular' ? ` ${KIND_LABEL[kind].toLowerCase()}` : '');

/** One direction of the matchup: what the scorer did while this defender guarded them. */
function Guarding({ scorer, defender, duel }: { scorer: Entry; defender: Entry; duel?: Duel }) {
  if (!duel || duel.possessions < 1) return <div className="guard none"><h4>{scorer.p.full_name} against {defender.p.full_name}</h4><p className="status">Not tracked against each other for at least 5 possessions.</p></div>;
  const per100 = (duel.points / duel.possessions) * 100;
  const edge = ((duel.points + (PRIOR * duel.usual) / 100) / (duel.possessions + PRIOR)) * 100 - duel.usual;
  const scale = Math.max(per100, duel.usual, 1) * 1.1;
  const verdict = duel.possessions < 25 ? 'Too few possessions to judge' : edge > 2 ? `${scorer.p.full_name.split(' ').slice(-1)} scores more than usual` : edge < -2 ? `${defender.p.full_name.split(' ').slice(-1)} holds them below their average` : 'Close to the usual level';
  const facts: [string, string][] = [['Field goals', `${duel.fgm}/${duel.fga}, ${pct(duel.fgm, duel.fga)}`], ['Threes', `${duel.tpm}/${duel.tpa}`], ['Free throws', `${duel.ftm}/${duel.fta}`], ['Points', duel.points.toFixed(0)], ['Assists', duel.ast.toFixed(0)], ['Turnovers forced', duel.tov.toFixed(0)], ['Shots blocked', duel.blk.toFixed(0)], ['Time guarded', `${clock(duel.seconds)} in ${duel.games} ${duel.games === 1 ? 'game' : 'games'}`]];
  return (
    <div className="guard" style={{ '--side': scorer.color } as CSSProperties}>
      <h4>{scorer.p.full_name} against {defender.p.full_name}</h4>
      <div className="guard-main"><strong>{per100.toFixed(0)}</strong><span>points per 100 possessions<small>{duel.possessions.toFixed(0)} possessions tracked</small></span></div>
      <div className="guard-bars"><span>Here</span><i><em style={{ width: `${(per100 / scale) * 100}%` }} /></i><b>{per100.toFixed(0)}</b><span>Usually</span><i className="usual"><em style={{ width: `${(duel.usual / scale) * 100}%` }} /></i><b>{duel.usual.toFixed(0)}</b></div>
      <p className={`guard-verdict ${duel.possessions < 25 ? '' : edge > 2 ? 'up' : edge < -2 ? 'down' : ''}`}>{verdict}</p>
      <dl>{facts.map(([label, value]) => <div key={label}><dt>{label}</dt><dd>{value}</dd></div>)}</dl>
    </div>
  );
}

export function HeadToHead({ entries, logs, duels }: { entries: Entry[]; logs: Logs | null; duels: Duel[] | null }) {
  const { openGame } = useApp();
  const season = useSeasonView();
  const pairs = useMemo(() => entries.flatMap((a, i) => entries.slice(i + 1).map((b) => [a, b] as const)), [entries]);
  const [chosen, setChosen] = useState(0);
  const [span, setSpan] = useState<'season' | 'all'>('season');
  const history = useApi<HeadToHeadHistory>(span === 'all' ? `/insights/head-to-head/history?ids=${entries.map((e) => e.id).join(',')}` : null);
  const [a, b] = pairs[Math.min(chosen, pairs.length - 1)];
  const all = span === 'all';
  const meetings = useMemo<Meeting[]>(() => {
    if (!all) return logs ? meetingsOf(logs[a.id] ?? [], logs[b.id] ?? []) : [];
    return (history.data?.meetings ?? []).flatMap((m) => {
      const [x, y] = m.a.player_id === a.id ? [m.a, m.b] : [m.b, m.a];
      return x.player_id === a.id && y.player_id === b.id ? [{ id: m.nba_game_id, date: m.game_date, a: x, b: y, season: m.season, kind: m.kind }] : [];
    });
  }, [all, logs, history.data, a.id, b.id]);
  const pairDuels = (off: number, def: number) => (all ? (history.data?.duels ?? []) : (duels ?? [])).filter((d) => d.off_player_id === off && d.def_player_id === def);
  const duel = (off: number, def: number) => (all ? totalDuel(pairDuels(off, def)) : pairDuels(off, def)[0]);
  const together = (history.data?.together ?? []).filter((t) => t.players.includes(a.id) && t.players.includes(b.id));
  const bySeason = useMemo(() => {
    const groups = new Map<string, Meeting[]>();
    for (const m of meetings) { const key = `${m.season}|${m.kind}`; groups.set(key, [...(groups.get(key) ?? []), m]); }
    return [...groups.entries()].map(([key, list]) => { const [s, k] = key.split('|'); return { season: s, kind: k as GameKind, list }; });
  }, [meetings]);
  if (!logs || !duels || (all && !history.data && !history.error)) return <section className="panel"><Loading height="20rem" /></section>;
  const wins = [meetings.filter((m) => m.a.won).length, meetings.filter((m) => m.b.won).length];
  const better = [meetings.filter((m) => gameScore(m.a) > gameScore(m.b)).length, meetings.filter((m) => gameScore(m.b) > gameScore(m.a)).length];
  const where = all ? 'all seasons' : 'this season';
  const face = (e: Entry, i: number) => (
    <div className={`duel-face ${i ? 'right' : ''}`} style={{ ...teamVars(e.p.club_team_id), '--side': e.color } as CSSProperties}>
      <span className="duel-logo"><TeamLogo teamId={e.p.club_team_id} size={170} /></span>
      <Avatar key={e.p.nba_player_id} name={e.p.full_name} nbaPlayerId={e.p.nba_player_id} className="podium-photo" />
      <span className="duel-name"><b>{e.p.full_name}</b><small>{e.p.club_full_name}</small></span>
    </div>
  );
  const surname = (e: Entry) => e.p.full_name.split(' ').slice(-1)[0];
  return (
    <section className="panel duel">
      <div className="panel-header">
        <div><h2>Head to head</h2><p>{all ? `Every game against each other from ${history.data?.seasons[history.data.seasons.length - 1] ?? ''} to ${history.data?.seasons[0] ?? ''}, playoffs included, and what happens when one guards the other` : `Games against each other in the ${season.long}, and what happens when one guards the other`}</p></div>
        <div className="panel-tools"><Segmented label="Seasons" value={span} options={[['season', season.label], ['all', 'All seasons']]} onChange={setSpan} /></div>
      </div>
      {all && history.error && <p className="status error">{history.error}</p>}
      {pairs.length > 1 && <div className="duel-pairs" role="group" aria-label="Pair of players">{pairs.map(([x, y], i) => <button type="button" key={`${x.id}-${y.id}`} aria-pressed={x.id === a.id && y.id === b.id} onClick={() => setChosen(i)}><i style={{ background: x.color }} />{x.p.full_name}<em>vs</em><i style={{ background: y.color }} />{y.p.full_name}</button>)}</div>}
      <div className="duel-hero">
        {face(a, 0)}
        <div className="duel-score">{meetings.length ? <><p><strong>{wins[0]}</strong><span>–</span><strong>{wins[1]}</strong></p><small>wins in {meetings.length} {meetings.length === 1 ? 'meeting' : 'meetings'}{all ? ', all seasons' : ''}</small><small>Better Game Score: {better[0]}–{better[1]}</small></> : <small>{!all && a.p.club_team_id === b.p.club_team_id ? 'Teammates: no games against each other' : `No games against each other ${where}`}</small>}</div>
        {face(b, 1)}
      </div>
      {all && together.length > 0 && (
        <p className="duel-together">Teammates: {together.map((t) => `${t.season}${kindText(t.kind)} with the ${t.team_name}, ${t.games} ${t.games === 1 ? 'game' : 'games'} together`).join('; ')}.</p>
      )}
      {all && bySeason.length > 1 && (
        <div className="duel-seasons">
          <h3 className="sub-head">Season by season</h3>
          <table className="why-table">
            <thead><tr><th scope="col">Season</th><th scope="col">Meetings</th><th scope="col">Wins</th><th scope="col">{surname(a)} points</th><th scope="col">{surname(b)} points</th></tr></thead>
            <tbody>{bySeason.map((r) => {
              const avg = (side: 'a' | 'b') => (r.list.reduce((t, m) => t + m[side].points, 0) / r.list.length).toFixed(1);
              return <tr key={`${r.season}${r.kind}`}><th scope="row">{r.season}{kindText(r.kind)}</th><td>{r.list.length}</td><td>{r.list.filter((m) => m.a.won).length}–{r.list.filter((m) => m.b.won).length}</td><td>{avg('a')}</td><td>{avg('b')}</td></tr>;
            })}</tbody>
          </table>
        </div>
      )}
      {meetings.length > 0 && (
        <div className="duel-cols">
          <div>
            <h3 className="sub-head">Averages when they meet</h3>
            <div className="duel-averages">
              {AVERAGES.map((key) => {
                const s = logStat(key), va = s.average(meetings.map((m) => m.a)), vb = s.average(meetings.map((m) => m.b));
                const usual = all ? [null, null] : [s.average(logs[a.id] ?? []), s.average(logs[b.id] ?? [])];
                const max = Math.max(Math.abs(va ?? 0), Math.abs(vb ?? 0), 0.001);
                const lead = va == null || vb == null || va === vb || key === 'minutes' ? -1 : (va > vb) !== (key === 'turnovers') ? 0 : 1;
                const side = (v: number | null, i: number) => <span className={lead === i ? 'better' : ''}>{v == null ? '–' : s.text(v)}<small>{usual[i] == null ? '' : `season ${s.text(usual[i] as number)}`}</small></span>;
                return <div key={key}>{side(va, 0)}<i className="left"><em style={{ width: `${(Math.abs(va ?? 0) / max) * 100}%`, background: a.color }} /></i><b>{s.label}</b><i><em style={{ width: `${(Math.abs(vb ?? 0) / max) * 100}%`, background: b.color }} /></i>{side(vb, 1)}</div>;
              })}
            </div>
          </div>
          <div>
            <h3 className="sub-head">Every meeting</h3>
            <ul className="duel-games">
              {meetings.map((m) => <li key={m.id}><button type="button" onClick={() => openGame(m.id)}><span className="duel-date">{formatDate(m.date)}<small>{m.season ? `${m.season}${kindText(m.kind)} · ` : ''}{m.a.won ? surname(a) : surname(b)} won {Math.max(m.a.team_points, m.a.opponent_points)}–{Math.min(m.a.team_points, m.a.opponent_points)}</small></span>{[m.a, m.b].map((l, i) => { const top = gameScore(l) > gameScore(i ? m.a : m.b); return <span key={i} className={`duel-line ${top ? 'better' : ''}`} style={{ '--side': i ? b.color : a.color } as CSSProperties}><b>{l.points}</b> pts <b>{l.rebounds}</b> reb <b>{l.assists}</b> ast<small>{l.field_goals_made}/{l.field_goals_attempted} FG, Game Score {gameScore(l).toFixed(1)}</small></span>; })}</button></li>)}
            </ul>
          </div>
        </div>
      )}
      <h3 className="sub-head second">When they guard each other{all ? ', all seasons' : ''}</h3>
      <div className="guard-cols"><Guarding scorer={a} defender={b} duel={duel(a.id, b.id)} /><Guarding scorer={b} defender={a} duel={duel(b.id, a.id)} /></div>
      {all && [...pairDuels(a.id, b.id), ...pairDuels(b.id, a.id)].length > 0 && <p className="radar-note">Tracked in {[...new Set([...pairDuels(a.id, b.id), ...pairDuels(b.id, a.id)].map((d) => `${d.season}${kindText(d.kind)}`))].join(', ')}. Each scorer’s usual rate is his own in each of those seasons, weighted by possessions.</p>}
      <p className="radar-note">Guarding data is the NBA’s matchup tracking: the time one defender was the main one on a scorer. The verdict mixes in {PRIOR} possessions at the scorer’s usual rate, so a short hot streak does not decide it.</p>
    </section>
  );
}
