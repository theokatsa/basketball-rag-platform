"""One part of the game: a quarter, a half, overtime or clutch time, for the field `part` of a StatQuery.

The frames have the columns of the whole-game frames (question_reader.sum_players and sum_teams), so every
statistic in metrics.py is calculated the same way for a part of the game: points, true shooting, rebounds,
per 36 minutes. What a part does not record is missing (NaN) and the answer says so instead of guessing.

Where the numbers come from
  teams, quarters, halves, overtime  team_period_scores: every team's line in every quarter of every game
                                     (points, shots, free throws, rebounds, assists, turnovers), so games at home,
                                     in wins, against one team, and single quarters ("most points in a quarter") work
  teams, clutch time                 team_part_stats: NBA.com's clutch dashboard, season totals
  players, every part                player_part_stats: NBA.com's quarter, half, overtime and clutch splits, season
                                     totals (scripts/ingest_season.py parts). Season totals only: no single games, and
                                     no slices of games (home, wins, months), which NBA.com does not split by quarter here.
Clutch time is NBA.com's definition: the last 5 minutes of the fourth quarter or of overtime, with the score within
5 points. last_2_minutes is the same with the last 2 minutes.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from sqlalchemy import text

from app.core.scope import scope
from app.services import league_data as data
from app.services.cache import cached, rows as fetch_rows
from app.services.question_reader import Query, slice_games

PARTS = ["game", "q1", "q2", "q3", "q4", "first_half", "second_half", "overtime", "clutch", "last_2_minutes", "any_quarter"]
WORDS = {
    "q1": "in the first quarter", "q2": "in the second quarter", "q3": "in the third quarter", "q4": "in the fourth quarter",
    "first_half": "in the first half", "second_half": "in the second half", "overtime": "in overtime",
    "clutch": "in clutch time", "last_2_minutes": "in the last 2 minutes of close games", "any_quarter": "in one quarter",
}
PERIODS = {"q1": [1], "q2": [2], "q3": [3], "q4": [4], "first_half": [1, 2], "second_half": [3, 4]}
CLUTCH = {"clutch", "last_2_minutes"}
DEFINITION = {
    "clutch": "Clutch time as NBA.com defines it: the last 5 minutes of the fourth quarter or overtime with the score within 5 points.",
    "last_2_minutes": "The last 2 minutes of the fourth quarter or overtime with the score within 5 points (NBA.com's clutch filter).",
    "overtime": "Overtime periods only, in the games that went to overtime.",
}
PERIOD_COLUMNS = ["points", "fgm", "fga", "tpm", "tpa", "ftm", "fta", "reb", "ast", "tov"]
PART_COLUMNS = [*data.SUMS, "plus_minus"]
WHOLE_GAME_ONLY = ["game_score", "double_doubles", "triple_doubles"]  # made from a whole game's box score


def _error(message: str):
    from app.services.query_executor import QueryError  # query_executor imports this module
    return QueryError(message)


def words(part: str) -> str:
    return WORDS.get(part, "")


def note(part: str, entity: str, one_day: bool = False) -> str:
    """The sentence an answer about a part of the game ends with: where the numbers come from.
    one_day: players in the games of one day, counted from the play-by-play (player_game_rows)."""
    if one_day and entity == "player":
        return (DEFINITION.get(part, "") + " Counted from NBA.com's play-by-play of the game, free throws included.").strip()
    out = DEFINITION.get(part, "")
    if entity == "player" or part in CLUTCH:
        out += (" " if out else "") + f"NBA.com's {('clutch' if part in CLUTCH else 'quarter and half')} splits; per game is over the games {'he' if entity == 'player' else 'it'} played in that part."
    return out


def _table_exists(db, name: str) -> bool:
    return cached(("table_exists", name), lambda: db.execute(text("select to_regclass(:t) is not null"), {"t": f"public.{name}"}).scalar())


def _season_totals(db, entity: str) -> pd.DataFrame:
    """player_part_stats or team_part_stats of the scope's season and kind of games (empty when not loaded)."""
    table = scope().table("player_part_stats" if entity == "player" else "team_part_stats")
    key = "player_id" if entity == "player" else "nba_team_id"

    def load():
        if not _table_exists(db, table):
            return pd.DataFrame()
        return pd.DataFrame(fetch_rows(db, text(f"select {key}, part, gp, won, minutes, {', '.join(PART_COLUMNS[1:])} from {table} where {scope().where()}")))

    return cached(("frame_part_totals", entity), load)


