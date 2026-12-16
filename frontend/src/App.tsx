import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import type { ReactNode } from 'react';
import { AppContext } from './AppContext';
import type { AppData, BrowseRequest } from './AppContext';
import { Compare } from './components/Compare';
import { Directory } from './components/Directory';
import { Nav } from './components/Nav';
import { PlayerBrowser } from './components/PlayerBrowser';
import { PlayerDetail } from './components/PlayerDetail';
import { Shortlist, ShortlistSignedOut } from './components/Shortlist';
import { Account, Login } from './pages/Account';
import { Explorer } from './pages/Explorer';
import { Game, Games } from './pages/Games';
import { Form } from './pages/Form';
import { Home } from './pages/Home';
import { HowItWorks } from './pages/HowItWorks';
import { JudgeSimilar } from './pages/JudgeSimilar';
import { Lineup } from './pages/Lineup';
import { Report } from './pages/Report';
import { Scout } from './pages/Scout';
import { ShotLab } from './pages/ShotLab';
import { Team, Teams } from './pages/Teams';
import { TopPlayers } from './pages/TopPlayers';
import { Rookies } from './pages/Rookies';
import { YoungTalent } from './pages/YoungTalent';
import { Projections } from './pages/Projections';
import { MAX_COMPARE } from './stats';
import type { GameLog, PlayerDetailData, PlayerProfile, PlayerRecord, ScoutNote, SeasonStat, ShotRecord, SimilarPlayerResult, SortKey, User, UserState, View } from './types';
import { useDirectory } from './useDirectory';
import { forgetPage, PageScope } from './usePersisted';
import { fetchRetry, forget, send } from './useApi';
import { CURRENT_ONLY, resetScope, track, useScopeKey, useSeasonView, useSwitching, withScope } from './season';
import { loadStored, saveStored } from './utils';

const FAVORITES_KEY = 'basketball-scouting-favorites';
const HISTORY_KEY = 'basketball-scouting-history';
const GROUPS_KEY = 'basketball-scouting-groups';
const NOTES_KEY = 'basketball-scouting-notes';
const COMPARE_KEY = 'basketball-scouting-compare';
const HISTORY_LENGTH = 12;

type Route = { view: View; id?: number };
const FOOTER: [string, [View, string][]][] = [
  ['Explore', [['players', 'Players'], ['top', 'Top players'], ['teams', 'Teams'], ['games', 'Games']]],
  ['Analysis', [['scout', 'Scout'], ['explorer', 'Stat Explorer'], ['shotlab', 'Shot Lab'], ['lineup', 'Lineup Builder'], ['form', 'Hot and cold'], ['projections', 'Next season'], ['young', 'Young talent'], ['rookies', 'Rookies']]],
  ['Your lists', [['shortlist', 'Shortlist'], ['compare', 'Compare'], ['account', 'Account']]],
  ['The thesis', [['how', 'How it works'], ['judge', 'Judge similar players']]],
];
const PLAIN_VIEWS: View[] = ['home', 'players', 'top', 'teams', 'games', 'login', 'account', 'scout', 'explorer', 'shotlab', 'young', 'projections', 'rookies', 'form', 'lineup', 'shortlist', 'compare', 'how', 'judge'];
/** The page in the address; Home and the Analysis pages drop a chosen season (see CURRENT_ONLY). */
function routeHere(): Route {
  const route = parseHash();
  if (CURRENT_ONLY.includes(route.view)) resetScope();
  return route;
}

function parseHash(): Route {
  const [name, id] = window.location.hash.slice(1).split('/');
  if (id && /^\d+$/.test(id) && (name === 'player' || name === 'team' || name === 'report' || name === 'game')) return { view: name, id: Number(id) };
  if (name === 'directory') return { view: 'players' };
  return { view: PLAIN_VIEWS.find((v) => v === name) ?? 'home' };
}

