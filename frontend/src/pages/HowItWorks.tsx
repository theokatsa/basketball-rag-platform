import { useState } from 'react';
import type { FormEvent } from 'react';
import { LoadError, Loading, PageHead } from '../components/Common';
import { PlayerMap } from '../components/PlayerMap';
import { send, useApi } from '../useApi';

type Reader = { answer: string; provider: string; reader: string; understood: string; plan: string[]; confidence: number; reader_note: string; reader_model: string };
type Compared = { readers: { rules: Reader; llm?: Reader }; methods: Record<'keyword' | 'vector' | 'hybrid' | 'planned', { title: string; kind: string }[]> };
type Summary = {
  retrieval: { method: string; ndcg: number; questions: number }[];
  facts: { correct: number; total: number } | null;
  outside: { label: string; group: string; headline: boolean; answerable: number; correct: number; should_decline: number; declined: number; model: string }[];
  similarity: { method: string; own_half_first: number; later_half_first: number; next_season_first?: number }[];
};

const STEPS: [string, string][] = [
  ['Question', 'In English, or with Greek basketball words. A follow-up such as “and at home?” is made complete first.'],
  ['Reader', 'A language model turns the question into a small query: who, which games, which statistic, which calculation. It never writes a number. Without a model, a reader that matches words does this.'],
  ['Calculation', 'The query runs over every box score of the season asked about, held in memory, with the NBA.com qualifying minimums. What the query cannot say goes to the word-matching reader.'],
  ['Retrieval', 'Descriptions, such as a player’s style or who guards him, come from 9,384 documents over three seasons: SQL filters, pgvector and full-text search.'],
  ['Answer', 'Written from numbered sources with citations, or the calculated sentence as it is.'],
  ['Checks', 'Every number must appear in a source and belong to the same player or team; citations must exist; an answer the system doubts says so.'],
];
const TRY = ['Which rookies averaged the most assists?', 'Best three-point shooters at home', 'Who plays like Jalen Brunson?', 'How many 30-point games did Devin Booker have?'];
const METHODS: [keyof Compared['methods'], string, string][] = [
  ['keyword', 'Keyword', 'Full-text search'], ['vector', 'Vector', 'Nearest embeddings'], ['hybrid', 'Hybrid', 'Both, merged by rank'], ['planned', 'Planned', 'Filters and rankings first'],
];
const pct = (a: number, b: number) => (b ? `${Math.round((100 * a) / b)}%` : '-');

function ReaderCard({ title, reader }: { title: string; reader?: Reader }) {
  if (!reader) return <article className="hw-reader muted"><h3>{title}</h3><p>Not available here: no language model key is set.</p></article>;
  return (
    <article className="hw-reader">
      <h3>{title}</h3>
      {reader.understood && <p className="answer-understood">Understood as “{reader.understood}”</p>}
      <p className="hw-answer">{reader.answer}</p>
      {reader.plan.length > 0 && <ol className="hw-plan">{reader.plan.map((s) => <li key={s}>{s}</li>)}</ol>}
      {reader.reader_note && <p className="reader-line warn">{reader.reader_note}</p>}
      <small className="hw-meta">{reader.provider}{reader.confidence ? ` · confidence ${reader.confidence.toFixed(2)}` : ''}</small>
    </article>
  );
}

