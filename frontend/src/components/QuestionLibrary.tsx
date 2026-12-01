import { useEffect, useMemo, useState } from 'react';
import { useApi } from '../useApi';
import { CloseIcon } from './Icons';

export type LibraryQuestion = { id: number; text: string; split: string; group: string; check: string };
type LibrarySet = { key: string; title: string; questions: LibraryQuestion[] };
type Library = { season: string; examples: { group: string; questions: string[] }[]; sets: LibrarySet[] };
/** What happened when a test question was last asked: ok null for questions without a key ("judge"). */
export type LibraryResult = { ok: boolean | null; at: string };
export type Pick = { text: string; test?: { set: string; id: number; check: string } };

const SHORT: Record<string, string> = { retrieval: 'Retrieval', facts: 'Factual', external: 'Written by others' };
const CHECK: Record<string, string> = { num: 'a number', lead: 'who leads', names: 'names', text: 'a text', decline: 'should decline', judge: 'judge it yourself' };
type Filter = 'all' | 'new' | 'failed' | 'passed';

/**
 * Every premade question, at any point of a chat: examples, and the three used test sets one by one, each answered
 * as the evaluation answers it and graded against its key (the keys stay on the server). The fourth test set is
 * frozen until the final run and is not listed.
 */
export function QuestionLibrary({ open, onClose, onPick, busy, results, testMode, setTestMode }: {
  open: boolean; onClose: () => void; onPick: (pick: Pick) => void; busy: boolean;
  results: Record<string, LibraryResult>; testMode: boolean; setTestMode: (v: boolean) => void;
}) {
  const { data, error } = useApi<Library>(open ? '/ask/library' : null);
  const [tab, setTab] = useState('examples');
  const [filter, setFilter] = useState<Filter>('all');
  const [split, setSplit] = useState('any');
  const [search, setSearch] = useState('');
  useEffect(() => {
    if (!open) return;
    const close = (e: KeyboardEvent) => { if (e.key === 'Escape') onClose(); };
    document.addEventListener('keydown', close);
    return () => document.removeEventListener('keydown', close);
  }, [open, onClose]);
  const set = data?.sets.find((s) => s.key === tab);
  const key = (id: number) => `${tab}:${id}`;
  const listed = useMemo(() => {
    if (!set) return [];
    const words = search.trim().toLowerCase();
    return set.questions.filter((q) => {
      const r = results[`${set.key}:${q.id}`];
      if (split !== 'any' && q.split !== split) return false;
      if (filter === 'new' && r) return false;
      if (filter === 'failed' && r?.ok !== false) return false;
      if (filter === 'passed' && r?.ok !== true) return false;
      return !words || q.text.toLowerCase().includes(words) || q.group.toLowerCase().includes(words);
    });
  }, [set, results, filter, split, search]);
  if (!open) return null;
  const tally = (s: LibrarySet) => {
    const asked = s.questions.filter((q) => results[`${s.key}:${q.id}`]);
    return { asked: asked.length, passed: asked.filter((q) => results[`${s.key}:${q.id}`].ok === true).length, failed: asked.filter((q) => results[`${s.key}:${q.id}`].ok === false).length };
  };
  const pick = (q: LibraryQuestion) => onPick({ text: q.text, test: set ? { set: set.key, id: q.id, check: q.check } : undefined });
  const next = set?.questions.find((q) => !results[key(q.id)] && (split === 'any' || q.split === split));
  return (
    <div className="library-layer" role="dialog" aria-modal="true" aria-label="Question library" onMouseDown={(e) => { if (e.target === e.currentTarget) onClose(); }}>
      <aside className="library">
        <header className="library-head">
          <div><h2>Question library</h2><p>Pick any question, at any point of the chat.</p></div>
          <button type="button" className="icon-button" aria-label="Close the library" onClick={onClose}><CloseIcon /></button>
        </header>
        <div className="library-tabs" role="tablist">
          <button type="button" role="tab" aria-selected={tab === 'examples'} onClick={() => setTab('examples')}>Examples</button>
          {data?.sets.map((s) => { const t = tally(s); return (
            <button type="button" role="tab" key={s.key} aria-selected={tab === s.key} onClick={() => { setTab(s.key); setFilter('all'); }}>
              {SHORT[s.key] ?? s.key}<small>{t.asked ? `${t.passed}/${t.asked} right` : `${s.questions.length}`}</small>
            </button>
          ); })}
        </div>
        {error && <p className="status error">{error}</p>}
        {!data && !error && <span className="skeleton" style={{ height: '20rem' }} />}
        {data && tab === 'examples' && (
          <div className="library-body">
            {data.examples.map((g) => (
              <div className="library-group" key={g.group}><h3>{g.group}</h3>
                {g.questions.map((q) => <button type="button" key={q} className="library-item" disabled={busy} onClick={() => onPick({ text: q })}><span>{q}</span></button>)}
              </div>
            ))}
          </div>
        )}
        {data && set && (() => { const t = tally(set); return (
          <div className="library-body">
            <p className="library-note">{set.title}. {set.questions.length} questions about the {data.season} regular season, already used once, so they are development data now. The fourth test set stays frozen for the final run and is not listed.</p>
            <label className="library-mode">
              <input type="checkbox" checked={testMode} onChange={(e) => setTestMode(e.target.checked)} />
              <span><b>Answer as in the evaluation and grade it</b><small>{data.season} regular season only, the single-season reader, no earlier questions, not logged. Off: asked on the live site like any question, without a grade.</small></span>
            </label>
            <div className="library-tally">
              <span><b>{t.asked}</b> of {set.questions.length} asked</span><span className="up"><b>{t.passed}</b> match the key</span><span className="down"><b>{t.failed}</b> do not</span>
              {next && <button type="button" className="ghost-button accent" disabled={busy} onClick={() => pick(next)}>Ask the next one</button>}
            </div>
            <div className="library-filters">
              <input className="control-input" type="search" placeholder="Search the questions" aria-label="Search the questions" value={search} onChange={(e) => setSearch(e.target.value)} />
              <select className="control-input" aria-label="Show" value={filter} onChange={(e) => setFilter(e.target.value as Filter)}><option value="all">All</option><option value="new">Not asked yet</option><option value="failed">Wrong</option><option value="passed">Right</option></select>
              {set.questions.some((q) => q.split === 'dev') && <select className="control-input" aria-label="Split" value={split} onChange={(e) => setSplit(e.target.value)}><option value="any">Dev and test</option><option value="dev">Dev only</option><option value="test">Test only</option></select>}
            </div>
            <ol className="library-list">
              {listed.map((q) => { const r = results[key(q.id)]; return (
                <li key={q.id}>
                  <button type="button" className={`library-item ${r ? (r.ok === true ? 'passed' : r.ok === false ? 'failed' : 'judged') : ''}`} disabled={busy} onClick={() => pick(q)}>
                    <i className="library-mark" aria-label={r ? (r.ok === true ? 'Matched the key' : r.ok === false ? 'Did not match the key' : 'Asked, no key') : 'Not asked yet'}>{r ? (r.ok === true ? '✓' : r.ok === false ? '✗' : '•') : q.id}</i>
                    <span>{q.text}<small>{q.split} · {q.group.replace(/_/g, ' ')} · {CHECK[q.check] ?? q.check}</small></span>
                  </button>
                </li>
              ); })}
              {!listed.length && <li className="status">No question matches.</li>}
            </ol>
          </div>
        ); })()}
      </aside>
    </div>
  );
}
