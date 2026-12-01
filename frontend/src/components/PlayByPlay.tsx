import { useMemo, useState } from 'react';
import { useApp } from '../AppContext';
import { colorVars } from '../teamColors';
import type { TeamColor } from '../teamColors';
import type { GameDetail, PbpEvent, PbpPerson, PlayByPlayData, TeamBox } from '../types';
import { useApi } from '../useApi';
import { Avatar } from './Avatar';
import { Loading, Segmented } from './Common';

/** What the chips filter by. Assists are the made shots someone passed to. */
const TYPES = [
  ['made', 'Made shots'], ['missed', 'Missed shots'], ['ft', 'Free throws'], ['assist', 'Assists'], ['rebound', 'Rebounds'], ['steal', 'Steals'],
  ['block', 'Blocks'], ['turnover', 'Turnovers'], ['foul', 'Fouls'], ['sub', 'Substitutions'], ['other', 'Timeouts and other'],
] as const;
type TypeKey = (typeof TYPES)[number][0];
const DEFAULT_TYPES: TypeKey[] = ['made', 'missed', 'ft', 'assist', 'rebound', 'steal', 'block', 'turnover', 'foul'];

function typesOf(e: PbpEvent): TypeKey[] {
  switch (e.kind) {
    case 'shot': return e.made ? (e.assist ? ['made', 'assist'] : ['made']) : ['missed'];
    case 'free_throw': return ['ft'];
    case 'rebound': case 'steal': case 'block': case 'turnover': case 'foul': return [e.kind];
    case 'substitution': return ['sub'];
    default: return ['other'];
  }
}

const periodName = (p: number) => (p > 4 ? (p === 5 ? 'OT' : `OT${p - 4}`) : `Q${p}`);
const periodLong = (p: number) => (p > 4 ? (p === 5 ? 'Overtime' : `Overtime ${p - 4}`) : `${['1st', '2nd', '3rd', '4th'][p - 1]} quarter`);
const lower = (s: string | null) => (s ?? '').toLowerCase();

/** One line in plain words, built from the parsed fields (NBA.com's own text is the tooltip). */
function sentence(e: PbpEvent): string {
  switch (e.kind) {
    case 'shot': return `${e.made ? 'Makes' : 'Misses'} ${e.distance ? `${e.distance} ft ` : ''}${e.value === 3 ? 'three' : 'two'}${e.subtype ? `, ${lower(e.subtype)}` : ''}`;
    case 'free_throw': return `${e.made ? 'Makes' : 'Misses'} ${lower(e.subtype) || 'free throw'}`;
    case 'rebound': return e.team_rebound ? `Team rebound${e.offensive ? ', offensive' : ''}` : `${e.offensive ? 'Offensive' : 'Defensive'} rebound`;
    case 'steal': return 'Steal';
    case 'block': return 'Block';
    case 'turnover': return `Turnover${e.subtype ? `: ${lower(e.subtype)}` : ''}`;
    case 'foul': return `${e.subtype ?? 'Personal'} foul${e.personal ? '' : ' (not a personal foul)'}`;
    case 'timeout': return `Timeout${e.subtype ? ` (${lower(e.subtype)})` : ''}`;
    case 'period': return `${e.subtype === 'start' ? 'Start' : 'End'} of the ${periodLong(e.period).toLowerCase()}`;
    case 'violation': return `Violation${e.subtype ? `: ${lower(e.subtype)}` : ''}`;
    default: return e.text;
  }
}

type Line = { pts: number; fgm: number; fga: number; tpm: number; tpa: number; ftm: number; fta: number; oreb: number; dreb: number; ast: number; stl: number; blk: number; tov: number; pf: number };
const empty = (): Line => ({ pts: 0, fgm: 0, fga: 0, tpm: 0, tpa: 0, ftm: 0, fta: 0, oreb: 0, dreb: 0, ast: 0, stl: 0, blk: 0, tov: 0, pf: 0 });