function Compare() {
  const [question, setQuestion] = useState(TRY[0]);
  const [result, setResult] = useState<Compared | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const run = async (q: string) => {
    if (q.trim().length < 3 || busy) return;
    setQuestion(q); setBusy(true); setError(null);
    try { setResult(await send<Compared>('POST', '/ask/compare', { question: q.trim() })); }
    catch (err) { setError(err instanceof Error ? err.message : 'The comparison failed.'); }
    finally { setBusy(false); }
  };
  return (
    <section className="panel wide hw-compare">
      <div className="panel-header"><div><h2>One question, every method</h2><p>The same question through both readers and the four ways of finding documents. Documents are what retrieval returns before an answer is written.</p></div></div>
      <form className="ask-bar" onSubmit={(e: FormEvent) => { e.preventDefault(); void run(question); }}>
        <input className="ask-input" aria-label="Question to compare" value={question} maxLength={500} onChange={(e) => setQuestion(e.target.value)} />
        <button type="submit" className="submit-button" disabled={busy || question.trim().length < 3}>{busy ? 'Comparing…' : 'Compare'}</button>
      </form>
      <div className="preset-row">{TRY.map((q) => <button type="button" key={q} className="chip" disabled={busy} onClick={() => void run(q)}>{q}</button>)}</div>
      {error && <p className="status error" role="alert">{error}</p>}
      {busy && <Loading height="14rem" />}
      {result && !busy && (
        <>
          <div className="hw-readers"><ReaderCard title="Word-matching reader" reader={result.readers.rules} /><ReaderCard title={`Language model reader${result.readers.llm?.reader_model ? ` (${result.readers.llm.reader_model})` : ''}`} reader={result.readers.llm} /></div>
          <div className="hw-methods">
            {METHODS.map(([key, name, note]) => (
              <div key={key} className="hw-method">
                <h3>{name}<small>{note}</small></h3>
                {result.methods[key].length ? <ol>{result.methods[key].map((d, i) => <li key={`${d.title}-${i}`}><span>{d.title}</span><em>{d.kind.replace(/_/g, ' ')}</em></li>)}</ol> : <p className="status">Nothing found.</p>}
              </div>
            ))}
          </div>
        </>
      )}
    </section>
  );
}

function Results() {
  const { data, error } = useApi<Summary>('/evaluation/summary');
  if (error) return <LoadError message={error} />;
  if (!data) return <Loading height="16rem" />;
  const top = Math.max(...data.retrieval.map((r) => r.ndcg), 1);
  const groups = [...new Set(data.outside.map((o) => o.group))];
  const held = data.outside.filter((o) => o.group === groups[0]);
  const model = held.find((o) => o.model)?.model;
  return (
    <section className="panel wide hw-results hw-section" id="hw-results">
      <div className="panel-header"><div><h2>7. What the tests found</h2><p>Read from backend/evaluation/results; docs/vector-and-rag.md explains every number and its limits.</p></div></div>
      {held.length > 0 && (
        <div className="hw-final">
          <div className="hw-final-head">
            <span className="eyebrow">The final test</span>
            <h3>{groups[0]}</h3>
            <p className="hw-note">{model ? `The same language model (${model}) in every row that uses one. ` : ''}Alone, it answers from memory; in the platform it only reads the question, and the database calculates.</p>
          </div>
          <div className="hw-final-rows">
            {held.map((o) => (
              <div key={o.label} className={`hw-final-row${o.headline ? ' lead' : ''}`}>
                <span className="hw-final-label">{o.label}</span>
                <div className="hw-final-bar"><small>Answered right</small><i><em style={{ width: pct(o.correct, o.answerable) }} /></i><b>{o.correct}<small>/{o.answerable}</small></b></div>
                <div className="hw-final-bar decline"><small>Declined when it should</small><i><em style={{ width: pct(o.declined, o.should_decline) }} /></i><b>{o.declined}<small>/{o.should_decline}</small></b></div>
              </div>
            ))}
          </div>
        </div>
      )}
      <div className="hw-grid">
        <div>
          <h3>Finding the right documents</h3>
          <p className="hw-note">nDCG@6 on {data.retrieval[0]?.questions ?? 0} test questions written with answers computed by SQL. 1 is a perfect order.</p>
          <div className="simple-bars">{data.retrieval.map((r) => <div key={r.method}><span>{r.method}</span><b>{r.ndcg.toFixed(2)}</b><i><em style={{ width: `${(100 * r.ndcg) / top}%` }} /></i></div>)}</div>
        </div>
        <div>
          <h3>Answering questions written by others</h3>
          <p className="hw-note">{data.facts ? `On its own test questions the calculation was right ${data.facts.correct} of ${data.facts.total} times. ` : ''}Questions written by others are harder; the third set was used to develop the readers, so its numbers are not a test.</p>
          <div className="answer-table-wrap">
            <table className="answer-table hw-table">
              <thead><tr><th scope="col">Test set and reader</th><th scope="col" className="num">Right</th><th scope="col" className="num">Declined when it should</th></tr></thead>
              {groups.map((g) => (
                <tbody key={g}>
                  <tr className="hw-group"><th scope="rowgroup" colSpan={3}>{g}</th></tr>
                  {data.outside.filter((o) => o.group === g).map((o) => (
                    <tr key={o.label} className={o.headline ? 'hw-lead' : undefined}>
                      <td>{o.label}</td>
                      <td className="num">{o.correct}/{o.answerable}<br /><small>{pct(o.correct, o.answerable)}</small></td>
                      <td className="num">{o.should_decline ? <>{o.declined}/{o.should_decline}<br /><small>{pct(o.declined, o.should_decline)}</small></> : <small>none in this set</small>}</td>
                    </tr>
                  ))}
                </tbody>
              ))}
            </table>
          </div>
        </div>
        <div>
          <h3>Similar players</h3>
          <p className="hw-note">A player’s statistics from odd games should find his own even games first, his first half of the season his second half{data.similarity.some((s) => s.next_season_first != null) ? ', and one season his own next season, among everyone' : ''}.</p>
          <div className="answer-table-wrap">
            <table className="answer-table hw-table">
              <thead><tr><th scope="col">Measure</th><th scope="col" className="num">Odd/even</th><th scope="col" className="num">Halves</th>{data.similarity.some((s) => s.next_season_first != null) && <th scope="col" className="num">Next season</th>}</tr></thead>
              <tbody>{data.similarity.map((s) => <tr key={s.method}><td>{s.method}</td><td className="num">{pct(s.own_half_first, 1)}</td><td className="num">{pct(s.later_half_first, 1)}</td>{s.next_season_first != null && <td className="num">{pct(s.next_season_first, 1)}</td>}</tr>)}</tbody>
            </table>
          </div>
        </div>
      </div>
    </section>
  );
}

