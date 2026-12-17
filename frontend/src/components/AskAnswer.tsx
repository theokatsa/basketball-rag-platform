import { Fragment, useMemo, useState } from 'react';
import { useApp } from '../AppContext';
import { teamVars } from '../teamColors';
import { teamLogo } from '../utils';
import { Avatar } from './Avatar';
import { PlayerCell, RowActions } from './Common';
import { AnswerFeedback } from './Feedback';
import { CopyIcon } from './Icons';
import { QueryEditor } from './QueryEditor';
import type { StatQuery } from './QueryEditor';

export type Source = { ref: number; kind: string; title: string; player_id: number | null; full_name: string; season: string; source_text: string; similarity: number | null };
type Checks = { numbers: number; unsupported_numbers: string[]; misattributed?: string[]; invalid_citations: number[]; grounded: boolean };
type Table = { columns: string[]; rows: (string | number)[][] };
export type Answer = { options: string[]; understood: string; table: Table | null; answer: string; provider: string; model: string; sources: Source[]; plan: string[]; intent: string; checks: Checks | null; retrieval_ms: number; generation_ms: number; ask_id?: string | null; model_error?: string | null;
  reader?: 'llm' | 'rules' | 'edited'; query?: StatQuery | null; reader_note?: string; reader_model?: string;
  confidence?: number; signals?: { agree?: boolean | null; fallback?: boolean; calculated?: boolean };
  /** The season and kind of games the answer counts. */
  season?: { season: string; kind: string; label: string } | null;
  /** Questions about the game the answer named, written out in full. */
  follow_ups?: string[] };

/** Why this answer may be a misreading, or null: the two readers disagree, a fallback answered, or documents did. */
function doubt(result: Answer): string | null {
  if (!result.confidence || result.provider === 'declined' || result.provider === 'clarify') return null;
  if (result.intent === 'opinion') return 'This is a view argued from the numbers in the sources, not a calculated fact: the numbers are exact, the judgement is not.';
  if (result.signals?.agree === false) return 'The two ways of reading the question disagree, so this may answer something else than you asked.';
  if (result.signals?.fallback && result.confidence < 0.5) return 'The language model could not use this question, so the word-matching reader answered; it often misses conditions.';
  if (result.confidence <= 0.3) return 'This answer was assembled from documents, not calculated; it may not answer the question exactly.';
  return null;
}

/** One short line when the grounding check finds a number the sources lack. The owner check
 * (numbers the sources give to another player or team) misfires on lists and tables, so it is
 * kept in the logs and the evaluation, not shown under the answer. */
function checkNote(c: Checks): string | null {
  const n = c.unsupported_numbers.length;
  if (n > 0) {
    const shown = c.unsupported_numbers.slice(0, 3).join(', ');
    return n === 1 ? `One number (${shown}) is not in the sources; open the sources to check it.`
      : `${n} numbers (${shown}${n > 3 ? ', …' : ''}) are not in the sources; open the sources to check them.`;
  }
  if (c.invalid_citations.length > 0) return 'The answer cites a source that is not in the list; check the sources.';
  return null;
}

const FOLLOW_UPS = ['And at home?', 'What about Jokic?', 'And against the Celtics?'];
export const SCOPE = 'The 2023-24, 2024-25 and 2025-26 seasons, each with its regular season, play-in and playoffs: box scores, shots, every play of every game (buzzer-beaters, game-winners, comebacks, technicals), matchups, two-man lineups, team results, quarters and clutch time. The season comes from the question or the day it names; for records and rankings a question that names none looks across every season held ("this season" keeps it to the current one), and a follow-up stays where the conversation was.';
export const NOT_COVERED = 'Careers before these seasons, award winners and the draft, contracts and salaries, and what numbers cannot tell, such as character, injuries or news. Judgements such as "who is better" or "who should the Lakers sign" are answered as a view built on the numbers.';

function status(result: Answer): { label: string; tone: 'good' | 'plain' | 'warn' | 'accent' } {
  switch (result.provider) {
    case 'calculated': return { label: 'Calculated from the tables', tone: 'good' };
    case 'extractive': return { label: 'Quoted from the sources', tone: 'plain' };
    case 'declined': return { label: 'Not in the database', tone: 'warn' };
    case 'clarify': return { label: 'Which statistic?', tone: 'accent' };
    case 'memory': return { label: 'From this conversation', tone: 'plain' };
    default: return { label: `Written by ${result.model || 'a language model'}`, tone: 'accent' };
  }
}