function App() {
  const scopeKey = useScopeKey();
  const season = useSeasonView();
  const switching = useSwitching();
  const dir = useDirectory(scopeKey);
  const [route, setRoute] = useState<Route>(routeHere);
  const [detail, setDetail] = useState<PlayerDetailData | null>(null);
  const [detailLoading, setDetailLoading] = useState(false);
  const [detailError, setDetailError] = useState<string | null>(null);
  const requestToken = useRef(0);

  const [favoriteIds, setFavoriteIds] = useState<number[]>(() => loadStored<number[]>(FAVORITES_KEY, []));
  const [historyIds, setHistoryIds] = useState<number[]>(() => loadStored<number[]>(HISTORY_KEY, []));
  const [groups, setGroups] = useState<Record<string, number[]>>(() => loadStored<Record<string, number[]>>(GROUPS_KEY, {}));
  const [notes, setNotes] = useState<Record<number, ScoutNote>>(() => loadStored<Record<number, ScoutNote>>(NOTES_KEY, {}));
  const [compareIds, setCompareIds] = useState<number[]>(() => loadStored<number[]>(COMPARE_KEY, []));
  useEffect(() => { saveStored(FAVORITES_KEY, favoriteIds); }, [favoriteIds]);
  useEffect(() => { saveStored(HISTORY_KEY, historyIds); }, [historyIds]);
  useEffect(() => { saveStored(GROUPS_KEY, groups); }, [groups]);
  useEffect(() => { saveStored(NOTES_KEY, notes); }, [notes]);
  useEffect(() => { saveStored(COMPARE_KEY, compareIds); }, [compareIds]);

  const [user, setUser] = useState<User | null>(null);
  const [browseRequest, setBrowseRequest] = useState<BrowseRequest | null>(null);
  const synced = useRef(false); // true once the account's saved lists are on screen

  const applyState = useCallback((state: UserState) => {
    setFavoriteIds(state.favorites ?? []);
    setGroups(state.groups ?? {});
    setHistoryIds(state.history ?? []);
    setNotes(state.notes ?? {});
  }, []);
  useEffect(() => {
    let cancelled = false;
    fetch('/api/auth/me').then((r) => (r.ok ? (r.json() as Promise<{ user: User | null; state: UserState | null }>) : null)).then((me) => {
      if (cancelled || !me?.user) return;
      setUser(me.user);
      applyState(me.state ?? {});
      synced.current = true;
    }).catch(() => { /* the API is offline; pages show their own errors */ });
    return () => { cancelled = true; };
  }, [applyState]);
  useEffect(() => {
    if (!user || !synced.current) return;
    const timer = setTimeout(() => { send('PUT', '/me/state', { favorites: favoriteIds, groups, history: historyIds, notes }).catch(() => { /* saved again on the next change */ }); }, 800);
    return () => clearTimeout(timer);
  }, [user, favoriteIds, groups, historyIds, notes]);

  /** merge: keep what was saved in this browser before signing in. */
  const signedIn = useCallback(async (next: User, merge: boolean) => {
    const { state } = await send<{ state: UserState | null }>('GET', '/auth/me');
    const saved = state ?? {};
    const both = (a: number[], b: number[] = []) => [...new Set([...a, ...b])];
    if (merge) {
      setFavoriteIds((ids) => both(ids, saved.favorites));
      setGroups((own) => Object.fromEntries([...new Set([...Object.keys(own), ...Object.keys(saved.groups ?? {})])].map((name) => [name, both(own[name] ?? [], saved.groups?.[name])])));
      setHistoryIds((ids) => both(ids, saved.history).slice(0, HISTORY_LENGTH));
      setNotes((own) => ({ ...own, ...saved.notes }));
    } else applyState(saved);
    synced.current = true;
    forget('/me/');
    setUser(next);
  }, [applyState]);
  const signOut = useCallback(async () => {
    await send('POST', '/auth/logout').catch(() => undefined);
    synced.current = false;
    setUser(null);
    applyState({});
    setCompareIds([]);
    forget('/me/');
  }, [applyState]);

  /** soft: the same player in another season; what is on screen stays until the new numbers arrive. */
  const loadPlayer = useCallback(async (playerId: number, soft = false) => {
    const token = ++requestToken.current;
    if (!soft) {
      setDetail(null);
      setDetailLoading(true);
      setHistoryIds((ids) => [playerId, ...ids.filter((id) => id !== playerId)].slice(0, HISTORY_LENGTH));
    }
    setDetailError(null);
    try {
      // The heavy lists (logs, shots) load alongside but do not hold back the profile.
      const list = async <T,>(path: string): Promise<T[]> => {
        try { const r = await fetchRetry(`/api${withScope(`/players/${playerId}/${path}`)}`); return r.ok ? ((await r.json()) as T[]) : []; } catch { return []; }
      };
      const logsPromise = track(list<GameLog>('game-logs'));
      const shotsPromise = track(list<ShotRecord>('shots'));
      const [playerResponse, profileResponse, statsResponse, similar] = await track(Promise.all([
        fetchRetry(`/api/players/${playerId}`),
        fetchRetry(`/api/players/${playerId}/profile`),
        fetchRetry(`/api${withScope(`/players/${playerId}/season-stats`)}`),
        list<SimilarPlayerResult>('similar?limit=6'),
      ]));
      if (!playerResponse.ok || !statsResponse.ok) throw new Error('Unable to load this player profile.');
      const data: PlayerDetailData = {
        player: (await playerResponse.json()) as PlayerRecord,
        profile: profileResponse.ok ? ((await profileResponse.json()) as PlayerProfile) : { position: null, age: null, height: null, weight: null },
        stats: (await statsResponse.json()) as SeasonStat[],
        logs: null,
        shots: null,
        similar,
      };
      if (token !== requestToken.current) return;
      // A soft reload keeps the old logs and shots on screen until the new ones arrive.
      setDetail((current) => (soft && current ? { ...data, logs: current.logs, shots: current.shots } : data));
      const fill = (patch: Partial<PlayerDetailData>) => { if (token === requestToken.current) setDetail((current) => (current ? { ...current, ...patch } : current)); };
      void logsPromise.then((logs) => fill({ logs }));
      void shotsPromise.then((shots) => fill({ shots }));
    } catch (err) {
      if (token === requestToken.current) setDetailError(err instanceof Error ? err.message : 'Unable to load this player profile.');
    } finally {
      if (token === requestToken.current) setDetailLoading(false);
    }
  }, []);

  const playerId = route.view === 'player' ? route.id : undefined;
  // Loaded again, in place, for another season or kind of games.
  const shownPlayer = useRef<number | undefined>(undefined);
  useEffect(() => {
    if (playerId == null) return;
    void loadPlayer(playerId, shownPlayer.current === playerId);
    shownPlayer.current = playerId;
  }, [playerId, loadPlayer, scopeKey]);

  const userId = user?.id;
  useEffect(() => {
    if (playerId == null || userId == null) return;
    send('POST', `/me/views/${playerId}`).then(() => forget('/me/')).catch(() => { /* a missed view is harmless */ });
  }, [playerId, userId]);

  const go = useCallback((view: View, id?: number) => {
    setRoute({ view, id });
    window.history.pushState({ view }, '', `#${view}${id != null ? `/${id}` : ''}`);
    if (CURRENT_ONLY.includes(view)) resetScope();  // after the push: the page left keeps its season for Back
    window.scrollTo({ top: 0 });
  }, []);
  const open = useCallback((id: number) => go('player', id), [go]);
  const [visit, setVisit] = useState(0);
  const resetDirectory = useRef(dir.reset);
  resetDirectory.current = dir.reset;
  const navigate = useCallback((view: View) => {
    forgetPage(view);
    if (view === 'players') resetDirectory.current();
    setVisit((n) => n + 1); // remounts the page even when it is already open
    go(view);
  }, [go]);
  /** The player table with only the season's rookies, sorted by a statistic (points unless told). */
  const applyDirectoryView = useRef(dir.applyView);
  applyDirectoryView.current = dir.applyView;
  const showRookies = useCallback((sort: SortKey = 'points') => { applyDirectoryView.current(sort, [], { rookies: true }); go('players'); }, [go]);
  /** Top players opened on one statistic (and among the rookies only): the address carries the choice. */
  const showTop = useCallback((stat: SortKey, rookies = false) => {
    window.history.pushState({ view: 'top' }, '', `#top/${stat}${rookies ? '/rookies' : ''}`);
    setRoute({ view: 'top' });
    setVisit((n) => n + 1);  // a fresh page reads the address even when Top players is already open
    window.scrollTo({ top: 0 });
  }, []);
  const goBack = () => { if ((window.history.state as { view?: View } | null)?.view) window.history.back(); else go('players'); };
  useEffect(() => {
    const onChange = () => setRoute(routeHere());
    window.addEventListener('popstate', onChange);
    return () => window.removeEventListener('popstate', onChange);
  }, []);

  const toggleFavorite = useCallback((id: number) => setFavoriteIds((ids) => (ids.includes(id) ? ids.filter((v) => v !== id) : [id, ...ids])), []);
  const setNote = useCallback((id: number, patch: Partial<ScoutNote>) => setNotes((all) => ({ ...all, [id]: { ...(all[id] ?? { text: '', stars: 0, status: '' }), ...patch } })), []);
  const openGame = useCallback((gameId: string) => go('game', Number(gameId)), [go]);
  const browse = useCallback((request: BrowseRequest) => setBrowseRequest(request), []);
  const compareWith = useCallback((id: number) => browse({ title: 'Compare with…', max: MAX_COMPARE, min: 2, confirm: 'Compare players', selected: [id], onDone: (ids) => { setCompareIds(ids); go('compare'); } }), [browse, go]);

  const byId = useMemo(() => new Map(dir.players.map((p) => [p.player_id, p])), [dir.players]);
  const app = useMemo<AppData>(() => ({ players: dir.players, totals: dir.totals, byId, loading: dir.loading, error: dir.error, favoriteIds, compareIds, historyIds, user, toggleFavorite, setCompareIds, compareWith, browse, open, openGame, go, navigate, showRookies, showTop, signedIn, signOut }), [dir.players, dir.totals, dir.loading, dir.error, byId, favoriteIds, compareIds, historyIds, user, toggleFavorite, compareWith, browse, open, openGame, go, navigate, showRookies, showTop, signedIn, signOut]);
  const favoritePlayers = favoriteIds.map((id) => byId.get(id)).filter((p) => p != null);

  const renderView = (): ReactNode => {
    switch (route.view) {
      case 'home': return <Home />;
      case 'players': return <Directory dir={dir} onOpen={open} />;
      case 'top': return <TopPlayers />;
      case 'teams': return <Teams />;
      case 'team': return <Team key={route.id} id={route.id ?? 0} />;
      case 'games': return <Games />;
      case 'game': return <Game key={route.id} id={String(route.id ?? 0).padStart(10, '0')} />;
      case 'login': return <Login />;
      case 'account': return <Account />;
      case 'scout': return <Scout />;
      case 'explorer': return <Explorer />;
      case 'shotlab': return <ShotLab />;
      case 'young': return <YoungTalent />;
      case 'projections': return <Projections />;
      case 'rookies': return <Rookies />;
      case 'form': return <Form />;
      case 'lineup': return <Lineup />;
      case 'report': return <Report key={route.id} id={route.id ?? 0} />;
      case 'shortlist': return !user ? <ShortlistSignedOut onSignIn={() => go('login')} /> : <Shortlist favoritePlayers={favoritePlayers} groups={groups} setGroups={setGroups} notes={notes} setNote={setNote} onToggleFavorite={toggleFavorite} />;
      case 'compare': return <Compare onBack={goBack} />;
      case 'how': return <HowItWorks />;
      case 'judge': return <JudgeSimilar />;
      case 'player': return <PlayerDetail key={route.id} detail={detail?.player.id === route.id ? detail : null} loading={detailLoading || detail?.player.id !== route.id} error={detailError} onBack={goBack} onRetry={() => { if (route.id != null) void loadPlayer(route.id); }} />;
    }
  };
  return (
    <AppContext.Provider value={app}>
      <div className="app-shell">
        <Nav view={route.view} />
        <main key={visit} data-page={route.view} className={switching ? 'updating' : undefined} aria-busy={switching || undefined}><PageScope.Provider value={route.view}>{renderView()}</PageScope.Provider></main>
        <footer className="site-foot">
          <div className="site-foot-main">
            <button type="button" className="site-foot-brand" onClick={() => navigate('home')}>NBA<small>meets</small><em>Data</em></button>
            {FOOTER.map(([title, links]) => (
              <nav key={title} className="site-foot-col" aria-label={title}>
                <h3>{title}</h3>
                {links.filter(([view]) => user || view !== 'shortlist').map(([view, label]) => <button type="button" key={view} onClick={() => navigate(view)}>{label}</button>)}
              </nav>
            ))}
          </div>
          <div className="site-foot-base">
            <span>{season.list ? `Seasons ${season.list.seasons[season.list.seasons.length - 1].season} to ${season.list.current}, regular season and playoffs` : 'NBA seasons'} · statistics from NBA.com · A diploma thesis project, not affiliated with the NBA</span>
            <button type="button" className="to-top" onClick={() => window.scrollTo({ top: 0, behavior: 'smooth' })}>Back to top ↑</button>
          </div>
        </footer>
        {browseRequest && <PlayerBrowser request={browseRequest} onClose={() => setBrowseRequest(null)} />}
      </div>
    </AppContext.Provider>
  );
}

export default App;
