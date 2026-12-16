import { useApp } from '../AppContext';
import { teamVars } from '../teamColors';
import { useApi } from '../useApi';
import { Loading, PlayerCell } from './Common';

type Range = [number, number, number];
type Candidate = { player_id: number; like: number; score: number; fit: number; fit_rank: number; shared: string[]; covers: string[]; usage: number; next_points: Range | null };
export type ReplacementList = {
  team_id: number; leaving: { player_id: number; score: number; next_points: Range | null }; partners: number[]; lost: string[];
  candidates: Candidate[]; pool: number; weights: { like: number; level: number; fit: number }; next_season: string | null;
};

const pct = (v: number) => `${Math.round(v * 100)}%`;

/** Players on other teams who could take over this player's role, next to his team's best other players
 * (recommend_service.replacement_for). Used on the player page and the team page. */
export function Replacements({ playerId, heading = true }: { playerId: number; heading?: boolean }) {
  const { byId } = useApp();
  const { data, error } = useApi<ReplacementList>(`/insights/players/${playerId}/replacements?limit=6`);
  const own = byId.get(playerId);
  if (error) return <p className="status">{own?.full_name ?? 'This player'} has no full profile this season (30+ games are needed), so no replacement list.</p>;
  if (!data) return <Loading height="14rem" />;
  const partners = data.partners.map((id) => byId.get(id)?.full_name).filter(Boolean) as string[];
  const nextTo = partners.length ? ` next to ${partners.join(' and ')}` : '';
  const w = data.weights;
  return (
    <div className="replacements">
      {heading && <h3>If {own?.full_name ?? 'he'} left: who could take over his role{nextTo}?</h3>}
      <p className="replace-lead">
        {data.lost.length ? <>Without him his team loses most in <b>{data.lost.join(', ')}</b>. </> : null}
        Ranked among {data.pool} players on other teams with 30+ games at 20+ minutes.
      </p>
      <div className="ideal-grid replace-grid">
        {data.candidates.map((c, i) => {
          const p = byId.get(c.player_id);
          if (!p) return null;
          return (
            <article key={c.player_id} style={teamVars(p.club_team_id)}>
              <div className="replace-head"><span className="replace-rank">{i + 1}</span><PlayerCell player={p} /></div>
              <dl className="replace-scores">
                <div><dt>Plays like him</dt><dd>{pct(c.like)}</dd></div>
                <div><dt>Overall score</dt><dd>{c.score}</dd></div>
                {c.next_points && <div><dt>Points {data.next_season ?? 'next season'}</dt><dd>{c.next_points[1].toFixed(1)}<small> {c.next_points[0].toFixed(0)}–{c.next_points[2].toFixed(0)}</small></dd></div>}
              </dl>
              {c.shared.length > 0 && <p>Alike in {c.shared.join(', ')}.</p>}
              {c.covers.length > 0 && partners.length > 0 && <p>Covers {c.covers.join(', ')} for {partners.join(' and ')}.</p>}
            </article>
          );
        })}
      </div>
      <p className="radar-note">
        Weighed: plays like him {pct(w.like)} (the learned similarity; a typical pair of players is 10%), his level {pct(w.level)} (overall score {data.leaving.score} for {own?.full_name ?? 'him'}; being better earns no extra credit){partners.length ? `, fit next to ${partners.join(' and ')} ${pct(w.fit)}` : ''}.
        Next-season points are the projection model's, with its likely range. Contracts, salaries and who is really available are not in the database.
      </p>
    </div>
  );
}
