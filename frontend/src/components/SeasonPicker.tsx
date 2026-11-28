import { useEffect, useRef, useState } from 'react';
import { KIND_LABEL, setScope, useSeasonView, useSwitching } from '../season';
import type { GameKind } from '../season';

/** The site shows regular seasons and playoffs; play-in games appear only on the pages of players who played them. */
const KINDS: GameKind[] = ['regular', 'playoffs'];
const SHORT: Record<GameKind, string> = { regular: 'Regular season', playoffs: 'Playoffs', playin: 'Play-in' };

export type Played = { season: string; kind: GameKind };

/**
 * The season and the kind of games every page shows: a pill beside the page title that opens a small panel.
 * Choosing updates the page in place; nothing reloads.
 * played: on a player's page, the seasons and playoffs that player has; nothing else is offered.
 */
export function SeasonPicker({ played }: { played?: Played[] }) {
  const view = useSeasonView();
  const switching = useSwitching();
  const [open, setOpen] = useState(false);
  const root = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (!open) return;
    const close = (e: MouseEvent | KeyboardEvent) => {
      if (e instanceof KeyboardEvent ? e.key === 'Escape' : !root.current?.contains(e.target as Node)) setOpen(false);
    };
    document.addEventListener('mousedown', close);
    document.addEventListener('keydown', close);
    return () => { document.removeEventListener('mousedown', close); document.removeEventListener('keydown', close); };
  }, [open]);

  const current = view.list?.current;
  const has = (season: string, kind: GameKind) => {
    if (played) return played.some((p) => p.season === season && p.kind === kind);
    return kind === 'regular' || Boolean(view.list?.seasons.find((s) => s.season === season)?.kinds.some((k) => k.key === kind));
  };
  const choose = (season: string, kind: GameKind) => {
    // A season without these games (or a player who did not reach them) opens on its regular season.
    setScope({ season, kind: has(season, kind) ? kind : 'regular' }, current);
    setOpen(false);
  };
  const seasons = (view.list?.seasons ?? []).filter((s) => !played || has(s.season, 'regular') || has(s.season, 'playoffs'));
  const note = (season: string, isCurrent: boolean) => {
    if (played) return has(season, 'playoffs') ? 'Reached the playoffs' : 'Regular season only';
    return isCurrent ? 'Current season' : 'With playoffs';
  };

  return (
    <div className={`season-picker ${open ? 'open' : ''}`} ref={root}>
      <button type="button" className={`season-pill ${view.isDefault ? '' : 'away'}`} aria-haspopup="dialog" aria-expanded={open} onClick={() => setOpen(!open)}
        aria-label={`Season: ${view.long}. Change the season or the kind of games`}>
        <b>{view.season}</b><span>{KIND_LABEL[view.kind]}</span>{switching ? <i className="season-spin" aria-hidden="true" /> : <i className="caret" aria-hidden="true" />}
      </button>
      {open && (
        <div className="season-pop" role="dialog" aria-label="Season and games">
          <p className="season-pop-title">Season</p>
          <div className="season-list" role="radiogroup" aria-label="Season">
            {seasons.map((s) => (
              <button key={s.season} type="button" role="radio" aria-checked={s.season === view.season} className={s.season === view.season ? 'chosen' : ''} onClick={() => choose(s.season, view.kind)}>
                <b>{s.season}</b><small>{note(s.season, s.current)}</small>
              </button>
            ))}
          </div>
          <p className="season-pop-title">Games</p>
          <div className="season-kinds" role="radiogroup" aria-label="Kind of games">
            {KINDS.map((k) => {
              const games = played ? null : view.info?.kinds.find((x) => x.key === k)?.games;
              const available = has(view.season, k);
              return (
                <button key={k} type="button" role="radio" aria-checked={view.kind === k} disabled={!available} className={view.kind === k ? 'chosen' : ''} onClick={() => choose(view.season, k)}
                  title={available ? undefined : played ? `Did not reach the ${view.season} playoffs` : `No ${KIND_LABEL[k].toLowerCase()} games for ${view.season}`}>
                  {SHORT[k]}{games != null && <small>{games} games</small>}
                </button>
              );
            })}
          </div>
          {!view.isDefault && view.list && <button type="button" className="link-button season-home" onClick={() => { setScope({ season: view.list?.current ?? null, kind: 'regular' }, view.list?.current); setOpen(false); }}>Back to the {view.list.current} regular season</button>}
        </div>
      )}
    </div>
  );
}