/** Answer text with [n] and [n, m] turned into buttons that jump to evidence card n, and **x** in bold. */
function Cited({ text, refs, onCite }: { text: string; refs: Set<number>; onCite: (n: number) => void }) {
  const parts = text.split(/(\[\d+(?:\s*,\s*\d+)*\]|\*\*[^*]+\*\*)/);
  return <>{parts.map((part, i) => {
    const group = /^\[([\d,\s]+)\]$/.exec(part)?.[1].split(',').map(Number);
    if (group?.every((n) => refs.has(n))) return <span key={i} className="cite-group">{group.map((n) => <button type="button" key={n} className="cite" aria-label={`Show source ${n}`} onClick={() => onCite(n)}>{n}</button>)}</span>;
    if (/^\*\*[^*]+\*\*$/.test(part)) return <b key={i}>{part.slice(2, -2)}</b>;
    return <Fragment key={i}>{numbered(part)}</Fragment>;
  })}</>;
}

/** Seasons ("2025-26") and years stay plain; statistics ("31.1", "55.3%", "+16.3", "68") are set apart so the eye finds them. */
const NUM = /(\b(?:19|20)\d{2}(?:-\d{2})?\b|(?<![\w.])[+-]?\d+(?:[.,]\d+)*%?(?![\w]))/g;
function numbered(text: string) {
  const parts = text.split(NUM);
  if (parts.length === 1) return text;
  return parts.map((p, i) => (i % 2 === 1 && !/^(?:19|20)\d{2}(?:-\d{2})?$/.test(p) ? <span key={i} className="num">{p}</span> : p));
}

const BULLET = /^\s*[-•*](?!\d)\s*/;
const ORDERED = /^\s*(\d{1,2})[.)]\s+/;

/** A numbered item "Name, Team, details [1]: body" as a bold name, quieter details, then the body. */
function Item({ text, refs, onCite }: { text: string; refs: Set<number>; onCite: (n: number) => void }) {
  const colon = text.indexOf(': ');
  // No colon: a short line is all head ("Name, Team, similarity 0.46 [1]."), a long one all body.
  const head = colon > 0 && colon < 160 ? text.slice(0, colon) : colon < 0 && text.length < 160 && text.includes(', ') ? text : '';
  const body = head && head !== text ? text.slice(colon + 2) : '';
  if (!head) return <span className="item-body"><Cited text={text} refs={refs} onCite={onCite} /></span>;
  const comma = head.indexOf(', ');
  const name = comma > 0 ? head.slice(0, comma) : head;
  const meta = comma > 0 ? head.slice(comma + 2) : '';
  return (
    <>
      <span className="item-head"><b className="item-name"><Cited text={name} refs={refs} onCite={onCite} /></b>{meta && <span className="item-meta"><Cited text={meta} refs={refs} onCite={onCite} /></span>}</span>
      {body && <span className="item-body"><Cited text={body} refs={refs} onCite={onCite} /></span>}
    </>
  );
}

type Block = { kind: 'p' | 'ul' | 'ol'; lines: string[] };

/** The written answer as paragraphs and lists: "-" lines become a list, "1." lines a numbered list, blank lines split paragraphs.
 * A closing paragraph after a list (how it was counted) is set as a quieter note. */
export function RichText({ text, refs = new Set(), onCite = () => {}, caret = false }: { text: string; refs?: Set<number>; onCite?: (n: number) => void; caret?: boolean }) {
  const blocks: Block[] = [];
  for (const line of text.split('\n')) {
    if (!line.trim()) { blocks.push({ kind: 'p', lines: [] }); continue; }
    const kind: Block['kind'] = BULLET.test(line) ? 'ul' : ORDERED.test(line) ? 'ol' : 'p';
    const clean = kind === 'ul' ? line.replace(BULLET, '') : kind === 'ol' ? line.replace(ORDERED, '') : line;
    const last = blocks[blocks.length - 1];
    if (last && last.kind === kind && (kind !== 'p' || last.lines.length)) last.lines.push(clean);
    else blocks.push({ kind, lines: [clean] });
  }
  const shown = blocks.filter((b) => b.lines.length);
  const hasList = shown.some((b) => b.kind !== 'p');
  return (
    <div className={`answer-text${hasList ? ' has-list' : ''}`}>
      {shown.map((b, i) => {
        const end = caret && i === shown.length - 1 ? <span className="type-caret" aria-hidden="true" /> : null;
        if (b.kind === 'ol') return <ol key={i} className="answer-ranked">{b.lines.map((l, j) => <li key={j}><Item text={l} refs={refs} onCite={onCite} />{j === b.lines.length - 1 && end}</li>)}</ol>;
        if (b.kind === 'ul') return <ul key={i}>{b.lines.map((l, j) => <li key={j}><Cited text={l} refs={refs} onCite={onCite} />{j === b.lines.length - 1 && end}</li>)}</ul>;
        const coda = !caret && i === shown.length - 1 && i > 0 && shown[i - 1].kind !== 'p';
        return <p key={i} className={coda ? 'answer-coda' : undefined}>{b.lines.map((l, j) => <Fragment key={j}>{j > 0 && <br />}<Cited text={l} refs={refs} onCite={onCite} /></Fragment>)}{end}</p>;
      })}
      {!shown.length && caret && <p><span className="type-caret" aria-hidden="true" /></p>}
    </div>
  );
}