/** Box-score numbers added up from the events (the same rules as the server's check). */
function add(line: Line, e: PbpEvent, credit: 'own' | 'assist' | 'also') {
  if (credit === 'assist') { line.ast += 1; return; }
  if (credit === 'also') { line.pf += 1; return; }
  if (e.kind === 'shot') { line.fga += 1; if (e.value === 3) line.tpa += 1; if (e.made) { line.fgm += 1; line.pts += e.value ?? 2; if (e.value === 3) line.tpm += 1; } }
  else if (e.kind === 'free_throw') { line.fta += 1; if (e.made) { line.ftm += 1; line.pts += 1; } }
  else if (e.kind === 'rebound') { if (e.offensive) line.oreb += 1; else line.dreb += 1; }
  else if (e.kind === 'steal') line.stl += 1;
  else if (e.kind === 'block') line.blk += 1;
  else if (e.kind === 'turnover') line.tov += 1;
  else if (e.kind === 'foul' && e.personal) line.pf += 1;
}

const pct = (m: number, a: number) => (a ? `${Math.round((100 * m) / a)}%` : '–');
const LINE_COLUMNS: [string, (l: Line) => string | number][] = [
  ['PTS', (l) => l.pts], ['FG', (l) => `${l.fgm}/${l.fga}`], ['FG%', (l) => pct(l.fgm, l.fga)], ['3P', (l) => `${l.tpm}/${l.tpa}`], ['FT', (l) => `${l.ftm}/${l.fta}`],
  ['REB', (l) => l.oreb + l.dreb], ['OREB', (l) => l.oreb], ['AST', (l) => l.ast], ['STL', (l) => l.stl], ['BLK', (l) => l.blk], ['TOV', (l) => l.tov], ['PF', (l) => l.pf],
];

function Person({ who, onOpen }: { who: PbpPerson; onOpen: (id: number) => void }) {
  return <button type="button" className="pbp-name" onClick={() => onOpen(who.player_id)}>{who.name}</button>;
}

