import { useState } from 'react';
import type { FormEvent } from 'react';
import { useApp } from '../AppContext';
import { withScope } from '../season';
import { POSITIONS } from '../stats';
import { teamVars } from '../teamColors';
import type { AspectInfo, AspectMatch, PlayerDirectoryRow, SeasonWeight, SimilarPlayerResult, TraitGap } from '../types';
import { useApi } from '../useApi';
import { usePersisted } from '../usePersisted';
import { Avatar } from './Avatar';
import { Segmented } from './Common';
import { MatchFeedback } from './Feedback';
import type { Verdict } from './Feedback';
import { CloseIcon, CompareIcon } from './Icons';
import { PlayerPicker } from './PlayerPicker';

type Kind = 'overall' | 'style' | 'production' | 'custom';
type Span = 'seasons' | 'season';
/** One search as it was run, so the results keep their meaning when the form is changed afterwards. */
type Search = { ref: number; kind: Kind; span: Span; focus: string[]; list: SimilarPlayerResult[] };

const MODES: { kind: Kind; title: string; note: string }[] = [
  { kind: 'overall', title: 'Overall', note: '42 numbers; which count most was learned from the data' },
  { kind: 'style', title: 'Playing style', note: 'How he plays, not how much: shots, passing, rebounding, defense' },
  { kind: 'production', title: 'Box-score averages', note: 'Twelve averages measured against the league' },
  { kind: 'custom', title: 'Choose what must match', note: 'Any mix, including size, matchup defense, clutch and consistency' },
];
const DEFAULT_FOCUS = ['shot_selection', 'playmaking', 'size', 'matchups'];
const SCORE_NOTE: Record<Kind, string> = {
  overall: 'The score is the learned distance over all 42 numbers; a typical pair of players scores about 10%.',
  style: 'The score is the learned distance over how they play only; a typical pair of players scores about 10%.',
  production: 'The score compares twelve averages measured against the league.',
  custom: 'The score is the average closeness over what you chose, each counting the same: 100% means the same numbers. It runs higher than the learned scores, since matching a few areas is easier than matching all 42 numbers.',
};