/** The answer as plain text for the clipboard. */
const plain = (text: string) => text.replace(/\s?\[\d+(?:\s*,\s*\d+)*\]/g, '').replace(/\*\*/g, '').trim();

const NUMERIC = /^[+-]?[\d.,]+%?$|^\d+-\d+$/;

/** A number in a cell ("33.5", "45.2%", "1,204"), or null. */
const valueOf = (v: string | number) => (typeof v === 'number' ? v : NUMERIC.test(v) && !/^\d+-\d+$/.test(v) ? Number(v.replace(/[,%+]/g, '')) : null);

function AnswerTable({ table }: { table: Table }) {
  const { players, open } = useApp();
  const byName = useMemo(() => new Map(players.map((p) => [p.full_name, p])), [players]);
  // Teams by full name and by abbreviation, from the players' clubs: a team cell gets its logo and colour.
  const teams = useMemo(() => {
    const out = new Map<string, number>();
    for (const p of players) if (p.club_team_id != null) { if (p.club_full_name) out.set(p.club_full_name, p.club_team_id); if (p.club) out.set(p.club, p.club_team_id); }
    return out;
  }, [players]);
  const numeric = table.columns.map((_, j) => table.rows.every((r) => r[j] === '' || typeof r[j] === 'number' || NUMERIC.test(String(r[j]))));
  const rankCol = table.columns.findIndex((c) => c === '#' || /^rank$/i.test(c));
  const seasonCol = table.columns.findIndex((c) => /^season$/i.test(c));
  // The statistic the table is about: its last number column, shown with a bar when the rows are a ranking or seasons.
  const values = (j: number) => table.rows.map((r) => valueOf(r[j]));
  const barCol = (() => {
    if (table.rows.length < 2) return -1;
    for (let j = table.columns.length - 1; j >= 0; j -= 1) {
      if (!numeric[j] || j === rankCol || j === seasonCol) continue;
      const v = values(j);
      return v.every((x) => x != null && x >= 0) && Math.max(...(v as number[])) > 0 ? j : -1;
    }
    return -1;
  })();
  const most = barCol >= 0 ? Math.max(...(values(barCol) as number[])) : 0;
  const leaderboard = rankCol >= 0;
  return (
    <div className={`answer-table-wrap${leaderboard ? ' is-ranking' : ''}`}>
      <table className="answer-table">
        <thead><tr>{table.columns.map((c, j) => <th scope="col" key={c} className={numeric[j] ? 'num' : undefined}>{c}</th>)}</tr></thead>
        <tbody>{table.rows.map((row, i) => {
          const player = row.map((v) => (typeof v === 'string' ? byName.get(v) : undefined)).find(Boolean);
          const teamId = player?.club_team_id ?? row.map((v) => (typeof v === 'string' ? teams.get(v) : undefined)).find((x) => x != null) ?? null;
          return (
            <tr key={i} className={teamId != null ? 'has-team' : undefined} style={teamId != null ? teamVars(teamId) : undefined}>{row.map((v, j) => {
              const cell = typeof v === 'string' ? byName.get(v) : undefined;
              const team = cell == null && typeof v === 'string' ? teams.get(v) : undefined;
              if (j === rankCol) {
                const n = Number(v);
                return <td key={j} className="rank-cell"><span className={`rank-badge${n >= 1 && n <= 3 ? ` medal-${n}` : ''}`}>{v}</span></td>;
              }
              if (j === seasonCol) return <td key={j}><span className="table-season">{v}</span></td>;
              if (cell) {
                return (
                  <td key={j} className="who-cell">
                    <button type="button" className="table-player" onClick={() => open(cell.player_id)}>
                      <Avatar name={cell.full_name} nbaPlayerId={cell.nba_player_id} className="table-avatar" />
                      <span>{v}</span>
                    </button>
                  </td>
                );
              }
              if (team != null && !numeric[j] && String(v).length > 3) {  // a team's full name; abbreviations stay plain text
                const logo = teamLogo(team);
                return (
                  <td key={j} className="who-cell">
                    <span className="table-team">
                      {logo && <img src={logo} alt="" loading="lazy" onError={(e) => { e.currentTarget.style.display = 'none'; }} />}
                      <span>{v}</span>
                    </span>
                  </td>
                );
              }
              if (j === barCol) {
                const x = valueOf(v) ?? 0;
                return (
                  <td key={j} className="num bar-cell">
                    <span className="value-bar" aria-hidden="true"><span style={{ width: `${Math.max(4, (x / most) * 100)}%` }} /></span>
                    <span className="value">{v}</span>
                  </td>
                );
              }
              return <td key={j} className={numeric[j] ? 'num' : undefined}>{v}</td>;
            })}</tr>
          );
        })}</tbody>
      </table>
    </div>
  );
}

