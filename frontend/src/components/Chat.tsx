import { useCallback, useEffect, useLayoutEffect, useRef, useState } from 'react';
import type { FormEvent } from 'react';
import { useApp } from '../AppContext';
import { send } from '../useApi';
import { usePersisted } from '../usePersisted';
import { loadStored, saveStored } from '../utils';
import { keepsQuestions, randomId, setKeepsQuestions, visitorId } from '../visitor';
import { AskAnswer, NOT_COVERED, RichText, SCOPE } from './AskAnswer';
import type { Answer } from './AskAnswer';
import { BookIcon, CloseIcon, PencilIcon, SendIcon, StopIcon } from './Icons';
import type { StatQuery } from './QueryEditor';
import { QuestionLibrary } from './QuestionLibrary';
import type { LibraryResult, Pick } from './QuestionLibrary';

/** One thing the system did while answering (POST /ask/stream), shown as its thinking. */
type Step = { text: string; detail: string[] };
type Grade = { check: string; expected: string[]; ok: boolean | null; note: string };
type Turn = {
  question: string; answer: Answer | null; error?: string;
  steps: Step[]; draft: string; live: boolean; started: number; thought?: number;
  test?: { set: string; id: number }; grade?: Grade | null;
};
type ChatItem = { id: string; title: string; updated_at: string; turns: number };
type StreamEvent = { type: 'step'; text: string; detail: string[] } | { type: 'text'; text: string } | { type: 'reset' } | { type: 'done'; result: Answer & { thinking?: Step[] } } | { type: 'error'; message: string };

const RESULTS_KEY = 'scout-library-results';
/** One example of each kind of question; all of them are answered by the live site (evaluation/live_questions.py and the library). */
const STARTERS: [string, string][] = [
  ['Players', 'Who scored the most points in the fourth quarter this season?'],
  ['Head to head', 'Who is better, Jokic or Embiid?'],
  ['Single plays', 'What was the longest made shot of 2024-25?'],
  ['Streaks', 'How many games in a row did Nikola Jokic have a double-double?'],
  ['Playoffs', 'Who scored the most points in the 2025 playoffs?'],
  ['Team building', 'Who should the Lakers sign?'],
];
const when = (iso: string) => new Date(iso).toLocaleDateString(undefined, { day: 'numeric', month: 'short' });
/** Conversations under Today, Last 7 days and Earlier, newest first as the server sends them. */
function byAge(chats: ChatItem[]): [string, ChatItem[]][] {
  const day = new Date(); day.setHours(0, 0, 0, 0);
  const week = day.getTime() - 6 * 86400000;
  const groups: [string, ChatItem[]][] = [['Today', []], ['Last 7 days', []], ['Earlier', []]];
  for (const c of chats) { const t = new Date(c.updated_at).getTime(); groups[t >= day.getTime() ? 0 : t >= week ? 1 : 2][1].push(c); }
  return groups.filter(([, list]) => list.length);
}

/** POST /ask/stream, read as server-sent events. */
async function streamAsk(body: Record<string, unknown>, onEvent: (e: StreamEvent) => void, signal: AbortSignal) {
  const response = await fetch('/api/ask/stream', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body), signal });
  if (!response.ok || !response.body) {
    const detail = ((await response.json().catch(() => null)) as { detail?: unknown } | null)?.detail;
    throw new Error(typeof detail === 'string' ? detail : 'The question could not be answered.');
  }
  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = '';
  for (;;) {
    const { value, done } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    let cut;
    while ((cut = buffer.indexOf('\n\n')) >= 0) {
      const block = buffer.slice(0, cut);
      buffer = buffer.slice(cut + 2);
      const data = block.split('\n').filter((l) => l.startsWith('data: ')).map((l) => l.slice(6)).join('');
      if (data) onEvent(JSON.parse(data) as StreamEvent);
    }
  }
}

/** Text that appears letter by letter as it arrives, catching up when far behind; shown at once when not animated. */
function useTypewriter(target: string, animate: boolean): string {
  const [count, setCount] = useState(animate ? 0 : target.length);
  const goal = useRef(target.length);
  goal.current = target.length;
  useEffect(() => { if (!animate) setCount(target.length); else setCount((c) => Math.min(c, target.length)); }, [animate, target.length]);
  useEffect(() => {
    if (!animate) return;
    let frame = 0;
    const tick = () => {
      setCount((c) => (c >= goal.current ? c : Math.min(goal.current, c + Math.max(1, Math.round((goal.current - c) / 45)))));
      frame = requestAnimationFrame(tick);
    };
    frame = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(frame);
  }, [animate]);
  return target.slice(0, count);
}