def _periods(db) -> pd.DataFrame:
    def load():
        s = scope()
        return pd.DataFrame(fetch_rows(db, text(f"select nba_game_id as game_id, nba_team_id as team, period, {', '.join(PERIOD_COLUMNS)} from {s.table('team_period_scores')} where {s.where()}")))

    return cached("frame_period_lines", load)


def _not_loaded(part: str, entity: str) -> Exception:
    who = "players" if entity == "player" else "teams"
    return _error(f"Numbers {words(part)} for {who} are not loaded for {scope().label} yet (scripts/ingest_season.py --season {scope().season} parts).")


def _no_slices(q: Query, part: str, entity: str) -> None:
    if q.sliced:
        who = "players" if entity == "player" else "teams"
        raise _error(f"Numbers {words(part)} for {who} are season totals from NBA.com, so they cannot be counted for games {', '.join(w for w in q.scope if w != words(part))}.")


def _missing_columns(frame: pd.DataFrame, columns: list[str]) -> pd.DataFrame:
    for column in columns:
        if column not in frame:
            frame[column] = np.nan
    return frame


# ------------------------------------------------------------------ players

def player_frame(db, part: str, q: Query) -> pd.DataFrame:
    """One row per player: his season totals in that part, with his team, position, age and size."""
    if part == "any_quarter":
        raise _error("Say which quarter: the first, second, third or fourth.")
    _no_slices(q, part, "player")
    totals = _season_totals(db, "player")
    if totals.empty or not (totals["part"] == part).any():
        raise _not_loaded(part, "player")
    own = totals[totals["part"] == part].drop(columns="part").set_index("player_id")
    own = own.astype(float)
    sums = _missing_columns(own, WHOLE_GAME_ONLY)
    return sums.join(data.people(db).drop(columns=["points", "gp", "player_id"]), how="inner")


# ------------------------------------------------------------------ teams

def team_game_rows(db, part: str, q: Query) -> pd.DataFrame:
    """One row per team and game (per team and quarter for any_quarter), with the opponent's line as a_*."""
    if part in CLUTCH:
        raise _error("Clutch time is kept as season totals, not game by game.")
    lines = _periods(db)
    if lines.empty:
        raise _not_loaded(part, "team")
    keep = lines[lines["period"] >= 5] if part == "overtime" else lines[lines["period"] <= 4] if part == "any_quarter" else lines[lines["period"].isin(PERIODS[part])]
    by = ["game_id", "team", "period"] if part == "any_quarter" else ["game_id", "team"]
    own = keep.groupby(by)[PERIOD_COLUMNS].sum().reset_index()
    other = own.rename(columns={"team": "opp", **{c: f"a_{c}" for c in PERIOD_COLUMNS}})
    games = data.team_games(db)[["game_id", "team", "opp", "home", "won", "game_date"]]
    out = games.merge(own, on=["game_id", "team"]).merge(other, on=[*(["game_id", "opp", "period"] if part == "any_quarter" else ["game_id", "opp"])])
    out["margin"] = out["points"] - out["a_points"]
    out = _missing_columns(out, [c for c in data.SUMS if c not in PERIOD_COLUMNS] + [f"a_{c}" for c in data.SUMS if c not in PERIOD_COLUMNS])
    out = slice_games(out.sort_values(["game_date", "game_id"]).reset_index(drop=True), q, "team")
    return out.join(data.team_list(db)[["full_name", "conference", "nickname"]], on="team")


GAMES_FROM_PLAY_BY_PLAY = 15  # one day of the league at most: the play-by-play is read game by game


