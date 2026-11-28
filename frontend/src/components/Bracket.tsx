import { useApp } from '../AppContext';
import { useSeasonView } from '../season';
import { useApi } from '../useApi';
import { LoadError, Loading, TeamLogo } from './Common';

type Side = { id: number; abbr: string; name: string; seed: number | null; wins: number };
type Series = { teams: [Side, Side]; winner: number | null };
type Conference = { first: Series[]; second: Series[]; final: Series[] };
type BracketData = { missing?: boolean; season: string; west: Conference; east: Conference; finals: Series | null; champion: { id: number; abbr: string; name: string } | null };

const ROUNDS = ['First round', 'Conference semifinals', 'Conference finals'];

function SeriesCard({ series }: { series?: Series }) {
  const { go } = useApp();
  if (!series) return <div className="br-card empty" aria-hidden="true" />;
  const [a, b] = series.teams;
  const status = series.winner == null ? 'In progress' : `${(series.winner === a.id ? a : b).abbr} wins ${Math.max(a.wins, b.wins)}–${Math.min(a.wins, b.wins)}`;
  return (
    <div className="br-card" role="group" aria-label={`${a.name} against ${b.name}: ${status}`}>
      {series.teams.map((t) => {
        const won = series.winner === t.id, lost = series.winner != null && !won;
        return (
          <button type="button" key={t.id} className={`br-team ${won ? 'won' : ''} ${lost ? 'lost' : ''}`} onClick={() => go('team', t.id)} title={t.name}>
            <span className="br-seed">{t.seed ?? ''}</span><TeamLogo teamId={t.id} size={22} /><b>{t.abbr}</b><span className="br-wins">{t.wins}</span>
          </button>
        );
      })}
    </div>
  );
}

/** Two series that feed the same next one, joined by the bracket line. */
function Pair({ series, east }: { series: (Series | undefined)[]; east: boolean }) {
  return <div className={`br-pair ${east ? 'east' : 'west'}`}>{series.map((s, i) => <SeriesCard key={i} series={s} />)}</div>;
}

function Half({ conference, east }: { conference: Conference; east: boolean }) {
  const { first, second, final } = conference;
  const columns = [
    <div className="br-col" key="r1"><Pair series={[first[0], first[1]]} east={east} /><Pair series={[first[2], first[3]]} east={east} /></div>,
    <div className="br-col" key="r2"><Pair series={[second[0], second[1]]} east={east} /></div>,
    <div className="br-col br-single" key="cf"><SeriesCard series={final[0]} /></div>,
  ];
  return <>{east ? columns.reverse() : columns}</>;
}

/** The larger award: a gold net and ball on a stem, drawn here (not a logo). */
export function Trophy({ size = 150 }: { size?: number }) {
  return (
    <svg className="trophy" width={size * 0.6} height={size} viewBox="0 0 120 200" role="img" aria-label="Championship trophy">
      <defs>
        <linearGradient id="gold" x1="0" x2="1">
          <stop offset="0" stopColor="#9b6a12" /><stop offset=".35" stopColor="#ffe9a3" /><stop offset=".55" stopColor="#f5c04a" /><stop offset="1" stopColor="#8a5c0e" />
        </linearGradient>
        <radialGradient id="ballGold" cx=".35" cy=".3" r=".8">
          <stop offset="0" stopColor="#fff1c2" /><stop offset=".5" stopColor="#f1b93c" /><stop offset="1" stopColor="#8f600f" />
        </radialGradient>
      </defs>
      {/* ball */}
      <circle cx="60" cy="36" r="27" fill="url(#ballGold)" />
      <g fill="none" stroke="#7a4f0a" strokeWidth="1.6" opacity=".75">
        <path d="M33 36h54M60 9v54" /><path d="M41 15q12 21 0 42M79 15q-12 21 0 42" />
      </g>
      {/* rim and net */}
      <ellipse cx="60" cy="66" rx="34" ry="7" fill="url(#gold)" />
      <path d="M27 67 L46 128 H74 L93 67 Z" fill="url(#gold)" opacity=".92" />
      <g stroke="#8a5c0e" strokeWidth="1.2" opacity=".55" fill="none">
        <path d="M31 75 L70 128M40 70 L74 117M52 68 L78 103M66 68 L84 88M27 67 L50 128M36 69 L46 103" />
        <path d="M89 75 L50 128M80 70 L46 117M68 68 L42 103M54 68 L36 88M93 67 L70 128M84 69 L74 103" />
      </g>
      {/* stem and base */}
      <path d="M50 128 H70 L66 158 H54 Z" fill="url(#gold)" />
      <rect x="38" y="158" width="44" height="10" rx="2" fill="url(#gold)" />
      <path d="M30 168 H90 L95 194 H25 Z" fill="#2a2116" stroke="url(#gold)" strokeWidth="2" />
      <rect x="34" y="176" width="52" height="3" rx="1.5" fill="url(#gold)" opacity=".7" />
    </svg>
  );
}

/** The playoffs as a bracket: the West on the left, the East on the right, the Finals and the trophy in the middle. */
export function Bracket() {
  const { long } = useSeasonView();
  const { data, error } = useApi<BracketData>('/playoffs/bracket');
  if (error) return <LoadError message={error} />;
  if (!data) return <Loading height="40rem" />;
  if (data.missing) return <section className="panel"><p className="status">The {long} are not in the database.</p></section>;
  return (
    <section className="panel bracket-panel" aria-label={`${data.season} playoff bracket`}>
      <div className="br-scroll">
        <div className="bracket">
          <div className="br-confs" aria-hidden="true"><span>Western Conference</span><span /><span>Eastern Conference</span></div>
          <div className="br-heads" aria-hidden="true">
            {[...ROUNDS, 'NBA Finals', ...[...ROUNDS].reverse()].map((r, i) => <span key={i}>{r}</span>)}
          </div>
          <div className="br-body">
            <Half conference={data.west} east={false} />
            <div className="br-center">
              <div className="br-trophy">
                <Trophy />
                {data.champion
                  ? <div className="br-champion"><small>{data.season} champions</small><span><TeamLogo teamId={data.champion.id} size={30} /><b>{data.champion.name}</b></span></div>
                  : <div className="br-champion"><small>Champion to be decided</small></div>}
              </div>
              <SeriesCard series={data.finals ?? undefined} />
            </div>
            <Half conference={data.east} east />
          </div>
        </div>
      </div>
      <p className="radar-note">Series wins in each box. Seeds come from regular-season records; equal records are ordered by point difference, not the league's tiebreakers.</p>
    </section>
  );
}