const SECTIONS: [string, string][] = [
  ['hw-data', 'The data'], ['hw-vectors', 'Vectors and the player map'], ['hw-pipeline', 'From question to answer'], ['hw-ml', 'Machine learning'],
  ['hw-checks', 'Checks and confidence'], ['hw-serving', 'Serving'], ['hw-results', 'What the tests found'], ['hw-limits', 'What it cannot do'],
];

const DATA: [string, string, string][] = [
  ['Box scores', 'Every game, player and team', '2023-24, 2024-25, 2025-26'],
  ['Play-in and playoffs', 'Kept apart from the regular season, as on NBA.com', 'the same seasons'],
  ['Shots', 'Location and zone of every shot', 'the same seasons'],
  ['Matchups', 'Who guarded whom, possession by possession totals', 'the same seasons'],
  ['Two-man pairs', 'Team-mates on the floor together', 'the same seasons'],
  ['Play-by-play', '3,959 games: every made shot, clutch misses, technicals, runs and leads', 'the same seasons'],
  ['History', 'Box scores, shots, season totals, All-Star and All-NBA', '2000-01 to 2022-23, for training only'],
];

const ML: [string, string, string][] = [
  ['Similar players', 'Linear discriminant analysis learns 32 directions in which players differ much more than one player’s own games differ from each other: his odd games should find his even games, and one season his next. Similarity is a distance in that space. Find similar then checks a match on 12 aspects, 5 of them outside the learned model on purpose.', 'Player pages, Scout'],
  ['Roles', 'K-means groups the learned vectors into 8 roles (shot creator, playmaker, floor spacer…). The colours of the map above are these groups.', 'Player pages, the map'],
  ['Next season', 'A ridge regression learns how minutes, points, rebounds, assists, true shooting and Game Score change from one season to the next, from age, level, history and era: 22 pairs of seasons, about 8,000 players. Every projection has a likely range meant to hold the real number 8 times in 10.', 'Next season'],
  ['Historical comparables', 'The ten players of 2000-01 to 2022-23 most like a player at the same age, and how many of them later had a star season.', 'Player pages'],
];