def player_game_rows(db, part: str, q: Query) -> pd.DataFrame:
    """Players' lines in a part of the games of one day (q.dates), added up from NBA.com's play-by-play (play_by_play.py):
    one row per player and game, with the columns of the whole-game rows. The season splits behind player_frame have no
    single games; the play-by-play has, but reading it is slow, so only for the games of a day or two named in the question.
    Minutes and plus-minus need who was on the court, which this does not follow: they are left missing."""
    from app.services import game_service, play_by_play  # game_service imports the league data

    if part in CLUTCH or part == "any_quarter":
        raise _error(f"A player's numbers {words(part)} of one game are not calculated; ask for a quarter, a half or overtime.")
    games = slice_games(data.team_games(db), q, "team")
    ids = list(dict.fromkeys(games["game_id"]))
    if len(ids) > GAMES_FROM_PLAY_BY_PLAY:
        raise _error("Name the game: the team, or the opponent, and the day.")
    keep = (lambda p: p >= 5) if part == "overtime" else (lambda p: p in PERIODS[part])
    out = []
    for game_id in ids:
        game = game_service.get_game(db, game_id)
        if game is None:
            continue
        try:
            parsed = play_by_play.parse(play_by_play.raw(game_id), game)
        except play_by_play.NotAvailable as error:
            raise _error(f"The play-by-play of that game could not be read from NBA.com just now ({error}). Try again in a minute.") from error
        team_of = {p["player_id"]: p["nba_team_id"] for p in game["players"]}
        totals = play_by_play.player_totals([e for e in parsed["events"] if keep(e["period"])])
        out += [{"game_id": game_id, "player_id": pid, "team": team_of[pid], **line} for pid, line in totals.items() if pid in team_of]
    columns = ["game_id", "player_id", "team", *play_by_play.BOX_FIELDS]
    frame = pd.DataFrame(out, columns=columns)
    frame = frame.merge(games[["game_id", "team", "opp", "home", "won", "margin", "overtime", "game_date"]], on=["game_id", "team"])
    frame = _missing_columns(frame, ["minutes", "plus_minus", *WHOLE_GAME_ONLY])
    return frame.sort_values(["game_date", "game_id"]).reset_index(drop=True)


def team_frame(db, part: str, q: Query) -> pd.DataFrame:
    """One row per team: its totals in that part, and its opponents' as a_*."""
    if part == "any_quarter":
        raise _error("Say which quarter: the first, second, third or fourth.")
    names = data.team_list(db)[["full_name", "conference", "nickname"]]
    if part in CLUTCH:
        _no_slices(q, part, "team")
        totals = _season_totals(db, "team")
        if totals.empty or not (totals["part"] == part).any():
            raise _not_loaded(part, "team")
        own = totals[totals["part"] == part].drop(columns="part").set_index("nba_team_id").astype(float)
        own["a_points"] = own["points"] - own["plus_minus"]  # the score changes in clutch time: scored minus plus-minus
        own["margin"] = own["plus_minus"]
        own = _missing_columns(own, [f"a_{c}" for c in data.SUMS if c != "points"] + ["close_games", "close_wins"])
        return own.join(names, how="inner").assign(team=lambda f: f.index)
    games = team_game_rows(db, part, q)
    columns = [*data.SUMS, *[f"a_{c}" for c in data.SUMS], "margin"]
    sums = games.groupby("team")[columns].sum(min_count=1).astype(float)
    sums["won"] = games.groupby("team")["won"].sum()
    sums["gp"] = games.groupby("team").size()
    sums = _missing_columns(sums, ["close_games", "close_wins"])
    return sums.join(names, how="inner").assign(team=lambda f: f.index)


def made_share(db, frame: pd.DataFrame, seasons: int = 1) -> float:
    """The part's share of a season's field goals (a quarter about a quarter, clutch time a few percent), to scale
    NBA.com's minimum of made shots for percentages."""
    whole = float(data.box_scores(db)["fgm"].sum()) or 1.0
    return min(1.0, float(frame["fgm"].sum()) / seasons / whole)