/** The steps the system took, open while it works and folded once the answer is written. */
function Thinking({ turn }: { turn: Turn }) {
  const working = turn.live && !turn.answer && !turn.draft;
  const [open, setOpen] = useState<boolean | null>(null);
  if (!turn.steps.length && !working) return null;
  const shown = open ?? working;
  const seconds = turn.thought != null ? (turn.thought / 1000).toFixed(1) : null;
  return (
    <div className={`thinking ${working ? 'working' : ''}`}>
      <button type="button" className="thinking-head" aria-expanded={shown} onClick={() => setOpen(!shown)}>
        {working ? <i className="thinking-pulse" aria-hidden="true" /> : <i className="thinking-done" aria-hidden="true" />}
        <span>{working ? (turn.steps[turn.steps.length - 1]?.text ?? 'Thinking') : seconds ? `Thought for ${seconds} s` : 'How it was answered'}</span>
        <small>{turn.steps.length} {turn.steps.length === 1 ? 'step' : 'steps'}</small>
        <i className={`caret ${shown ? 'up' : ''}`} aria-hidden="true" />
      </button>
      {shown && (
        <ol className="thinking-steps">
          {turn.steps.map((s, i) => (
            <li key={i} className={working && i === turn.steps.length - 1 ? 'now' : undefined}>
              <span>{s.text}</span>
              {s.detail.length > 0 && <ul>{s.detail.map((d) => <li key={d}>{d}</li>)}</ul>}
            </li>
          ))}
        </ol>
      )}
    </div>
  );
}

function GradeLine({ grade }: { grade: Grade }) {
  const tone = grade.ok === true ? 'good' : grade.ok === false ? 'bad' : '';
  return (
    <p className={`grade-line ${tone}`} role="status">
      <b>{grade.ok === true ? '✓ Matches the answer key' : grade.ok === false ? '✗ Does not match the answer key' : 'No answer key'}</b>
      <span>{grade.note}</span>
    </p>
  );
}

