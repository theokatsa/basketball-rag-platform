import { KIND_LABEL, setScope, useSeasonView } from '../season';
import type { ScopeView } from '../season';
import type { SeasonStat } from '../types';
import { RookieTag, TeamLogo } from './Common';
import { teamVars } from '../teamColors';

const pct = (v: number | null) => (v == null ? '–' : `${(v * 100).toFixed(1)}`);

/** The row of the season and kind of games the site shows, if the player has one. */
export function scopeRow(stats: SeasonStat[], view: Pick<ScopeView, 'season' | 'kind'>): SeasonStat | undefined {
  return stats.find((s) => s.season === view.season && s.kind === view.kind);
}

/** The seasons and playoffs a player has, for the season picker on the player's pages (play-in is not offered). */
export const playedIn = (stats: SeasonStat[]) => stats.filter((s) => s.kind !== 'playin').map((s) => ({ season: s.season, kind: s.kind }));

/** "2024-25 playoffs" for a row. */
export const rowLabel = (s: SeasonStat) => (s.kind === 'regular' ? s.season : `${s.season} ${KIND_LABEL[s.kind].toLowerCase()}`);

/** Every season of a player, regular season with its playoffs and play-in beneath; a row opens that season. */
export function SeasonHistory({ stats }: { stats: SeasonStat[] }) {
  const view = useSeasonView();
  const seasons = [...new Set(stats.map((s) => s.season))].sort().reverse();
  const order = { regular: 0, playoffs: 1, playin: 2 } as const;
  const rows = seasons.flatMap((season) => stats.filter((s) => s.season === season).sort((a, b) => order[a.kind] - order[b.kind]));
  const regular = stats.filter((s) => s.kind === 'regular').sort((a, b) => a.season.localeCompare(b.season));
  const change = (key: 'points' | 'rebounds' | 'assists') => {
    if (regular.length < 2) return null;
    const [before, now] = regular.slice(-2);
    return { key, before: before[key], now: now[key], diff: now[key] - before[key], from: before.season, to: now.season };
  };
  const changes = (['points', 'rebounds', 'assists'] as const).map(change).filter((c) => c != null);
  return (
    <section className="panel wide">
      <div className="panel-header"><div><h2>Seasons</h2><p>Regular season, playoffs and play-in kept apart. Choose a season or its playoffs to see the whole site for it.</p></div></div>
      {changes.length > 0 && (
        <dl className="season-changes">
          {changes.map((c) => (
            <div key={c.key}><dt>{c.key[0].toUpperCase() + c.key.slice(1)}</dt><dd><b>{c.now.toFixed(1)}</b><span className={c.diff > 0.05 ? 'up' : c.diff < -0.05 ? 'down' : ''}>{c.diff > 0 ? '+' : ''}{c.diff.toFixed(1)}</span></dd><dd className="tile-note">{c.from} to {c.to}, regular season</dd></div>
          ))}
        </dl>
      )}
      <div className="table-scroll">
        <table className="season-table">
          <thead><tr><th scope="col">Season</th><th scope="col">Team</th><th scope="col">GP</th><th scope="col">MIN</th><th scope="col">PTS</th><th scope="col">REB</th><th scope="col">AST</th><th scope="col">STL</th><th scope="col">BLK</th><th scope="col">TOV</th><th scope="col">FG%</th><th scope="col">3P%</th><th scope="col">FT%</th></tr></thead>
          <tbody>
            {rows.map((s) => {
              const shown = s.season === view.season && s.kind === view.kind;
              return (
                <tr key={`${s.season}${s.kind}`} style={teamVars(s.nba_team_id)} className={`${s.kind !== 'regular' ? 'post' : ''} ${shown ? 'shown' : ''}`}>
                  <th scope="row">
                    {s.kind === 'playin'
                      // Play-in games are listed for the players who played them, but the site has no play-in view.
                      ? <span className="kind-tag muted" title="Play-in tournament games">{KIND_LABEL[s.kind]}</span>
                      : <button type="button" className="season-row-link" aria-current={shown ? 'true' : undefined} onClick={() => setScope({ season: s.season, kind: s.kind }, view.list?.current)}>
                          {s.kind === 'regular' ? <><b>{s.season}</b>{s.is_rookie && <RookieTag season={s.season} />}</> : <span className="kind-tag">{KIND_LABEL[s.kind]}</span>}
                        </button>}
                  </th>
                  <td><span className="team-inline">{s.nba_team_id != null && <TeamLogo teamId={s.nba_team_id} size={22} />}{s.team ?? '–'}</span></td>
                  <td>{s.games_played}</td><td>{s.minutes.toFixed(1)}</td><td className="strong">{s.points.toFixed(1)}</td><td>{s.rebounds.toFixed(1)}</td><td>{s.assists.toFixed(1)}</td>
                  <td>{s.steals.toFixed(1)}</td><td>{s.blocks.toFixed(1)}</td><td>{s.turnovers.toFixed(1)}</td><td>{pct(s.field_goal_pct)}</td><td>{pct(s.three_point_pct)}</td><td>{pct(s.free_throw_pct)}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </section>
  );
}
