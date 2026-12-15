import { useMemo, useState } from 'react';
import { useApp } from '../AppContext';
import { Avatar } from '../components/Avatar';
import { LoadError, Loading, Segmented, TeamLogo } from '../components/Common';
import { StatSelect, TeamSelect } from '../components/Dropdown';
import { CloseIcon } from '../components/Icons';
import { PlayerPicker } from '../components/PlayerPicker';
import { formatStat, playsPosition, POSITIONS, qualifies, statByKey, minGames } from '../stats';
import type { StatDef } from '../stats';
import { colorVars, teamColor, teamVars } from '../teamColors';
import type { PlayerDirectoryRow } from '../types';
import { usePersisted } from '../usePersisted';

const W = 1000, H = 600, L = 64, B = 56, T = 20, R = 24;
const PRESETS: [string, string, string][] = [['Scoring vs efficiency', 'points', 'ts'], ['Usage vs efficiency', 'usage', 'ts'], ['Playmaking vs turnovers', 'assists', 'turnovers'], ['Rebounds vs blocks', 'rebounds', 'blocks'], ['Offense vs defense', 'off_rating', 'def_rating'], ['Age vs production', 'age', 'production']];

/** About eight round tick values across the range. */
function ticks(min: number, max: number): number[] {
  const raw = (max - min || 1) / 8;
  const power = 10 ** Math.floor(Math.log10(raw));
  const step = [1, 2, 5, 10].map((m) => m * power).find((s) => s >= raw) ?? raw;
  const out: number[] = [];
  for (let v = Math.ceil(min / step) * step; v <= max + 1e-9; v += step) out.push(Number(v.toFixed(6)));
  return out;
}

/** The highlighted player: one ring, a name tag, and dashed guides to both axes with the values. */
function Star({ x, y, name, xText, yText, teamId, onOpen }: { x: number; y: number; name: string; xText: string; yText: string; teamId: number | null; onOpen: () => void }) {
  const width = name.length * 8.4 + 30;
  const labelX = Math.min(W - R - width / 2, Math.max(L + width / 2, x));
  const below = y < T + 60;
  const labelY = below ? y + 26 : y - 50;
  const tag = (text: string) => text.length * 7.6 + 16;
  return (
    <g className="star" style={colorVars(teamColor(teamId))}>
      <line x1={x} x2={x} y1={y + 12} y2={H - B} className="star-guide" />
      <line x1={L} x2={x - 12} y1={y} y2={y} className="star-guide" />
      <rect x={x - tag(xText) / 2} y={H - B - 11} width={tag(xText)} height={22} rx={6} className="star-tag" /><text x={x} y={H - B + 4.5} textAnchor="middle" className="star-tag-text">{xText}</text>
      <rect x={L - tag(yText) + 4} y={y - 11} width={tag(yText)} height={22} rx={6} className="star-tag" /><text x={L - tag(yText) / 2 + 4} y={y + 4.5} textAnchor="middle" className="star-tag-text">{yText}</text>
      <g className="star-hit" onClick={onOpen}>
        <circle cx={x} cy={y} r={17} className="star-ring" />
        <circle cx={x} cy={y} r={10} className="star-dot" />
        <rect x={labelX - width / 2} y={labelY} width={width} height={26} rx={13} className="star-pill" />
        <text x={labelX} y={labelY + 17.5} textAnchor="middle" className="star-name">{name}</text>
      </g>
    </g>
  );
}

