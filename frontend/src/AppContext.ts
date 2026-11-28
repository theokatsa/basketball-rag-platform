import { createContext, useContext } from 'react';
import type { PlayerDirectoryRow, PlayerTotals, SortKey, User, View } from './types';

export type BrowseRequest = {
  title: string;
  /** How many players can be chosen; 1 closes the list on the first click. */
  max: number;
  min?: number;
  confirm?: string;
  selected?: number[];
  exclude?: number[];
  position?: string;
  onDone: (ids: number[]) => void;
};

export type AppData = {
  players: PlayerDirectoryRow[];
  totals: Record<number, PlayerTotals>;
  byId: Map<number, PlayerDirectoryRow>;
  loading: boolean;
  error: string | null;
  favoriteIds: number[];
  compareIds: number[];
  historyIds: number[];
  user: User | null;
  toggleFavorite: (playerId: number) => void;
  setCompareIds: (ids: number[]) => void;
  /** Opens the player list with this player already chosen. */
  compareWith: (playerId: number) => void;
  /** Opens the player list. */
  browse: (request: BrowseRequest) => void;
  open: (playerId: number) => void;
  openGame: (gameId: string) => void;
  go: (view: View, id?: number) => void;
  /** Opens a page from the main navigation: fresh, without what it remembered from the last visit. */
  navigate: (view: View) => void;
  /** Opens the player table with only the season's rookies, sorted by this statistic (points by default). */
  showRookies: (sort?: SortKey) => void;
  /** Opens Top players on this statistic, among everyone or only the rookies. */
  showTop: (stat: SortKey, rookies?: boolean) => void;
  signedIn: (user: User, merge: boolean) => Promise<void>;
  signOut: () => Promise<void>;
};

export const AppContext = createContext<AppData | null>(null);

export function useApp(): AppData {
  const value = useContext(AppContext);
  if (!value) throw new Error('useApp must be used inside AppContext');
  return value;
}