function EvidenceCard({ source, lit }: { source: Source; lit: boolean }) {
  const { byId } = useApp();
  const [full, setFull] = useState(false);
  const p = source.player_id != null ? byId.get(source.player_id) : undefined;
  const long = source.source_text.length > 180;
  const kind = p ? (source.title.startsWith(p.full_name) ? source.title.slice(p.full_name.length).trim() : source.title) || source.title : source.kind === 'computed' ? 'Calculated from the tables' : source.kind.replace(/_/g, ' ');
  return (
    <article id={`evidence-${source.ref}`} className={`evidence-card ${lit ? 'lit' : ''}`}>
      <div className="evidence-head">
        <span className="evidence-ref">{source.ref}</span>
        {p ? <PlayerCell player={p} note={kind} /> : <span className="evidence-title"><b>{source.title}</b><small>{kind}</small></span>}
        {p && <RowActions player={p} />}
      </div>
      <p className={full || !long ? '' : 'clamped'}>{source.source_text}</p>
      {long && <button type="button" className="text-button" aria-expanded={full} onClick={() => setFull(!full)}>{full ? 'Show less' : 'Show all'}</button>}
    </article>
  );
}

function readerLine(result: Answer): string {
  if (result.reader === 'edited') return 'Calculated as you changed it';
  if (result.reader === 'llm') return `Read by ${result.reader_model || 'a language model'} into the query below; change it and calculate again`;
  return 'Read by the word-matching reader';
}

type Panel = 'sources' | 'reading' | null;