export function Explorer() {
  const { players, totals, byId, loading, error, open } = useApp();
  const [xKey, setX] = usePersisted('ex-x', 'points');
  const [yKey, setY] = usePersisted('ex-y', 'ts');
  const [position, setPosition] = usePersisted('ex-pos', '');
  const [club, setClub] = usePersisted('ex-club', '');
  const [minMinutes, setMinMinutes] = usePersisted('ex-min', 20);
  const [found, setFound] = usePersisted<number | null>('ex-found', null);
  const [hover, setHover] = useState<number | null>(null);
  const x = statByKey(xKey), y = statByKey(yKey);
  const view = useMemo(() => {
    const dots = players.flatMap((p) => {
      const t = totals[p.player_id];
      if (p.player_id !== found && ((p.games_played ?? 0) < minGames(20) || (p.minutes ?? 0) < minMinutes || !playsPosition(p, position) || !qualifies(x, t) || !qualifies(y, t))) return [];
      const xv = x.get(p, t), yv = y.get(p, t);
      return xv == null || yv == null ? [] : [{ p, xv, yv }];
    });
    if (!dots.length) return null;
    const range = (vs: number[]) => { const lo = Math.min(...vs), hi = Math.max(...vs), pad = (hi - lo || 1) * 0.06; return [lo - pad, hi + pad] as const; };
    const [x0, x1] = range(dots.map((d) => d.xv)), [y0, y1] = range(dots.map((d) => d.yv));
    const px = (v: number) => L + ((v - x0) / (x1 - x0)) * (W - L - R);
    const py = (v: number) => H - B - ((v - y0) / (y1 - y0)) * (H - B - T);
    const mean = (vs: number[]) => vs.reduce((s, v) => s + v, 0) / vs.length;
    const mx = mean(dots.map((d) => d.xv)), my = mean(dots.map((d) => d.yv));
    const cov = dots.reduce((s, d) => s + (d.xv - mx) * (d.yv - my), 0);
    const sxx = dots.reduce((s, d) => s + (d.xv - mx) ** 2, 0), syy = dots.reduce((s, d) => s + (d.yv - my) ** 2, 0);
    const r = cov / Math.sqrt(sxx * syy || 1);
    // The trend line (least squares), and each player's distance from the middle in standard deviations, signed so
    // that positive is better whichever way a statistic runs.
    const slope = cov / (sxx || 1), intercept = my - slope * mx;
    const sx = Math.sqrt(sxx / dots.length) || 1, sy = Math.sqrt(syy / dots.length) || 1;
    const dx = x.lowerIsBetter ? -1 : 1, dy = y.lowerIsBetter ? -1 : 1;
    const scored = dots.map((d) => ({ ...d, zx: (dx * (d.xv - mx)) / sx, zy: (dy * (d.yv - my)) / sy, beat: (dy * (d.yv - (intercept + slope * d.xv))) / sy }));
    const both = scored.filter((d) => d.zx > 0 && d.zy > 0).sort((a, b) => Math.min(b.zx, b.zy) - Math.min(a.zx, a.zy)).slice(0, 5);
    const beats = [...scored].sort((a, b) => b.beat - a.beat).slice(0, 5);
    const trend = [x0, x1].map((v) => [px(v), py(intercept + slope * v)] as const);
    return { dots, px, py, mx, my, r, both, beats, trend, xt: ticks(x0, x1), yt: ticks(y0, y1) };
  }, [players, totals, x, y, position, minMinutes, found]);
  if (error) return <LoadError message={error} />;
  const tip = hover != null && hover !== found ? view?.dots.find((d) => d.p.player_id === hover) : undefined;
  const star = view?.dots.find((d) => d.p.player_id === found);
  const starPlayer = found != null ? byId.get(found) : undefined;
  const focused = Boolean(club) || found != null;
  /** Every dot wears its team's colour. A highlighted team keeps it and everyone else goes grey; a highlighted player stands alone. */
  const inFocus = (p: PlayerDirectoryRow) => Boolean(club) && p.club_full_name === club;
  const size = (p: PlayerDirectoryRow) => 3.5 + (p.minutes ?? 0) / 10;
  const look = (p: PlayerDirectoryRow) => (!focused ? { className: 'dot club' } : inFocus(p) ? { className: 'dot team' } : { className: 'dot out' });
  const ordered = view ? (focused ? [...view.dots].sort((a, b) => Number(inFocus(a.p)) - Number(inFocus(b.p))) : view.dots).filter((d) => d.p.player_id !== found) : [];
  const teamNames = [...new Map((view?.dots ?? []).filter((d) => inFocus(d.p)).map((d) => [d.p.club_team_id, d.p])).values()];
  const strength = !view ? '' : Math.abs(view.r) < 0.2 ? 'barely related' : `${Math.abs(view.r) < 0.4 ? 'loosely' : Math.abs(view.r) < 0.7 ? 'clearly' : 'closely'} related${view.r < 0 ? ', opposite ways' : ''}`;
  /** The corner labels: which way each statistic is better decides which corner glows. */
  const corner = (right: boolean, top: boolean) => `${right ? 'More' : 'Less'} ${x.short} · ${top ? 'higher' : 'lower'} ${y.short}`;
  const bestCorner = { right: !x.lowerIsBetter, top: !y.lowerIsBetter };
  const sideRow = ({ p, xv, yv }: { p: PlayerDirectoryRow; xv: number; yv: number }, i: number) => (
    <li key={p.player_id} style={teamVars(p.club_team_id)}>
      <button type="button" onMouseEnter={() => setHover(p.player_id)} onMouseLeave={() => setHover(null)} onFocus={() => setHover(p.player_id)} onBlur={() => setHover(null)} onClick={() => open(p.player_id)}>
        <span className="ex-pos">{i + 1}</span>
        <Avatar key={p.nba_player_id} name={p.full_name} nbaPlayerId={p.nba_player_id} className="player-thumb" />
        <span className="ex-who"><b>{p.full_name}</b><small>{p.club ?? '–'}</small></span>
        <span className="ex-vals"><b>{formatStat(y, yv)}</b><small>{formatStat(x, xv)} {x.short}</small></span>
      </button>
    </li>
  );
  const rank = (value: number, s: StatDef, axis: 'xv' | 'yv') => 1 + view!.dots.filter((o) => (s.lowerIsBetter ? o[axis] < value : o[axis] > value)).length;
  return (
    <>
      <header className="top-head ex-head">
        <div className="top-head-main">
          <span className="hero-kicker">Stat Explorer · every dot is a player</span>
          <div className="page-title"><h1>{y.label} <span className="ex-vs">vs</span> {x.label}</h1></div>
          <p>Hover a dot for the details and click it for the profile. Pick any two statistics, or start from a question below.</p>
        </div>
        {view && (
          <dl className="hero-proof top-proof">
            <div><dt>{view.dots.length}</dt><dd>players</dd></div>
            <div><dt>{view.r.toFixed(2)}</dt><dd>{strength}</dd></div>
            <div><dt>{formatStat(y, view.my)}</dt><dd>average {y.short}</dd></div>
            <div><dt>{formatStat(x, view.mx)}</dt><dd>average {x.short}</dd></div>
          </dl>
        )}
      </header>
      <div className="ex-presets" role="group" aria-label="Ready-made comparisons">
        {PRESETS.map(([name, a, b]) => (
          <button type="button" className="ex-preset" aria-pressed={xKey === a && yKey === b} key={name} onClick={() => { setX(a); setY(b); }}>
            <i>{statByKey(b).short} × {statByKey(a).short}</i><span>{name}</span>
          </button>
        ))}
      </div>
      <div className="ex-layout">
      <section className="panel explorer-panel">
        <div className="explorer-top">
          <div className="axis-pick"><StatSelect label="Up" showLabel value={yKey} onChange={setY} /><button type="button" className="swap-button" title="Swap the two axes" aria-label="Swap the two axes" onClick={() => { setX(yKey); setY(xKey); }}>⇄</button><StatSelect label="Across" showLabel value={xKey} onChange={setX} /></div>
          <div className="axis-pick"><TeamSelect value={club} onChange={setClub} all="Highlight a team" label="Highlight a team" />{starPlayer ? <button type="button" className="star-chip" onClick={() => setFound(null)} aria-label={`Stop highlighting ${starPlayer.full_name}`}><Avatar key={starPlayer.nba_player_id} name={starPlayer.full_name} nbaPlayerId={starPlayer.nba_player_id} className="player-thumb" />{starPlayer.full_name}<CloseIcon /></button> : <PlayerPicker label="Highlight a player" placeholder="Highlight a player" onPick={setFound} />}</div>
        </div>
        <div className="filter-bar">
          <Segmented label="Position" value={position} options={[['', 'All'], ...POSITIONS.map((p) => [p, `${p}s`] as [string, string])]} onChange={setPosition} />
          <label className="inline-range">At least {minMinutes} minutes<input type="range" min={0} max={36} value={minMinutes} onChange={(e) => setMinMinutes(Number(e.target.value))} /></label>
          {view && <span className="count-label">{view.dots.length} players, correlation {view.r.toFixed(2)}</span>}
        </div>
        {loading ? <Loading /> : !view ? <p className="status">No players match.</p> : (
          <>
            <p className="scroll-hint">Swipe sideways to see the whole chart.</p>
            <div className="scatter-scroll">
              <div className="chart-stage">
                <svg viewBox={`0 0 ${W} ${H}`} className="scatter" role="img" aria-label={`${y.label} against ${x.label} for ${view.dots.length} players`}>
                  <rect x={x.lowerIsBetter ? L : view.px(view.mx)} y={y.lowerIsBetter ? view.py(view.my) : T} width={x.lowerIsBetter ? view.px(view.mx) - L : W - R - view.px(view.mx)} height={y.lowerIsBetter ? H - B - view.py(view.my) : view.py(view.my) - T} className="quad-best" />
                  {view.xt.map((v) => <g key={v}><line x1={view.px(v)} x2={view.px(v)} y1={T} y2={H - B} className="grid" /><text x={view.px(v)} y={H - B + 20} textAnchor="middle">{v}</text></g>)}
                  {view.yt.map((v) => <g key={v}><line x1={L} x2={W - R} y1={view.py(v)} y2={view.py(v)} className="grid" /><text x={L - 10} y={view.py(v) + 4} textAnchor="end">{v}</text></g>)}
                  <defs><clipPath id="ex-plot"><rect x={L} y={T} width={W - L - R} height={H - B - T} /></clipPath></defs>
                  {([[true, true], [false, true], [true, false], [false, false]] as const).map(([right, top]) => (
                    <text key={`${right}${top}`} x={right ? W - R - 10 : L + 10} y={top ? T + 20 : H - B - 12} textAnchor={right ? 'end' : 'start'} className={`quad-text ${right === bestCorner.right && top === bestCorner.top ? 'best' : ''}`}>{corner(right, top)}</text>
                  ))}
                  <line x1={view.trend[0][0]} y1={view.trend[0][1]} x2={view.trend[1][0]} y2={view.trend[1][1]} className="trend" clipPath="url(#ex-plot)" />
                  <line x1={view.px(view.mx)} x2={view.px(view.mx)} y1={T} y2={H - B} className="mean" />
                  <line x1={L} x2={W - R} y1={view.py(view.my)} y2={view.py(view.my)} className="mean" />
                  <text x={(L + W - R) / 2} y={H - 8} textAnchor="middle" className="axis">{x.label}</text>
                  <text transform={`translate(16 ${(T + H - B) / 2}) rotate(-90)`} textAnchor="middle" className="axis">{y.label}</text>
                  {ordered.map(({ p, xv, yv }) => (
                    <g key={p.player_id} className="dot-group" style={colorVars(teamColor(p.club_team_id))} onMouseEnter={() => setHover(p.player_id)} onMouseLeave={() => setHover(null)} onClick={() => open(p.player_id)}>
                      <circle cx={view.px(xv)} cy={view.py(yv)} r={11} fill="transparent" /><circle cx={view.px(xv)} cy={view.py(yv)} r={size(p) + (focused && inFocus(p) ? 3 : 0)} {...look(p)} />
                    </g>
                  ))}
                  {tip && <circle cx={view.px(tip.xv)} cy={view.py(tip.yv)} r={size(tip.p) + 3} style={colorVars(teamColor(tip.p.club_team_id))} className="dot-top team" />}
                  {star && <Star x={view.px(star.xv)} y={view.py(star.yv)} name={star.p.full_name} xText={formatStat(x, star.xv)} yText={formatStat(y, star.yv)} teamId={star.p.club_team_id} onOpen={() => open(star.p.player_id)} />}
                </svg>
                {tip && (
                  <div className={`scatter-tip rich ${view.px(tip.xv) > W * 0.6 ? 'flip' : ''} ${view.py(tip.yv) > H * 0.6 ? 'up' : ''}`} style={{ left: `${(view.px(tip.xv) / W) * 100}%`, top: `${(view.py(tip.yv) / H) * 100}%` }} role="tooltip">
                    <div className="tip-player"><Avatar key={tip.p.nba_player_id} name={tip.p.full_name} nbaPlayerId={tip.p.nba_player_id} className="player-thumb" /><span><b>{tip.p.full_name}</b><small>{tip.p.club_full_name}, {tip.p.position}</small></span><TeamLogo teamId={tip.p.club_team_id} size={26} /></div>
                    <dl><dt>{y.label}</dt><dd>{formatStat(y, tip.yv)} <small>{rank(tip.yv, y, 'yv')} of {view.dots.length}</small></dd><dt>{x.label}</dt><dd>{formatStat(x, tip.xv)} <small>{rank(tip.xv, x, 'xv')} of {view.dots.length}</small></dd></dl>
                    <p>{tip.p.points?.toFixed(1)} pts, {tip.p.rebounds?.toFixed(1)} reb, {tip.p.assists?.toFixed(1)} ast in {tip.p.minutes?.toFixed(0)} min</p>
                  </div>
                )}
              </div>
            </div>
            <div className="scatter-foot">
              <span className="scatter-legend">{focused ? <>{teamNames.map((p) => <span key={p.club_team_id} style={colorVars(teamColor(p.club_team_id))}><i className="fill" />{p.club_full_name}</span>)}{star && <span style={colorVars(teamColor(star.p.club_team_id))}><i className="fill ring" />{star.p.full_name}</span>}<span><i className="out-key" />Everyone else</span></> : <span><i className="team-key" />Dot colour is the player&apos;s team</span>}<span>Bigger dots play more minutes</span><span>Dashed lines are the average</span><span><i className="quad-key" />Better than average on both</span><span><i className="trend-key" />The trend</span></span>
              {star && <span><b>{star.p.full_name}</b> {formatStat(x, star.xv)} {x.short} ({rank(star.xv, x, 'xv')} of {view.dots.length}), {formatStat(y, star.yv)} {y.short} ({rank(star.yv, y, 'yv')} of {view.dots.length})</span>}
            </div>
          </>
        )}
      </section>
      {view && (
        <aside className="ex-side" aria-label="Players who stand out">
          <section className="panel ex-list best">
            <h3>Best at both</h3>
            <p>Better than average at {y.label.toLowerCase()} and {x.label.toLowerCase()}, and furthest into that corner.</p>
            {view.both.length ? <ol>{view.both.map(sideRow)}</ol> : <p className="status">Nobody is better than average at both.</p>}
          </section>
          <section className="panel ex-list beats">
            <h3>Beats the trend</h3>
            <p>{y.lowerIsBetter ? 'Lower' : 'Higher'} {y.label.toLowerCase()} than players with the same {x.label.toLowerCase()} usually have.</p>
            <ol>{view.beats.map(sideRow)}</ol>
          </section>
        </aside>
      )}
      </div>
    </>
  );
}
