import { useApp } from '../AppContext';
import { useApi } from '../useApi';
import { Avatar } from './Avatar';
import { Loading } from './Common';

type Later = { season: string; games: number; points?: number; production?: number; star?: string | null };
type Comparable = { player_id: number; nba_player_id: number | null; name: string; season: string; age: number; similarity: number; points: number; production: number; games: number; future: Later[]; star_after: boolean };
type Test = { next_points?: { season: string; players: number; mae: Record<string, number> }; star_potential?: { season: string; outcome: string; players: number; became_stars: number; brier: number; brier_base_rate: number; auc: number | null } };
export type ComparablesData = { season: string; pool: string; k: number; half_life: number; star: string; young: number; age: number; star_chance: number | null; is_star: string | null; comparables: Comparable[]; test: Test };

const pct = (v: number) => `${Math.round(v * 100)}%`;

/** The players most like him at his age since 2000-01, and what they did in the next three seasons
 * (training/train_comparables.py). */
export function Comparables({ playerId }: { playerId: number }) {
  const { byId, open } = useApp();
  const { data, error } = useApi<ComparablesData>(`/players/${playerId}/comparables`);
  const own = byId.get(playerId);
  const who = own?.full_name ?? 'this player';
  if (error) return (
    <section className="panel wide"><div className="panel-header"><div><h2>Historical comparables</h2></div></div><p className="status">{who} needs 30+ games this season for historical comparables.</p></section>
  );
  if (!data) return <section className="panel wide"><Loading height="16rem" /></section>;
  const chance = data.star_chance ?? 0;
  const stars = data.comparables.filter((c) => c.star_after).length;
  const test = data.test.star_potential;
  const label = data.age <= 25 ? 'Star potential' : data.is_star ? 'Stays a star' : 'Star season ahead';
  return (
    <section className="panel wide comparables">
      <div className="panel-header"><div><h2>Historical comparables</h2><p>The players most like {who} at {data.age}, from every season since 2000-01, and what they did next</p></div></div>
      <div className="comp-top">
        <div className="comp-gauge" style={{ ['--chance' as string]: `${chance * 360}deg` }} aria-label={`${label}: ${pct(chance)}`}>
          <div><b>{pct(chance)}</b><small>{label}</small></div>
        </div>
        <p>
          {stars} of the {data.comparables.length} closest shown had a <b>star season</b> within their next three seasons: an All-NBA team, an All-Star selection, or being his team&apos;s best player; weighing all {data.k} by how alike they are, and recent seasons more (a season {data.half_life} years older counts half), gives <b>{pct(chance)}</b>.
          {data.is_star && ` ${who} had a star season in ${data.season} (${data.is_star.toLowerCase()}).`}
        </p>
      </div>
      <ol className="comp-list">
        {data.comparables.map((c) => {
          const now = byId.get(c.player_id);
          const name = <span className="comp-name"><b>{c.name}</b><small>{c.season}, age {c.age}</small></span>;
          return (
            <li key={`${c.player_id}${c.season}`} className={c.star_after ? 'went-star' : ''}>
              <span className="comp-who">
                <Avatar name={c.name} nbaPlayerId={c.nba_player_id ?? 0} className="player-thumb" />
                {now ? <button type="button" className="link-button" onClick={() => open(c.player_id)}>{name}</button> : name}
              </span>
              <span className="comp-match"><b>{pct(c.similarity)}</b><small>alike</small></span>
              <span className="comp-then"><b>{c.points.toFixed(1)}</b><small>pts then</small></span>
              <span className="comp-future">
                {c.future.map((f) => (
                  <span key={f.season} className={`comp-step${f.star ? ' star' : ''}${f.games ? '' : ' out'}`} title={f.games ? `${f.season}: ${f.points} points, Game Score ${f.production}, ${f.games} games${f.star ? `, ${f.star}` : ''}` : `${f.season}: did not play`}>
                    <small>{f.season.slice(2)}</small><b>{f.games ? f.points?.toFixed(1) : '–'}</b>{f.star && <i title={f.star}>{f.star === 'All-NBA' ? '★★' : '★'}</i>}
                  </span>
                ))}
              </span>
            </li>
          );
        })}
      </ol>
      <p className="radar-note">
        Alike: the learned similarity of Find similar, each player measured against his own season&apos;s league, within a year of age. Only seasons at least three years before {data.season} are used, so their next three seasons were known. Points per game in the next three seasons; ★★ All-NBA, ★ All-Star or his team’s best player (hover for which).
        {test && ` Tested on players ${data.young} or younger in ${test.season} who were not stars yet: ${test.became_stars} of ${test.players} had a star season by ${test.outcome.split(' .. ')[1]}, and the comparables ranked a future star above another player ${test.auc != null ? pct(test.auc) : 'most'} of the time.`}
        {' '}For next-season points the projection model is closer, so the site uses it there.
      </p>
    </section>
  );
}
