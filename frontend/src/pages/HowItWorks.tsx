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

const STEPS: [string, string, string][] = [
  ['Question', 'You ask in ordinary words. A follow-up such as “and at home?” is first made into a complete question.', '“How many 30-point games did Devin Booker have?”'],
  ['Reader', 'A language model turns the question into a precise request: who, which games, which statistic, what to calculate. It does not answer and never writes a number. If no model is available, a simpler reader that matches words does the same job.', 'Count games · Devin Booker · points 30 or more · 2025-26 regular season'],
  ['Calculation', 'The database works the request out over every box score of that season, using NBA.com’s minimums for leaderboards. This is where every number comes from.', '64 games checked, 24 with 30 or more points'],
  ['Retrieval', 'For questions that need a description rather than a number (how a player scores, who guards him), the matching texts are found among 9,384 written from the statistics.', 'Not needed here: a count is a calculation'],
  ['Answer', 'A language model writes the reply from the results only, and marks each fact with the number of its source. A calculated answer can also be shown as it is.', '“Devin Booker had 24 games with 30 or more points in 2025-26, out of 64 played.”'],
  ['Checks', 'Before it is shown, every number in the reply is looked up in the sources, and every source mark must point to a real source. Doubtful answers say so.', '24 and 64 are both in the calculation, so the answer passes'],
];
const TRY = ['Which rookies averaged the most assists?', 'Best three-point shooters at home', 'Who plays like Jalen Brunson?', 'How many 30-point games did Devin Booker have?'];
const METHODS: [keyof Compared['methods'], string, string][] = [
  ['keyword', 'Keyword', 'Texts that contain the question’s words. Good with names, blind to meaning.'],
  ['vector', 'Vector', 'Texts closest in meaning, even in other words (“shooters” finds shot locations).'],
  ['hybrid', 'Hybrid', 'Runs both searches and merges the two lists.'],
  ['planned', 'Planned', 'Applies the question’s filters and ranking first, then fetches the texts of the players at the top.'],
];
const KIND: Record<string, string> = { player_season: 'season summary', shot_profile: 'where his shots come from', matchups: 'who guarded him', form: 'recent form', pairs: 'two-man pairs', team_season: 'team season', game: 'game report' };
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
  const picked = new Map<string, number>();
  if (result) for (const docs of Object.values(result.methods)) for (const t of new Set(docs.map((d) => d.title))) picked.set(t, (picked.get(t) ?? 0) + 1);
  return (
    <section className="panel wide hw-compare">
      <div className="panel-header"><div><h2>One question, every method</h2><p>Try it yourself: type a question and see how each reader understands it, and which texts each of the four search methods would find for it. This shows the steps before the answer is written.</p></div></div>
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
          <div className="hw-search-head">
            <h3>The search step: which texts would each method hand to the writer?</h3>
            <p className="hw-note">The site holds 9,384 short texts written from the statistics. When a question needs a description (how a player scores, who guards him), the six best texts are given to the language model to write from. Each list shows the six one method picks, best first; the grey line says what kind of text it is. A text marked ● was picked by more than one method.</p>
            {[result.readers.rules, result.readers.llm].some((r) => r?.provider === 'calculated') && <p className="hw-plain"><b>For this question:</b> the answer above was calculated straight from the box scores, so these texts were not needed. Try “Who plays like Jalen Brunson?” to see search matter.</p>}
          </div>
          <div className="hw-methods">
            {METHODS.map(([key, name, note]) => (
              <div key={key} className="hw-method">
                <h3>{name}<small>{note}</small></h3>
                {result.methods[key].length ? <ol>{result.methods[key].map((d, i) => <li key={`${d.title}-${i}`}><span>{d.title}{(picked.get(d.title) ?? 0) > 1 && <b className="hw-shared" title="Picked by more than one method"> ●</b>}</span><em>{KIND[d.kind] ?? d.kind.replace(/_/g, ' ')}</em></li>)}</ol> : <p className="status">Nothing found.</p>}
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
      <div className="panel-header"><div><h2>7. What the tests found</h2><p>Every part was tested on questions or data it had not seen while it was being built. The figures below are read straight from the saved test results.</p></div></div>
      {held.length > 0 && (
        <div className="hw-final">
          <div className="hw-final-head">
            <span className="eyebrow">The final test</span>
            <h3>{groups[0]}</h3>
            <p className="hw-note">{model ? `The same language model (${model}) in every row that uses one. ` : ''}Asked on its own, the model answers from memory and often gets numbers wrong. Inside the platform it only reads the question; the database does the calculating. “Declined when it should” counts questions the data cannot answer, where saying so is the right reply.</p>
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
          <p className="hw-note">Does search put the useful texts at the top? Scored with nDCG@6 on {data.retrieval[0]?.questions ?? 0} test questions: 1 means the right texts came first, 0 that none were in the top six.</p>
          <div className="simple-bars">{data.retrieval.map((r) => <div key={r.method}><span>{r.method}</span><b>{r.ndcg.toFixed(2)}</b><i><em style={{ width: `${(100 * r.ndcg) / top}%` }} /></i></div>)}</div>
        </div>
        <div>
          <h3>Answering questions written by others</h3>
          <p className="hw-note">{data.facts ? `On its own test questions the calculation was right ${data.facts.correct} of ${data.facts.total} times. ` : ''}Questions written by other people are harder, because they are phrased in ways the builder did not expect. The third set was used while improving the readers, so its numbers show progress, not a fair test.</p>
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
          <p className="hw-note">A test with no human opinion: split each player’s season in two (odd and even games, or the two halves). Searching with one part, how often is the player’s own other part the most similar of everyone{data.similarity.some((s) => s.next_season_first != null) ? ', and how often does one season find the same player’s next season first' : ''}?</p>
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
  ['hw-checks', 'Checks and confidence'], ['hw-serving', 'Serving'], ['hw-results', 'What the tests found'], ['hw-limits', 'What it cannot do'], ['hw-words', 'Words used here'],
];

const SHORT: [string, string, string][] = [
  ['Understand', 'A language model reads your question and turns it into a precise request for the database.', 'It does not answer the question itself.'],
  ['Calculate', 'The database works out every number from the box scores, shots and matchups it holds.', 'Numbers never come from the model’s memory.'],
  ['Write and check', 'The model writes the reply from those results only, and each number is checked against them before you see it.', 'If something cannot be answered, it says why.'],
];

const DATA: [string, string, string][] = [
  ['Box scores', 'Every game, player and team', '2023-24, 2024-25, 2025-26'],
  ['Play-in and playoffs', 'Kept apart from the regular season, as on NBA.com', 'the same seasons'],
  ['Shots', 'Where every shot was taken from, and whether it went in', 'the same seasons'],
  ['Matchups', 'Who guarded whom, and what the scorer did against him', 'the same seasons'],
  ['Two-man pairs', 'How teams did with two team-mates on the floor together', 'the same seasons'],
  ['Play-by-play', '3,959 games, play by play: every made shot, clutch misses, technicals, runs and leads', 'the same seasons'],
  ['History', 'Box scores, shots, season totals, All-Star and All-NBA', '2000-01 to 2022-23, only to train the models'],
];

const ML: [string, string, string, string][] = [
  ['Similar players', 'Finds the players whose game is most like another’s.', 'Each player’s season is described by 42 statistics. Linear discriminant analysis (LDA) learns which combinations of them stay the same for a player from one part of a season to the next, and keeps 32 of them. Two players are similar when those 32 numbers are close. Find similar then shows how close they are on 12 separate aspects, 5 of them deliberately outside the learned model, so the match can be checked by eye.', 'Player pages, Scout'],
  ['Roles', 'Sorts players into 8 types, such as shot creator, playmaker and floor spacer.', 'K-means puts players whose 32 numbers lie close together into the same group, without being told the groups in advance. The colours on the map above are these groups.', 'Player pages, the map'],
  ['Next season', 'Projects every player’s next season, with a likely range.', 'A ridge regression learns from 22 pairs of past seasons (about 8,000 players) how minutes, points, rebounds, assists, shooting and Game Score usually change, given a player’s age, level and history. The range is set to hold the real number about 8 times in 10.', 'Next season'],
  ['Historical comparables', 'Finds players of the past who looked like a player at the same age.', 'The ten players of 2000-01 to 2022-23 closest at the same age, and how many of them later had a star season: a rough guide to what can happen next.', 'Player pages'],
];

const CONFIDENCE: [string, string][] = [
  ['0.95', 'The answer was calculated, and the simple word-matching reader, working alone, reached the same result'],
  ['0.80', 'Calculated, but there was nothing to compare it with'], ['0.60', 'The two readers reached different results'], ['0.50', 'Only the word-matching reader could calculate it'],
  ['0.30', 'Written from descriptive texts only, with no calculation'], ['0', 'Declined, or a question asked back'],
];

const LIMITS = [
  'Seasons before 2023-24 (careers, all-time records): they are only used to train the models, not to answer questions.',
  'Awards, the draft, contracts, injuries and news: these are not statistics the database holds.',
  'Lineups of three or more players: only two-man pairs are stored.',
  'Judgements (“who is better?”) are answered as a view argued from the numbers, and the answer says so.',
  'Positions are guard, forward and center only, as stored; a point guard question is answered for guards.',
  'The current season, 2025-26, was still being played when the data was loaded.',
];

const WORDS: [string, string][] = [
  ['RAG (retrieval-augmented generation)', 'A language model that first looks things up (retrieval) and then writes its reply from what it found (generation), instead of answering from memory.'],
  ['Language model', 'A program trained on a great deal of text to read and write language. Here it reads questions and writes replies; it does not supply facts.'],
  ['Vector', 'A list of numbers that places something in space, like map coordinates but with more than two. Things that are alike get coordinates close together.'],
  ['Embedding', 'A vector made from a piece of text, so that texts with a similar meaning end up close together.'],
  ['pgvector', 'An extension that lets the PostgreSQL database store vectors and find the closest ones.'],
  ['Cosine distance', 'A way to measure how far apart two vectors point; used to find the texts closest in meaning to a question.'],
  ['Full-text search', 'Classic search by words: finds texts that contain the words of the question.'],
  ['Hybrid search', 'Runs word search and vector search, then merges the two lists.'],
  ['LDA', 'Linear discriminant analysis: learns the combinations of statistics that tell players apart best, while staying stable for the same player.'],
  ['K-means', 'Puts points into a chosen number of groups, so that points in a group lie close together.'],
  ['Ridge regression', 'Fits a straight-line formula from past examples, held back from extreme values so it does not overreact to small samples.'],
  ['PCA', 'Principal component analysis: flattens many numbers into two, keeping as much of the spread as possible, so they can be drawn on a map.'],
  ['nDCG', 'A score from 0 to 1 for a search result: high when the most useful results come first.'],
  ['Grounding', 'Checking that every number in a reply appears in the sources it came from.'],
  ['Held-out test', 'A test on data kept aside while building, so the result shows how the system does on something new.'],
];

export function HowItWorks() {
  return (
    <>
      <PageHead season={false} title="How it works" intro="How a question in plain words becomes a checked answer, where the numbers come from, what the vectors and models do, and how well each part did when tested." />
      <nav className="hw-toc" aria-label="On this page">{SECTIONS.map(([id, name], i) => <a key={id} href={`#how`} onClick={(e) => { e.preventDefault(); document.getElementById(id)?.scrollIntoView({ behavior: 'smooth', block: 'start' }); }}><span>{i + 1}</span>{name}</a>)}</nav>

      <section className="panel wide hw-section hw-short-panel">
        <div className="panel-header"><div><span className="eyebrow">The short version</span><h2>Three steps, and the model never invents a number</h2><p>This is retrieval-augmented generation (RAG): facts are looked up or calculated first, and only then is the reply written from them.</p></div></div>
        <ol className="hw-short">{SHORT.map(([name, text, note], i) => <li key={name}><span className="pipeline-no">{i + 1}</span><b>{name}</b><p>{text}</p><small>{note}</small></li>)}</ol>
      </section>

      <section className="panel wide hw-section" id="hw-data">
        <div className="panel-header"><div><h2>1. The data</h2><p>Everything comes from NBA.com’s public statistics, collected with the open-source nba_api package and stored in a PostgreSQL database (on Supabase).</p></div></div>
        <p className="hw-plain"><b>In short:</b> three full seasons in detail, down to single shots, matchups and plays, and twenty-three older seasons used only to teach the models.</p>
        <div className="hw-data">
          <div className="answer-table-wrap">
            <table className="answer-table hw-table">
              <thead><tr><th scope="col">What</th><th scope="col">Detail</th><th scope="col">Seasons</th></tr></thead>
              <tbody>{DATA.map(([what, detail, when]) => <tr key={what}><td><b>{what}</b></td><td>{detail}</td><td>{when}</td></tr>)}</tbody>
            </table>
          </div>
          <div className="hw-facts">
            <div><b>9,384</b><span>short texts written from the statistics, so they can be searched</span></div>
            <div><b>384</b><span>numbers that capture the meaning of each text</span></div>
            <div><b>32</b><span>numbers that capture each player’s style of play</span></div>
            <div><b>3,957 / 3,959</b><span>games whose play-by-play adds up exactly to the final score</span></div>
          </div>
        </div>
        <p className="hw-note">Leaderboards for averages and percentages only include players who played enough, using NBA.com’s own minimums (58 games; for percentages 300 made field goals, 82 made threes or 125 made free throws), scaled down for part of a season. Totals have no minimum.</p>
      </section>

      <section className="panel wide hw-section" id="hw-vectors">
        <div className="panel-header"><div><h2>2. Vectors, and the player map</h2><p>A vector is a list of numbers that places something in space, like map coordinates but with many more than two. Things that are alike get coordinates close together, so “similar” becomes “nearby”.</p></div></div>
        <div className="hw-two">
          <article className="hw-card">
            <span className="eyebrow">Text embeddings · 384 numbers</span>
            <h3>Finding the right texts</h3>
            <p><b>What it does:</b> finds the texts that mean the same as the question, even when they use different words (“who guards him best” finds a text about his matchups).</p>
            <p><b>How:</b> each text (a player’s season, shot profile, matchups or recent form; a team’s season; a game) is turned into 384 numbers by the all-MiniLM-L6-v2 model. The question is turned into numbers the same way, and the closest texts are found by cosine distance. Four ways of searching were compared: by words, by meaning, both merged, and “planned” (filters and rankings first).</p>
          </article>
          <article className="hw-card">
            <span className="eyebrow">Player vectors · 32 numbers</span>
            <h3>Comparing players</h3>
            <p><b>What it does:</b> places every player by how he plays, so players with a similar game sit close together.</p>
            <p><b>How:</b> each season is described by 42 statistics (role, scoring, shot choice, passing, rebounding, defence) and turned into 32 numbers by a model trained so that the same player looks the same from one half of the season to the other. Find similar, replacements and the map below all use these numbers.</p>
          </article>
        </div>
        <p className="hw-plain"><b>Reading the map:</b> 32 numbers cannot be drawn, so the map flattens them to two (with PCA). Close dots are usually similar players, but some closeness is lost in the flattening. That is why the “nearest players” shown when you click a dot are worked out from all 32 numbers, not from the picture.</p>
        <PlayerMap />
      </section>

      <section className="panel wide hw-section" id="hw-pipeline">
        <div className="panel-header"><div><h2>3. From a question to an answer</h2><p>One real question, followed through every step. The numbers in the example are the database’s own.</p></div></div>
        <ol className="pipeline">{STEPS.map(([name, text, example], i) => <li key={name}><span className="pipeline-no">{i + 1}</span><b>{name}</b><p>{text}</p><p className="pipeline-ex"><small>Example</small>{example}</p></li>)}</ol>
        <p className="hw-note">Some questions do not fit a simple request, so they have their own calculations: single plays and the flow of games, stretches of the season and streaks, shot zones, one-on-one matchups, two-man pairs and similar players. A question the data cannot answer is declined with the reason, rather than guessed.</p>
      </section>
      <Compare />

      <section className="panel wide hw-section" id="hw-ml">
        <div className="panel-header"><div><h2>4. Machine learning on the site</h2><p>Four parts of the site learned from data rather than following hand-written rules. Each was tested on data it never saw while it was trained.</p></div></div>
        <div className="hw-ml">{ML.map(([name, plain, how, where]) => <article key={name} className="hw-card"><h3>{name}</h3><p className="hw-lead">{plain}</p><p>{how}</p><small className="hw-where">Used on: {where}</small></article>)}</div>
      </section>

      <section className="panel wide hw-section" id="hw-checks">
        <div className="panel-header"><div><h2>5. Checks and confidence</h2><p>Language models can sound sure while being wrong, so every written answer is checked before it is shown.</p></div></div>
        <div className="hw-two">
          <article className="hw-card">
            <h3>Grounding: is every number backed?</h3>
            <p>Every number in the reply must appear in one of its sources (rounding is allowed, extra precision is not), and every source mark such as [1] must point to a source that exists. If a number cannot be found, a short note under the answer says so.</p>
          </article>
          <article className="hw-card">
            <h3>Confidence: how sure is the answer?</h3>
            <p>The question is also read by a second, much simpler reader that only matches words. The two work in completely different ways, so when both reach the same result they are rarely both wrong. The score reflects that:</p>
            <table className="answer-table hw-table hw-conf"><tbody>{CONFIDENCE.map(([v, text]) => <tr key={v}><td className="num"><b>{v}</b></td><td>{text}</td></tr>)}</tbody></table>
          </article>
        </div>
      </section>

      <section className="panel wide hw-section" id="hw-serving">
        <div className="panel-header"><div><h2>6. Serving</h2><p>The pages run in the browser (React and TypeScript), ask a Python server (FastAPI), which reads a PostgreSQL database with pgvector on Supabase’s free plan.</p></div></div>
        <div className="hw-ml">
          <article className="hw-card"><h3>Cache</h3><p>A page’s data is kept for ten minutes, so the next visitor gets it at once. When many ask for the same page together, it is computed once and shared. Nothing personal is kept this way.</p></article>
          <article className="hw-card"><h3>Search</h3><p>Vector search compares the question with every text, exactly. A speed-up index (HNSW) was measured and is not needed at this size.</p></article>
          <article className="hw-card"><h3>Repeatable tests</h3><p>Every test uses the 2024-25 regular season and frozen instructions for the reader, so results from different dates can be compared fairly. Features that need several seasons are live only.</p></article>
        </div>
      </section>

      <Results />

      <section className="panel wide hw-section" id="hw-limits">
        <div className="panel-header"><div><h2>8. What it cannot do</h2><p>Said plainly, so that a missing answer is not mistaken for a wrong one.</p></div></div>
        <ul className="hw-limits">{LIMITS.map((l) => <li key={l}>{l}</li>)}</ul>
      </section>

      <section className="panel wide hw-section" id="hw-words">
        <div className="panel-header"><div><h2>9. Words used here</h2><p>The technical terms on this page, in a sentence each.</p></div></div>
        <dl className="hw-words">{WORDS.map(([term, meaning]) => <div key={term}><dt>{term}</dt><dd>{meaning}</dd></div>)}</dl>
      </section>
    </>
  );
}