/** One question (the person's bubble on the right) and the assistant's reply under the ball avatar. */
function TurnView({ turn, latest, busy, onAsk, onRecalculate }: { turn: Turn; latest: boolean; busy: boolean; onAsk: (q: string, previous?: string | null) => void; onRecalculate: (q: StatQuery) => void }) {
  const target = turn.answer ? turn.answer.answer : turn.draft;
  const shown = useTypewriter(target, turn.live);
  const typing = turn.live && (!turn.answer || shown.length < target.length);
  return (
    <div className="chat-turn">
      <p className="chat-question"><span>{turn.question}</span>{turn.test && <small className="kind-tag">test {turn.test.set} #{turn.test.id}</small>}</p>
      <div className={`bot-msg ${turn.live && !turn.answer && !turn.error ? 'busy' : ''}`}>
        <span className="bot-avatar" aria-hidden="true"><i className="brand-ball" /></span>
        <div className="bot-body">
          <Thinking turn={turn} />
          {turn.error && <p className="status error" role="alert">{turn.error}</p>}
          {typing && !turn.error && shown && (
            <div className="answer-streaming" aria-live="polite"><RichText text={shown} caret /></div>
          )}
          {turn.answer && !typing && <>
            <AskAnswer result={turn.answer} question={turn.question} busy={busy} latest={latest} onAsk={onAsk} onRecalculate={onRecalculate} />
            {turn.grade && <GradeLine grade={turn.grade} />}
            {turn.test && turn.grade === undefined && <p className="grade-line">Checking against the answer key…</p>}
          </>}
        </div>
      </div>
    </div>
  );
}

/** The Scout chat: conversations kept on the server; every visit opens a new one, earlier ones stay on the left. */
export function Chat() {
  const { user } = useApp();
  const [chats, setChats] = useState<ChatItem[]>([]);
  const [active, setActive] = useState<string | null>(null);
  const [turns, setTurns] = useState<Turn[]>([]);
  const [question, setQuestion] = useState('');
  const [busy, setBusy] = useState(false);
  const [keep, setKeep] = useState(keepsQuestions);
  const [library, setLibrary] = useState(false);
  // The list is open beside the chat; on a phone it sits above it, so it starts folded there.
  const [historyOpen, setHistoryOpen] = useState(() => typeof window === 'undefined' || !window.matchMedia('(max-width: 900px)').matches);
  const [testMode, setTestMode] = usePersisted('scout-test-mode', true);
  const [results, setResults] = useState<Record<string, LibraryResult>>(() => loadStored<Record<string, LibraryResult>>(RESULTS_KEY, {}));
  const fresh = useRef(new Set<string>()); // started here and not stored yet: nothing to fetch
  const stop = useRef<AbortController | null>(null);
  const input = useRef<HTMLTextAreaElement>(null);
  const end = useRef<HTMLDivElement>(null);
  const owner = `visitor=${visitorId()}`;

  const refresh = useCallback(async () => {
    try { setChats(await send<ChatItem[]>('GET', `/chats?${owner}`)); } catch { /* the list is a convenience */ }
  }, [owner, user?.id]); // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => { void refresh(); }, [refresh]);
  useEffect(() => { saveStored(RESULTS_KEY, results); }, [results]);
  useEffect(() => {
    if (!active) { setTurns([]); return; }
    if (fresh.current.has(active)) return;
    let cancelled = false;
    send<{ question: string; answer: Answer & { thinking?: Step[] } }[]>('GET', `/chats/${active}?${owner}`)
      .then((found) => { if (!cancelled) setTurns(found.map((t) => ({ question: t.question, answer: t.answer, steps: t.answer.thinking ?? [], draft: '', live: false, started: 0 }))); })
      .catch(() => { if (!cancelled) { setActive(null); setTurns([]); } });
    return () => { cancelled = true; };
  }, [active, owner]);
  useLayoutEffect(() => { const el = input.current; if (el) { el.style.height = 'auto'; el.style.height = `${el.scrollHeight}px`; } }, [question]);
  useEffect(() => { end.current?.scrollIntoView({ block: 'end', behavior: 'smooth' }); }, [turns.length]);

  const update = (patch: (t: Turn) => Partial<Turn>) => setTurns((all) => all.map((t, i) => (i === all.length - 1 ? { ...t, ...patch(t) } : t)));

  const grade = async (test: Pick['test'], answer: Answer) => {
    if (!test) return;
    try {
      const g = await send<Grade>('POST', '/ask/library/grade', { set: test.set, id: test.id, answer: answer.answer, provider: answer.provider });
      update(() => ({ grade: g }));
      setResults((all) => ({ ...all, [`${test.set}:${test.id}`]: { ok: g.ok, at: new Date().toISOString() } }));
    } catch { update(() => ({ grade: null })); }
  };

  const post = async (text: string, body: Record<string, unknown>, test?: Pick['test']) => {
    const id = active ?? randomId();
    if (!active) { fresh.current.add(id); setActive(id); }
    const started = performance.now();
    setTurns((all) => [...all, { question: text, answer: null, steps: [], draft: '', live: true, started, test: test ? { set: test.set, id: test.id } : undefined }]);
    setBusy(true);
    const controller = new AbortController();
    stop.current = controller;
    const outcome: { result: Answer | null } = { result: null };
    try {
      await streamAsk({ question: text, season: null, limit: 6, log: keep && !test, visitor: visitorId(), chat_id: id, ...body }, (e) => {
        if (e.type === 'step') update((t) => ({ steps: [...t.steps, { text: e.text, detail: e.detail }] }));
        else if (e.type === 'text') update((t) => ({ draft: t.draft + e.text, thought: t.thought ?? performance.now() - t.started }));
        else if (e.type === 'reset') update(() => ({ draft: '' }));
        else if (e.type === 'error') update(() => ({ error: e.message }));
        else if (e.type === 'done') { outcome.result = e.result; update((t) => ({ answer: e.result, thought: t.thought ?? performance.now() - t.started })); }
      }, controller.signal);
      if (!outcome.result) update((t) => (t.error ? {} : { error: 'The answer was cut off. Try again.' }));
      window.setTimeout(() => void refresh(), 900); // the turn is kept after the answer is sent
    } catch (err) {
      const stopped = err instanceof DOMException && err.name === 'AbortError';
      update(() => ({ error: stopped ? 'Stopped.' : err instanceof Error ? err.message : 'The question could not be answered.' }));
    } finally {
      setBusy(false);
      stop.current = null;
    }
    if (outcome.result && test && body.test_mode) void grade(test, outcome.result);
  };
  const last = [...turns].reverse().find((t) => t.answer && !t.test)?.answer;
  const ask = (q: string, previous: string | null = last?.understood || null) => {
    const text = q.trim();
    if (text.length < 3 || busy) return;
    setQuestion('');
    void post(text, { previous });
  };
  const pick = (p: Pick) => {
    if (busy) return;
    setLibrary(false);
    if (p.test && testMode) void post(p.text, { test_mode: true, previous: null }, p.test);
    else ask(p.text, null);
  };
  const recalculate = (query: StatQuery) => {
    const asked = turns[turns.length - 1]?.question;
    if (asked && !busy) void post(asked, { query });
  };
  const startNew = () => { setActive(null); setTurns([]); setQuestion(''); input.current?.focus(); };
  const remove = async (id: string) => {
    if (!window.confirm('Delete this conversation?')) return;
    try { await send('DELETE', `/chats/${id}?${owner}`); } catch { /* already gone */ }
    if (id === active) startNew();
    void refresh();
  };

  /** A question sent from another page is asked once, in a new conversation. */
  const [pending, setPending] = usePersisted('ask-pending', '');
  const sent = useRef(false);
  useEffect(() => { if (pending && !sent.current) { sent.current = true; setPending(''); setActive(null); window.setTimeout(() => ask(pending, null), 0); } }, []); // eslint-disable-line react-hooks/exhaustive-deps

  const composer = (
    <form className="composer" onSubmit={(e: FormEvent) => { e.preventDefault(); ask(question); }}>
      <textarea ref={input} className="ask-input" aria-label="Your question" rows={1} maxLength={1000} value={question} onChange={(e) => setQuestion(e.target.value)}
        onKeyDown={(e) => { if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); ask(question); } }}
        placeholder={turns.length ? 'Ask a follow-up: “and at home?”, “what about Jokić?”' : 'Ask about a player, a team, a quarter, a matchup, or who is better'} />
      <div className="composer-tools">
        <button type="button" className="composer-chip" title="Examples and every test question" onClick={() => setLibrary(true)}><BookIcon /><span>Question library</span></button>
        <small className="composer-hint">Enter to send · Shift + Enter for a new line</small>
        {busy
          ? <button type="button" className="send-button stop" aria-label="Stop answering" title="Stop" onClick={() => stop.current?.abort()}><StopIcon /></button>
          : <button type="submit" className="send-button" aria-label="Ask" title="Ask" disabled={question.trim().length < 3}><SendIcon /></button>}
      </div>
    </form>
  );

  return (
    <div className="chat-layout">
      <aside className="chat-list" aria-label="Your conversations">
        <button type="button" className="new-chat" onClick={startNew}><PencilIcon /><span>New chat</span></button>
        {chats.length > 0 ? (
          <details className="chat-history" open={historyOpen} onToggle={(e) => setHistoryOpen((e.target as HTMLDetailsElement).open)}>
            <summary>Your conversations <small>{chats.length}</small></summary>
            {byAge(chats).map(([label, list]) => (
              <div key={label} className="chat-group">
                <h3 className="chat-list-head">{label}</h3>
                <ul>{list.map((c) => (
                  <li key={c.id} className={c.id === active ? 'active' : ''}>
                    <button type="button" className="chat-open" aria-current={c.id === active ? 'true' : undefined} onClick={() => { fresh.current.delete(c.id); setActive(c.id); }}>
                      <b>{c.title || 'Untitled'}</b><small>{when(c.updated_at)} · {c.turns} {c.turns === 1 ? 'question' : 'questions'}</small>
                    </button>
                    <button type="button" className="icon-button small" aria-label={`Delete “${c.title}”`} onClick={() => void remove(c.id)}><CloseIcon /></button>
                  </li>
                ))}</ul>
              </div>
            ))}
          </details>
        ) : <p className="chat-empty">Your conversations appear here and stay after a refresh.</p>}
      </aside>
      <section className={`panel chat-main ${turns.length === 0 ? 'empty' : ''}`}>
        {turns.length === 0 ? (
          <div className="chat-welcome">
            <span className="bot-avatar big" aria-hidden="true"><i className="brand-ball" /></span>
            <h2>What do you want to know?</h2>
            <p>Name a season in the question (“last season”, “2023-24”, “in the playoffs”). Without one, records and rankings look across every season held; “this season” keeps it to the current one.</p>
            {composer}
            <div className="starter-grid">{STARTERS.map(([kind, q]) => <button type="button" key={q} disabled={busy} onClick={() => ask(q, null)}><small>{kind}</small><span>{q}</span></button>)}</div>
            <details className="scope-details">
              <summary>What the data covers</summary>
              <div className="scope-note"><p><b>What this covers:</b> {SCOPE}</p><p><b>Not covered:</b> {NOT_COVERED}</p></div>
            </details>
          </div>
        ) : (
          <>
            <div className="chat-thread">
              {turns.map((t, i) => <TurnView key={`${active}-${i}`} turn={t} latest={i === turns.length - 1} busy={busy} onAsk={(q, previous) => ask(q, previous)} onRecalculate={recalculate} />)}
              <div ref={end} />
            </div>
            <div className="composer-dock">{composer}</div>
          </>
        )}
        <p className="keep-note">
          Conversations are kept for you{user ? ' in your account' : ' in this browser'}; delete any of them from your conversations.{' '}
          {keep ? 'Questions are also kept, without your name, to test how well the system understands people (never the test questions).' : 'Your questions are not kept for testing.'}{' '}
          <button type="button" className="text-button" onClick={() => { setKeep(!keep); setKeepsQuestions(!keep); }}>{keep ? 'Don’t keep them for testing' : 'Keep them again'}</button>
        </p>
      </section>
      <QuestionLibrary open={library} onClose={() => setLibrary(false)} onPick={pick} busy={busy} results={results} testMode={testMode} setTestMode={setTestMode} />
    </div>
  );
}