export function PlayByPlay({ game, away, home, colors }: { game: GameDetail; away: TeamBox; home: TeamBox; colors: [TeamColor, TeamColor] }) {
  const { open } = useApp();
  const [attempt, setAttempt] = useState(0);
  const { data, error } = useApi<PlayByPlayData>(`/games/${game.game_id}/play-by-play${attempt ? `?try=${attempt}` : ''}`);
  const [period, setPeriod] = useState('all');
  const [side, setSide] = useState<'both' | 'away' | 'home'>('both');
  const [player, setPlayer] = useState<number | null>(null);
  const [types, setTypes] = useState<TypeKey[]>(DEFAULT_TYPES);
  const [scoringOnly, setScoringOnly] = useState(false);

  const periods = useMemo(() => [...new Set((data?.events ?? []).map((e) => e.period))].sort((a, b) => a - b), [data]);
  const inPeriod = (e: PbpEvent) => period === 'all' || (period === 'ot' ? e.period > 4 : e.period === Number(period));
  const involves = (e: PbpEvent, id: number) => e.player_id === id || e.assist?.player_id === id || e.sub_in?.player_id === id || e.also?.player_id === id;

  // Events with the running lead, so lead changes and ties can be marked.
  const rows = useMemo(() => {
    let leader = 0;
    return (data?.events ?? []).map((e, i, all) => {
      const before = i ? all[i - 1].score : [0, 0];
      const scored = e.score[0] !== before[0] || e.score[1] !== before[1];
      const now = Math.sign(e.score[0] - e.score[1]);
      const change = scored && now !== 0 && leader !== 0 && now !== leader ? 'Lead change' : scored && now === 0 ? 'Tied' : null;
      if (scored && now !== 0) leader = now;
      return { e, scored, change };
    });
  }, [data]);

  const shown = rows.filter(({ e, scored }) =>
    inPeriod(e) && (side === 'both' || e.side === side || (e.kind === 'period')) && (player == null || involves(e, player))
    && typesOf(e).some((t) => types.includes(t)) && (!scoringOnly || scored));

  // Numbers for the same period and side: each team, or the chosen player.
  const lines = useMemo(() => {
    const byTeam = new Map<number, Line>([[away.nba_team_id, empty()], [home.nba_team_id, empty()]]);
    const mine = empty();
    for (const e of data?.events ?? []) {
      if (!inPeriod(e)) continue;
      if (e.team != null && byTeam.has(e.team)) {
        add(byTeam.get(e.team)!, e, 'own');
        if (e.assist) add(byTeam.get(e.team)!, e, 'assist');
        if (e.also) add(byTeam.get(e.team === away.nba_team_id ? home.nba_team_id : away.nba_team_id)!, e, 'also');
      }
      if (player != null) {
        if (e.player_id === player) add(mine, e, 'own');
        if (e.assist?.player_id === player) add(mine, e, 'assist');
        if (e.also?.player_id === player) add(mine, e, 'also');
      }
    }
    return { byTeam, mine };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [data, period, player, away.nba_team_id, home.nba_team_id]);

  if (error) {
    return (
      <section className="panel pbp-panel">
        <div className="empty-state"><p>{error}</p><small>The play-by-play comes from NBA.com the first time a game is opened.</small>
          <p><button type="button" className="chip" onClick={() => setAttempt((n) => n + 1)}>Try again</button></p></div>
      </section>
    );
  }
  if (!data) return <Loading height="30rem" />;

  const teams: [TeamBox, TeamColor, 'away' | 'home'][] = [[away, colors[0], 'away'], [home, colors[1], 'home']];
  const colorOf = (e: PbpEvent) => (e.side === 'home' ? colors[1] : colors[0]);
  const roster = (t: TeamBox) => game.players.filter((p) => p.nba_team_id === t.nba_team_id);
  const chosen = player != null ? game.players.find((p) => p.player_id === player) : undefined;
  const toggle = (t: TypeKey) => setTypes((now) => (now.includes(t) ? now.filter((x) => x !== t) : [...now, t]));
  const check = data.check;
  const grouped = periods.map((p) => ({ p, items: shown.filter(({ e }) => e.period === p) })).filter((g) => g.items.length);

  return (
    <div className="pbp">
      <section className="panel pbp-panel">
        <div className="panel-header">
          <div>
            <h2>Play-by-play</h2>
            <p>{data.events.length} events from NBA.com. Added up, they give the box score: {check.agree} of {check.numbers} numbers agree{check.differences.length ? '' : ', every one'}.</p>
          </div>
          {check.differences.length === 0 && <span className="pbp-verified" title="Points, shots, free throws, rebounds, assists, steals, blocks, turnovers and fouls of every player">Matches the box score</span>}
        </div>

        <div className="pbp-tools">
          <Segmented label="Period" value={period} options={[['all', 'All'], ...periods.filter((p) => p <= 4).map((p): [string, string] => [String(p), periodName(p)]), ...(periods.some((p) => p > 4) ? [['ot', 'OT'] as [string, string]] : [])]} onChange={setPeriod} />
          <Segmented label="Team" value={side} options={[['both', 'Both teams'], ['away', away.abbreviation], ['home', home.abbreviation]]} onChange={(v) => { setSide(v); setPlayer(null); }} />
          <label className="pbp-player">
            <select className="control-input" aria-label="Player" value={player ?? ''} onChange={(e) => setPlayer(e.target.value ? Number(e.target.value) : null)}>
              <option value="">Every player</option>
              {teams.filter(([, , s]) => side === 'both' || s === side).map(([t]) => (
                <optgroup key={t.nba_team_id} label={t.full_name}>{roster(t).map((p) => <option key={p.player_id} value={p.player_id}>{p.full_name}</option>)}</optgroup>
              ))}
            </select>
          </label>
        </div>
        <div className="pbp-chips" role="group" aria-label="Kinds of events">
          {TYPES.map(([key, label]) => <button type="button" key={key} className="chip" aria-pressed={types.includes(key)} onClick={() => toggle(key)}>{label}</button>)}
          <button type="button" className="chip" aria-pressed={scoringOnly} onClick={() => setScoringOnly((v) => !v)}>Only scoring plays</button>
          <button type="button" className="text-button" onClick={() => { setTypes(TYPES.map(([k]) => k)); setScoringOnly(false); }}>Everything</button>
        </div>

        <div className="detail-records-scroll open pbp-lines">
          <table className="detail-records-table">
            <thead><tr><th scope="col">{period === 'all' ? 'Whole game' : period === 'ot' ? 'Overtime' : periodLong(Number(period))}</th>{LINE_COLUMNS.map(([label]) => <th scope="col" key={label}>{label}</th>)}</tr></thead>
            <tbody>
              {chosen ? (
                <tr><th scope="row"><span className="period-team" style={colorVars(colors[chosen.nba_team_id === home.nba_team_id ? 1 : 0])}><i />{chosen.full_name}</span></th>{LINE_COLUMNS.map(([label, value]) => <td key={label}>{value(lines.mine)}</td>)}</tr>
              ) : teams.filter(([, , s]) => side === 'both' || s === side).map(([t, c]) => (
                <tr key={t.nba_team_id}><th scope="row"><span className="period-team" style={colorVars(c)}><i />{t.full_name}</span></th>{LINE_COLUMNS.map(([label, value]) => <td key={label}>{value(lines.byTeam.get(t.nba_team_id)!)}</td>)}</tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <section className="panel pbp-panel">
        <div className="panel-header"><h2>{shown.length} of {data.events.length} events</h2><span className="count-label">Scoring plays are tinted in the scoring team's colour.</span></div>
        {!grouped.length && <div className="empty-state"><p>No events match these filters.</p><small>Turn on more kinds of events, or choose every player.</small></div>}
        {grouped.map(({ p, items }) => (
          <section key={p} className="pbp-period" aria-label={periodLong(p)}>
            <h3><span>{periodLong(p)}</span><small>{items.length} events</small></h3>
            <ol className="pbp-list">
              {items.map(({ e, scored, change }) => (
                <li key={e.n} className={`pbp-row ${e.side ?? 'none'} ${scored ? 'scored' : ''} ${e.kind === 'period' ? 'marker' : ''}`} style={e.side ? colorVars(colorOf(e)) : undefined} title={e.text}>
                  <span className="pbp-clock">{e.clock}</span>
                  <span className="pbp-who">
                    {e.nba_player_id ? <Avatar key={e.nba_player_id} name={e.name ?? ''} nbaPlayerId={e.nba_player_id} className="pbp-thumb" /> : <i className="pbp-dot" />}
                  </span>
                  <span className="pbp-what">
                    {e.kind === 'substitution' && e.sub_in ? <><Person who={e.sub_in} onOpen={open} /> in for {e.player_id ? <Person who={{ player_id: e.player_id, nba_player_id: e.nba_player_id!, name: e.name! }} onOpen={open} /> : 'a teammate'}</>
                      : <>{e.player_id ? <Person who={{ player_id: e.player_id, nba_player_id: e.nba_player_id!, name: e.name! }} onOpen={open} /> : e.side && <b>{e.side === 'home' ? home.abbreviation : away.abbreviation}</b>}
                        {' '}<span>{sentence(e)}</span>
                        {e.assist && <span className="pbp-extra">, assist <Person who={e.assist} onOpen={open} /></span>}
                        {e.also && <span className="pbp-extra">, with <Person who={e.also} onOpen={open} /></span>}</>}
                    {change && <em className="pbp-tag">{change}</em>}
                  </span>
                  <span className="pbp-score">{e.kind === 'period' || scored ? <><b className={scored && e.side === 'away' ? 'hot' : ''}>{e.score[0]}</b>–<b className={scored && e.side === 'home' ? 'hot' : ''}>{e.score[1]}</b></> : null}</span>
                </li>
              ))}
            </ol>
          </section>
        ))}
      </section>
    </div>
  );
}