const CONFIDENCE: [string, string][] = [
  ['0.95', 'The model’s reading was calculated, and the word-matching reader reached the same leader or number'],
  ['0.80', 'Calculated, with nothing to compare'], ['0.60', 'The two readers disagree'], ['0.50', 'Only the word-matching reader calculated'],
  ['0.30', 'Made from documents only'], ['0', 'Declined, or asked back'],
];

const LIMITS = [
  'Seasons before 2023-24 (careers, all-time records): only used to train the models, not answered.',
  'Awards, the draft, contracts, injuries and news: not statistics the database holds.',
  'Lineups of three or more players: only two-man pairs are stored.',
  'Judgements (“who is better”) are answered as a view argued from the numbers, and say so.',
  'Positions are guard, forward and center only, as stored; a point guard question is answered for guards.',
  'The current season, 2025-26, was still being played when the data was loaded.',
];

export function HowItWorks() {
  return (
    <>
      <PageHead season={false} title="How it works" intro="Where the numbers come from, how a question becomes a checked answer, what the vectors and models do, and how well each part did in the tests." />
      <nav className="hw-toc" aria-label="On this page">{SECTIONS.map(([id, name], i) => <a key={id} href={`#how`} onClick={(e) => { e.preventDefault(); document.getElementById(id)?.scrollIntoView({ behavior: 'smooth', block: 'start' }); }}><span>{i + 1}</span>{name}</a>)}</nav>

      <section className="panel wide hw-section" id="hw-data">
        <div className="panel-header"><div><h2>1. The data</h2><p>All statistics come from NBA.com’s public statistics, read with the open-source nba_api package, and are stored in PostgreSQL (Supabase).</p></div></div>
        <div className="hw-data">
          <div className="answer-table-wrap">
            <table className="answer-table hw-table">
              <thead><tr><th scope="col">What</th><th scope="col">Detail</th><th scope="col">Seasons</th></tr></thead>
              <tbody>{DATA.map(([what, detail, when]) => <tr key={what}><td><b>{what}</b></td><td>{detail}</td><td>{when}</td></tr>)}</tbody>
            </table>
          </div>
          <div className="hw-facts">
            <div><b>9,384</b><span>documents written from the statistics, for search</span></div>
            <div><b>384</b><span>numbers in each document’s embedding</span></div>
            <div><b>32</b><span>numbers in each player’s learned style vector</span></div>
            <div><b>3,957 / 3,959</b><span>games whose play-by-play ends on the box score’s final score</span></div>
          </div>
        </div>
        <p className="hw-note">Rates and averages are ranked only over players who meet NBA.com’s leaderboard minimums (58 games; for percentages 300 made field goals, 82 made threes or 125 made free throws), scaled to a slice of the season. Totals have no minimum.</p>
      </section>

      <section className="panel wide hw-section" id="hw-vectors">
        <div className="panel-header"><div><h2>2. Vectors, and the player map</h2><p>The platform uses two kinds of vectors, both stored in PostgreSQL with the pgvector extension.</p></div></div>
        <div className="hw-two">
          <article className="hw-card">
            <span className="eyebrow">Text embeddings · 384 numbers</span>
            <h3>Finding documents</h3>
            <p>Each document (a player’s season, shot profile, matchups, form; a team’s season; a game) is turned into 384 numbers by the all-MiniLM-L6-v2 model, so that texts with similar meaning sit close together. A question is embedded the same way, and the nearest documents are found by cosine distance. Four ways of searching were compared: keyword (full text), vector, hybrid (both, merged by rank) and planned (filters and rankings first).</p>
          </article>
          <article className="hw-card">
            <span className="eyebrow">Player vectors · 32 numbers</span>
            <h3>Comparing players</h3>
            <p>Each player’s season is described by 42 features (role, scoring, shot selection, passing, rebounding, defence) and turned into 32 numbers by a model trained so that the same player looks alike from one half of the season to the other. Players with a similar game end up close together. This is what Find similar, replacements and the map below use.</p>
          </article>
        </div>
        <PlayerMap />
      </section>

      <section className="panel wide hw-section" id="hw-pipeline">
        <div className="panel-header"><div><h2>3. From a question to an answer</h2><p>Numbers are calculated from the database, never written by a language model.</p></div></div>
        <ol className="pipeline">{STEPS.map(([name, text], i) => <li key={name}><span className="pipeline-no">{i + 1}</span><b>{name}</b><p>{text}</p></li>)}</ol>
        <p className="hw-note">Questions a query cannot express go to specialised calculations: single plays and the flow of games from the play-by-play, stretches of the season and streaks, shot zones, one-on-one matchups, two-man pairs and similar players. A question the database cannot answer is declined with the reason, rather than guessed.</p>
      </section>
      <Compare />

      <section className="panel wide hw-section" id="hw-ml">
        <div className="panel-header"><div><h2>4. Machine learning on the site</h2><p>Each model was tested on data it never saw; the results are on the pages that use it and in the technical record.</p></div></div>
        <div className="hw-ml">{ML.map(([name, text, where]) => <article key={name} className="hw-card"><h3>{name}</h3><p>{text}</p><small className="hw-where">Used on: {where}</small></article>)}</div>
      </section>

      <section className="panel wide hw-section" id="hw-checks">
        <div className="panel-header"><div><h2>5. Checks and confidence</h2><p>Every written answer is checked before it is shown.</p></div></div>
        <div className="hw-two">
          <article className="hw-card">
            <h3>Grounding</h3>
            <p>Every number in the written answer must appear in a source (rounding allowed, added precision not), and every citation must point to a source that exists. A number missing from the sources is shown under the answer.</p>
          </article>
          <article className="hw-card">
            <h3>Confidence</h3>
            <p>Two readers read the same question: the language model and a reader that matches words. When both reach the same leader or number, they rarely share a mistake.</p>
            <table className="answer-table hw-table hw-conf"><tbody>{CONFIDENCE.map(([v, text]) => <tr key={v}><td className="num"><b>{v}</b></td><td>{text}</td></tr>)}</tbody></table>
          </article>
        </div>
      </section>

      <section className="panel wide hw-section" id="hw-serving">
        <div className="panel-header"><div><h2>6. Serving</h2><p>React and TypeScript in the browser, FastAPI in Python on the server, PostgreSQL with pgvector on Supabase’s free plan.</p></div></div>
        <div className="hw-ml">
          <article className="hw-card"><h3>Cache</h3><p>Data pages are kept for ten minutes, keyed by their whole address; when many ask for the same page at once, one request computes it and the rest wait for it. Nothing personal is cached.</p></article>
          <article className="hw-card"><h3>Search</h3><p>Vector search compares every vector exactly; an HNSW index was measured and is not needed at this size.</p></article>
          <article className="hw-card"><h3>Repeatable tests</h3><p>Every evaluation is pinned to the 2024-25 regular season with a frozen reader prompt, so results of different dates can be compared. Features that need several seasons are live only.</p></article>
        </div>
      </section>

      <Results />

      <section className="panel wide hw-section" id="hw-limits">
        <div className="panel-header"><div><h2>8. What it cannot do</h2><p>Said plainly, so that a missing answer is not mistaken for a wrong one.</p></div></div>
        <ul className="hw-limits">{LIMITS.map((l) => <li key={l}>{l}</li>)}</ul>
      </section>
    </>
  );
}