async function post<T>(path: string, body: unknown): Promise<T> {
  const response = await fetch(`/api${withScope(path)}`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
  if (!response.ok) {
    const detail = ((await response.json().catch(() => null)) as { detail?: unknown } | null)?.detail;
    throw new Error(typeof detail === 'string' ? detail : 'The request failed. Check the values and try again.');
  }
  return (await response.json()) as T;
}

/** A number as people read it: heights in feet and inches, signed numbers with their sign. */
function shown(v: number | null, unit: string): string {
  if (v == null) return '–';
  if (unit === 'in') { const feet = Math.floor(v / 12); const inches = v - feet * 12; return `${feet}′${Number.isInteger(v) ? inches : inches.toFixed(1)}″`; }
  if (unit === 'lb') return `${Math.round(v)} lb`;
  if (unit === '%') return `${v.toFixed(1)}%`;
  if (unit === '+') return `${v > 0 ? '+' : v < 0 ? '−' : ''}${Math.abs(v).toFixed(1)}`;
  return v.toFixed(1);
}
const gapValue = (v: number, percent: boolean) => `${v.toFixed(1)}${percent ? '%' : ''}`;
/** "Brunson" for Jalen Brunson; "Jackson Jr." keeps the suffix with the name. */
const lastName = (p: PlayerDirectoryRow) => { const parts = p.full_name.split(' '); return /^(Jr\.?|Sr\.?|I{2,3}|IV)$/.test(parts[parts.length - 1]) && parts.length > 2 ? parts.slice(-2).join(' ') : parts[parts.length - 1]; };
const weights = (list: SeasonWeight[]) => list.map((w) => `${w.season} ${Math.round(w.weight * 100)}%`).join(', ');

type Cover = { key: string; label: string; closeness: number | null; inModel: boolean; note?: string };

/** Every area the two players were checked on: the learned model's seven, then what the model does not see. */
function coverage(r: SimilarPlayerResult, catalogue: AspectInfo[]): Cover[] {
  const keyOf = (label: string) => catalogue.find((a) => a.label === label)?.key ?? label;
  const model = r.areas.map((a) => ({ key: keyOf(a.label), label: a.label, closeness: a.closeness, inModel: true, note: catalogue.find((c) => c.label === a.label)?.note }));
  const extra = (r.aspects ?? []).map((a) => ({ key: a.key, label: a.label, closeness: a.closeness, inModel: false, note: a.note }));
  return [...model, ...extra];
}

/** The two closest areas and, when one is far apart, the farthest. */
function headline(r: SimilarPlayerResult, catalogue: AspectInfo[]): { close: string[]; far: string | null } {
  const all = coverage(r, catalogue).filter((c) => c.closeness != null).sort((a, b) => (b.closeness ?? 0) - (a.closeness ?? 0));
  const last = all[all.length - 1];
  return { close: all.slice(0, 2).map((c) => c.label), far: last && (last.closeness ?? 1) < 0.45 ? last.label : null };
}

function CoverageGrid({ items, focus }: { items: Cover[]; focus: string[] | null }) {
  const group = (inModel: boolean, title: string, note: string) => {
    const list = items.filter((c) => c.inModel === inModel);
    return list.length > 0 && (
      <div className="cover-group">
        <h4>{title}<small>{note}</small></h4>
        <div className="cover-grid">
          {list.map((c) => (
            <div key={c.key} className={`cover-tile ${c.closeness == null ? 'none' : c.closeness >= 0.7 ? 'high' : c.closeness < 0.45 ? 'low' : ''} ${focus?.includes(c.key) ? 'matched' : ''}`} title={c.note}>
              <span>{c.label}{focus?.includes(c.key) && <i className="cover-mark">matched on</i>}</span>
              <b>{c.closeness == null ? 'not measured' : `${Math.round(c.closeness * 100)}%`}</b>
              <i className="cover-bar" aria-hidden="true"><em style={{ width: `${Math.max(3, (c.closeness ?? 0) * 100)}%` }} /></i>
            </div>
          ))}
        </div>
      </div>
    );
  };
  return (
    <section className="cover" aria-label="How close they are on everything measured">
      {group(true, 'In the learned model', 'what the similarity model compares')}
      {group(false, 'Beyond the model', 'measured this season, not part of the learned score')}
    </section>
  );
}

function GapRows({ rows, low }: { rows: TraitGap[]; low?: boolean }) {
  return <>{rows.map((t) => <tr key={t.label}><th scope="row">{t.label}</th><td>{gapValue(t.own, t.percent)}</td><td>{gapValue(t.other, t.percent)}</td><td><i className={low ? 'low' : undefined}><em style={{ width: `${Math.max(4, t.closeness * 100)}%` }} /></i></td></tr>)}</>;
}

/** The aspects the learned model does not see, one card each: how close, and the two players' numbers. */
function AspectCards({ aspects, me, other }: { aspects: AspectMatch[]; me: string; other: string }) {
  return (
    <div className="aspect-cards">
      {aspects.map((a) => (
        <article key={a.key} className={`aspect-card ${a.closeness == null ? 'none' : a.closeness < 0.45 ? 'low' : a.closeness >= 0.7 ? 'high' : ''}`}>
          <header><b>{a.label}</b><strong>{a.closeness == null ? 'not measured' : `${Math.round(a.closeness * 100)}%`}</strong></header>
          <small>{a.note}</small>
          <table>
            <thead><tr><th scope="col"><span className="visually-hidden">Number</span></th><th scope="col">{me}</th><th scope="col">{other}</th></tr></thead>
            <tbody>{a.numbers.map((n) => <tr key={n.label}><th scope="row">{n.label}</th><td>{shown(n.own, n.unit)}</td><td>{shown(n.other, n.unit)}</td></tr>)}</tbody>
          </table>
        </article>
      ))}
    </div>
  );
}

function Why({ me, other, result, search, rank, catalogue, votes, onVote }: {
  me: PlayerDirectoryRow; other: PlayerDirectoryRow; result: SimilarPlayerResult; search: Search; rank: number; catalogue: AspectInfo[];
  votes: Record<string, Verdict>; onVote: (key: string, v: Verdict) => void;
}) {
  const { compareIds, setCompareIds, go, open } = useApp();
  const compare = () => { setCompareIds([me.player_id, other.player_id, ...compareIds.filter((c) => c !== me.player_id && c !== other.player_id)].slice(0, 2)); go('compare'); };
  const roles = result.role && result.own_role;
  return (
    <div className="why scout-why" style={teamVars(other.club_team_id)}>
      <div className="why-head">
        <div className="why-title">
          <Avatar key={other.nba_player_id} name={other.full_name} nbaPlayerId={other.nba_player_id} className="player-thumb" />
          <div><h3>Why {other.full_name}?</h3><small>{[other.club, other.position, result.age != null && `age ${result.age}`].filter(Boolean).join(' · ')}</small></div>
        </div>
        <div className="why-buttons">
          <button type="button" className="ghost-button" onClick={compare}><CompareIcon />Full comparison</button>
          <button type="button" className="text-button" onClick={() => open(other.player_id)}>Profile</button>
        </div>
      </div>
      <p className="why-score"><b>{Math.round(result.similarity * 100)}%</b><span>{search.kind === 'custom' ? 'match on what you chose' : MODES.find((m) => m.kind === search.kind)?.title.toLowerCase() + ' match'}</span>
        {roles && <span className="why-roles">{result.role === result.own_role ? <>Both play as <em>{result.role}</em></> : <>{lastName(me)}: <em>{result.own_role}</em> · {lastName(other)}: <em>{result.role}</em></>}</span>}
      </p>
      <CoverageGrid items={coverage(result, catalogue)} focus={search.kind === 'custom' ? search.focus : null} />
      {result.alike.length > 0 && (
        <div className="why-block">
          <h4>The model’s numbers</h4>
          <table className="why-table">
            <thead><tr><th scope="col">Closest numbers</th><th scope="col">{lastName(me)}</th><th scope="col">{lastName(other)}</th><th scope="col">Match</th></tr></thead>
            <tbody><GapRows rows={result.alike} /></tbody>
            {result.apart.length > 0 && <><thead><tr><th scope="col" colSpan={4}>Where they differ</th></tr></thead><tbody><GapRows rows={result.apart} low /></tbody></>}
          </table>
        </div>
      )}
      {(result.aspects?.length ?? 0) > 0 && (
        <div className="why-block">
          <h4>Beyond the model</h4>
          <AspectCards aspects={result.aspects!} me={lastName(me)} other={lastName(other)} />
        </div>
      )}
      <p className="radar-note">
        {SCORE_NOTE[search.kind]}{' '}
        {search.span === 'seasons' && search.kind !== 'production' && result.seasons?.length ? `${other.full_name} is described by ${weights(result.seasons)}. ` : ''}
        Size, impact, matchup defense, clutch and consistency are not part of the learned model: they are measured from this season so you can check a match on everything the site holds, and searched on only when you choose them.
      </p>
      {search.kind !== 'custom' && <MatchFeedback playerId={me.player_id} otherId={other.player_id} otherName={other.full_name} kind={search.kind} variant="any" rank={rank} similarity={result.similarity} votes={votes} onVote={onVote} />}
    </div>
  );
}

/** Scout's Find similar: choose how players are matched, then see why each match was made, on every area the data covers. */
export function FindSimilar() {
  const { byId } = useApp();
  const catalogue = useApi<AspectInfo[]>('/search/aspects').data ?? [];
  const [ref, setRef] = usePersisted<number | null>('sim-ref', null);
  const [kind, setKind] = usePersisted<Kind>('sim-kind', 'overall');
  const [span, setSpan] = usePersisted<Span>('sim-span', 'seasons');
  const [focus, setFocus] = usePersisted<string[]>('sim-focus', DEFAULT_FOCUS);
  const [minAge, setMinAge] = usePersisted('sim-min', '');
  const [maxAge, setMaxAge] = usePersisted('sim-max', '');
  const [position, setPosition] = usePersisted('sim-position', 'same'); // 'same': players who share a position with him
  const [active, setActive] = usePersisted<'any' | 'true' | 'false'>('sim-active', 'any');
  const [limit, setLimit] = usePersisted<'5' | '10' | '20'>('sim-limit', '10');
  const [search, setSearch] = usePersisted<Search | null>('sim-search', null);
  const [chosen, setChosen] = usePersisted('sim-chosen', 0);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [votes, setVotes] = useState<Record<string, Verdict>>({});
  const player = ref != null ? byId.get(ref) : undefined;
  const badAges = Boolean(minAge && maxAge && Number(minAge) > Number(maxAge));
  const noFocus = kind === 'custom' && focus.length === 0;
  const choose = (id: number | null) => { setRef(id); setSearch(null); setError(null); };
  const toggle = (key: string) => setFocus((all) => (all.includes(key) ? all.filter((k) => k !== key) : [...all, key]));
  const effectiveSpan: Span = kind === 'production' ? 'season' : span;
  const changed = search != null && (search.ref !== ref || search.kind !== kind || (kind !== 'production' && search.span !== span) || (kind === 'custom' && search.focus.join() !== focus.join()));

  const run = async (event?: FormEvent) => {
    event?.preventDefault();
    if (ref == null || busy || badAges || noFocus) return;
    const payload: Record<string, unknown> = { player_id: ref, limit: Number(limit), kind, span: effectiveSpan };
    if (kind === 'custom') payload.focus = focus;
    if (minAge) payload.min_age = Number(minAge);
    if (maxAge) payload.max_age = Number(maxAge);
    if (position === 'same') payload.same_position = true;
    else if (position) payload.position = position;
    if (active !== 'any') payload.is_active = active === 'true';
    setBusy(true); setError(null);
    try {
      const list = await post<SimilarPlayerResult[]>('/search/similar-players', payload);
      setSearch({ ref, kind, span: effectiveSpan, focus: kind === 'custom' ? focus : [], list });
      setChosen(0);
    } catch (err) { setError(err instanceof Error ? err.message : 'The search failed.'); }
    finally { setBusy(false); }
  };

  const list = search?.list ?? [];
  const me = search ? byId.get(search.ref) : undefined;
  const focusResult = list[chosen];
  const focusPlayer = focusResult && byId.get(focusResult.player_id);
  const modelAspects = catalogue.filter((a) => a.in_model);
  const extraAspects = catalogue.filter((a) => !a.in_model);

  return (
    <div className="similar-layout scout-similar">
      <form className="panel search-form sim-form" onSubmit={(e) => void run(e)}>
        <h2>Find players like</h2>
        {player && <div className="ref-player" style={teamVars(player.club_team_id)}><span className="ref-who"><Avatar key={player.nba_player_id} name={player.full_name} nbaPlayerId={player.nba_player_id} className="player-thumb" /><span><b>{player.full_name}</b><small>{[player.club, player.position, player.age != null && `age ${player.age}`].filter(Boolean).join(' · ')}</small></span></span><button type="button" className="icon-button small" aria-label="Clear player" onClick={() => choose(null)}><CloseIcon /></button></div>}
        <PlayerPicker label="Reference player" placeholder={player ? 'Change player' : 'Choose a player'} onPick={choose} />

        <fieldset className="sim-modes">
          <legend>Match on</legend>
          {MODES.map((m) => (
            <label key={m.kind} className={`mode-card ${kind === m.kind ? 'on' : ''}`}>
              <input type="radio" name="sim-kind" value={m.kind} checked={kind === m.kind} onChange={() => setKind(m.kind)} />
              <span><b>{m.title}</b><small>{m.note}</small></span>
            </label>
          ))}
        </fieldset>

        {kind === 'custom' && (
          <div className="focus-picker" role="group" aria-label="What must match">
            {[['From the learned model', modelAspects], ['Beyond the model', extraAspects]].map(([title, items]) => (
              <div key={title as string}>
                <h3>{title as string}</h3>
                <div className="focus-chips">{(items as AspectInfo[]).map((a) => <button type="button" key={a.key} className="chip" aria-pressed={focus.includes(a.key)} title={a.note} onClick={() => toggle(a.key)}>{a.label}</button>)}</div>
              </div>
            ))}
            {noFocus && <p className="status error">Choose at least one area.</p>}
          </div>
        )}

        {kind !== 'production' && <div className="sim-row"><span>Seasons</span><Segmented label="Seasons" value={span} options={[['seasons', 'All, latest most'], ['season', 'This season']]} onChange={setSpan} /></div>}

        <details className="sim-filters" open={Boolean(minAge || maxAge || (position && position !== 'same') || active !== 'any')}>
          <summary>Filters{[minAge || maxAge ? 'age' : '', position === 'same' ? 'same position' : position, active !== 'any' ? (active === 'true' ? 'active' : 'inactive') : ''].filter(Boolean).length ? ` · ${[minAge || maxAge ? `age ${minAge || '…'}–${maxAge || '…'}` : '', position === 'same' ? 'same position' : position, active !== 'any' ? (active === 'true' ? 'active' : 'inactive') : ''].filter(Boolean).join(', ')}` : ''}</summary>
          <div className="grid-2">
            <label>Minimum age<input className="control-input" type="number" min={18} max={50} value={minAge} placeholder="Any" onChange={(e) => setMinAge(e.target.value)} /></label>
            <label>Maximum age<input className="control-input" type="number" min={18} max={50} value={maxAge} placeholder="Any" onChange={(e) => setMaxAge(e.target.value)} /></label>
          </div>
          {badAges && <p className="status error">Minimum age is above maximum age.</p>}
          <div className="grid-2">
            <label>Position<select className="control-input" value={position} onChange={(e) => setPosition(e.target.value)}><option value="same">Same as him</option><option value="">Any</option>{POSITIONS.map((p) => <option key={p}>{p}</option>)}</select></label>
            <label>Status<select className="control-input" value={active} onChange={(e) => setActive(e.target.value as typeof active)}><option value="any">Any</option><option value="true">Active only</option><option value="false">Inactive only</option></select></label>
          </div>
        </details>
        <div className="sim-row"><span>Results</span><Segmented label="Results" value={limit} options={[['5', '5'], ['10', '10'], ['20', '20']]} onChange={setLimit} /></div>
        <button type="submit" className="submit-button" disabled={ref == null || busy || badAges || noFocus}>{busy ? 'Searching…' : 'Find similar players'}</button>
      </form>

      <section className="panel sim-results" aria-busy={busy}>
        {error && <p className="status error" role="alert">{error}</p>}
        {search && me && list.length > 0 && (
          <div className="similar-head">
            <div>
              <h2>{list.length} players most like {me.full_name}</h2>
              <small>
                {search.kind === 'custom' ? `Matched on ${search.focus.map((k) => catalogue.find((a) => a.key === k)?.label ?? k).join(', ')}` : `${MODES.find((m) => m.kind === search.kind)?.title} match`}
                {search.span === 'seasons' && search.kind !== 'production' && (list[0].own_seasons?.length ?? 0) > 0 ? ` · ${lastName(me)} is ${weights(list[0].own_seasons ?? [])}` : search.kind !== 'production' ? ' · this season only' : ''}
              </small>
            </div>
            {changed && <button type="button" className="ghost-button" disabled={busy || ref == null || badAges || noFocus} onClick={() => void run()}>Search again with the new settings</button>}
          </div>
        )}
        {search && list.length > 0 && me && (
          <div className="similar-split">
            <div className="similar-pick" role="group" aria-label="Similar players">
              {list.map((r, i) => {
                const p = byId.get(r.player_id);
                const h = headline(r, catalogue);
                return p && (
                  <button type="button" key={r.player_id} style={teamVars(p.club_team_id)} aria-pressed={i === chosen} onClick={() => setChosen(i)}>
                    <span className="pick-rank">{i + 1}</span>
                    <Avatar key={p.nba_player_id} name={p.full_name} nbaPlayerId={p.nba_player_id} className="player-thumb" />
                    <span className="pick-who"><b>{p.full_name}</b><small>{[p.club, r.role ?? p.position, r.age != null && `age ${r.age}`].filter(Boolean).join(' · ')}</small>
                      {h.close.length > 0 && <small className="pick-why">Closest: {h.close.join(', ')}{h.far && <> · <em>far on {h.far.toLowerCase()}</em></>}</small>}
                    </span>
                    <span className="pick-score"><strong>{Math.round(r.similarity * 100)}%</strong><i className="rank-bar"><em style={{ width: `${r.similarity * 100}%` }} /></i></span>
                  </button>
                );
              })}
            </div>
            {focusResult && focusPlayer && <Why me={me} other={focusPlayer} result={focusResult} search={search} rank={chosen + 1} catalogue={catalogue} votes={votes} onVote={(key, v) => setVotes((all) => ({ ...all, [key]: v }))} />}
          </div>
        )}
        {search && !list.length && <div className="empty-state"><p>No players match these filters.</p><small>Widen the age range or position, or match on fewer areas.</small></div>}
        {!search && !error && (
          <div className="sim-intro">
            <h2>What a match is checked on</h2>
            <p>Pick a player, then choose how to match. Every match is checked on all twelve areas below, so you see where it holds and where it does not.</p>
            <div className="sim-intro-grid">
              {[['In the learned model', modelAspects, 'Learned from box scores and every shot of three seasons: which numbers count most was fitted so a player finds his own next season.'], ['Beyond the model', extraAspects, 'From the rest of the database: profiles, advanced and on-court numbers, man-to-man matchups, NBA.com clutch splits and every game log. Shown for every match; searched on when you choose them.']].map(([title, items, note]) => (
                <div key={title as string} className="sim-intro-card">
                  <h3>{title as string}</h3>
                  <p>{note as string}</p>
                  <ul>{(items as AspectInfo[]).map((a) => <li key={a.key}><b>{a.label}</b><span>{a.note}</span></li>)}</ul>
                </div>
              ))}
            </div>
          </div>
        )}
      </section>
    </div>
  );
}