/** One answer in the chat: the text first, then a row of actions that open the sources and how the question was read. */
export function AskAnswer({ result, question, busy, latest = true, onAsk, onRecalculate }: { result: Answer; question: string; busy: boolean; latest?: boolean; onAsk: (q: string, previous?: string | null) => void; onRecalculate: (query: StatQuery) => void }) {
  const [lit, setLit] = useState<number | null>(null);
  const [panel, setPanel] = useState<Panel>(null);
  const [copied, setCopied] = useState(false);
  const tag = status(result);
  const refs = new Set(result.sources.map((s) => s.ref));
  const seconds = (result.retrieval_ms + result.generation_ms) / 1000;
  const editable = latest && Boolean(result.query) && result.reader !== 'rules';
  const hasReading = result.plan.length > 0 || result.provider === 'calculated' || Boolean(result.query);
  const toggle = (p: Panel) => setPanel((now) => (now === p ? null : p));
  const cite = (n: number) => {
    setPanel('sources');
    window.setTimeout(() => document.getElementById(`evidence-${n}`)?.scrollIntoView({ behavior: 'smooth', block: 'center' }), 60);
    setLit(n); window.setTimeout(() => setLit((v) => (v === n ? null : v)), 1800);
  };
  const copy = async () => {
    try { await navigator.clipboard.writeText(plain(result.answer)); setCopied(true); window.setTimeout(() => setCopied(false), 1500); } catch { /* no clipboard on plain http */ }
  };
  const declined = result.provider === 'declined';
  const why = doubt(result);
  return (
    <div className="ask-result" aria-live="polite">
      <article className={`answer-card tone-${tag.tone}`}>
        <header className="answer-meta">
          <span className="answer-status"><i aria-hidden="true" />{tag.label}</span>
          {result.season && !declined && <span className="kind-tag answer-season" title="The season and games this answer counts">{result.season.label}</span>}
          {seconds > 0 && <small>{seconds < 1 ? `${Math.round(seconds * 1000)} ms` : `${seconds.toFixed(1)} s`}</small>}
        </header>
        {result.understood && result.understood !== question.trim() && <p className="answer-understood">Understood as “{result.understood}”</p>}
        <RichText text={result.answer} refs={refs} onCite={cite} />
        {why && <p className="check-line warn" role="note">{why} {result.query && hasReading && <button type="button" className="text-button" onClick={() => setPanel('reading')}>Check how it was read</button>}</p>}
        {result.options?.length > 0 && (
          <div className="answer-options" aria-label="Possible meanings">
            {result.options.map((q) => <button type="button" className="chip" key={q} disabled={busy} onClick={() => onAsk(q, null)}>{q}</button>)}
          </div>
        )}
        {declined && <div className="scope-note"><p><b>What this covers:</b> {SCOPE}</p><p><b>Not covered:</b> {NOT_COVERED}</p></div>}
        {result.table && result.table.rows.length > 1 && <AnswerTable table={result.table} />}
        {result.checks && result.provider !== 'extractive' && result.provider !== 'calculated' && (result.checks.grounded
          ? result.checks.numbers > 0 && <p className="check-line good">All {result.checks.numbers} numbers in the answer appear in the sources.</p>
          : checkNote(result.checks) && <p className="check-line warn" role="note">{checkNote(result.checks)}</p>)}
        {result.model_error ? <p className="check-line">The language model did not answer, so this answer was made without it.</p>
          : result.provider === 'extractive' && <p className="check-line">No language model is connected, so the answer quotes its sources.</p>}
      </article>

      <div className="answer-actions">
        {result.sources.length > 0 && (
          <button type="button" className={`action-pill ${panel === 'sources' ? 'on' : ''}`} aria-expanded={panel === 'sources'} onClick={() => toggle('sources')}>
            <span className="source-stack" aria-hidden="true">{result.sources.slice(0, 3).map((s) => <i key={s.ref}>{s.ref}</i>)}</span>
            {result.sources.length} {result.sources.length === 1 ? 'source' : 'sources'}
          </button>
        )}
        {hasReading && <button type="button" className={`action-pill ${panel === 'reading' ? 'on' : ''}`} aria-expanded={panel === 'reading'} onClick={() => toggle('reading')}>How it was read</button>}
        <button type="button" className="icon-button small action-icon" aria-label="Copy the answer" title={copied ? 'Copied' : 'Copy'} onClick={() => void copy()}><CopyIcon /></button>
        {copied && <small className="action-note" role="status">Copied</small>}
        {result.ask_id && <AnswerFeedback key={result.ask_id} askId={result.ask_id} />}
      </div>

      {panel === 'reading' && (
        <div className="answer-panel reading">
          <p className="reader-line">{editable ? readerLine(result) : result.reader === 'llm' ? `Read by ${result.reader_model || 'a language model'}` : readerLine(result)}</p>
          {result.reader_note && <p className="reader-line warn">{result.reader_note}</p>}
          {editable && result.query && <QueryEditor query={result.query} busy={busy} onRun={onRecalculate} />}
          {result.plan.length > 0 && (editable ? <details className="plan-details"><summary>What was calculated</summary><ol>{result.plan.map((step) => <li key={step}>{step}</li>)}</ol></details> : <ol>{result.plan.map((step) => <li key={step}>{step}</li>)}</ol>)}
        </div>
      )}

      {panel === 'sources' && (
        <section className="answer-panel evidence" aria-label="Sources">
          <div className="evidence-grid">{result.sources.map((s) => <EvidenceCard key={s.ref} source={s} lit={lit === s.ref} />)}</div>
        </section>
      )}

      {latest && (result.follow_ups?.length || result.provider === 'calculated') && (
        <div className="follow-ups" aria-label="Ask next">
          {(result.follow_ups?.length ? result.follow_ups : FOLLOW_UPS).map((q) => <button type="button" className="follow-up" key={q} disabled={busy} onClick={() => onAsk(q)}><span aria-hidden="true">↳</span>{q}</button>)}
        </div>
      )}
    </div>
  );
}
