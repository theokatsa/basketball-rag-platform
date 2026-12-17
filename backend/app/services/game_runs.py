"""The most of a statistic in any run of games in a row (live site, 2026-12-17).

    "Most assists in any 5-game span by a teenager", "most points in a 3-game stretch"

The structured query has no field for a run of games, so the model declined these and the word-matching reader
answered with season averages (a hand-scored answer). Here the games a player played are taken in order, within one
season, and the total of every run of N of them is added up; the best run of each player counts once. Every season
held is searched, unless the question names "this season". Groups read from the words: teenagers (under 20 that
season), "under 25", rookies.
"""

from __future__ import annotations

import re

import pandas as pd

from app.core.scope import chat_seasons, scope, use_scope
from app.services import league_data as data

NUMBERS = {"two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10}
RUN = re.compile(r"\b(?:any|a|an|one|single)?\s*(\d{1,2}|two|three|four|five|six|seven|eight|nine|ten)[- ]games? (?:span|stretch|run|window|streak|period)\b", re.I)
STATS = [(r"points|pts|scor", "points", "points"), (r"rebounds?|boards|reb\b", "reb", "rebounds"), (r"assists?|ast\b|dimes", "ast", "assists"),
         (r"steals?", "stl", "steals"), (r"blocks?", "blk", "blocks"), (r"threes|three-pointers|3-pointers|3s\b", "tpm", "threes"), (r"turnovers?", "tov", "turnovers")]
TOP = 5


def wanted(english: str) -> bool:
    return len(chat_seasons()[0]) > 1 and bool(RUN.search(english))


def answer(db, english: str):
    from app.services.question_reader import Fact
    low = english.lower()
    m = RUN.search(low)
    n = int(NUMBERS.get(m.group(1), m.group(1)))
    stat = next(((key, word) for pattern, key, word in STATS if re.search(pattern, low)), None)
    if stat is None or not 2 <= n <= 20:
        return None
    key, word = stat
    age = 20 if re.search(r"\bteen(?:ager)?s?\b", low) else int(a.group(1)) if (a := re.search(r"\bunder (?:the )?(?:age )?(?:of )?(\d{2})\b", low)) else None
    rookies = bool(re.search(r"\brookies?\b", low))
    seasons = [scope().season] if re.search(r"\bthis season\b", low) else [x for x in sorted(chat_seasons()[0]) if x <= scope().season]
    best = []
    for season in seasons:
        with use_scope(season):
            games = data.box_scores(db)
            people = data.people(db).set_index("player_id") if "player_id" in data.people(db).columns else data.people(db)
            teams = data.team_list(db)["full_name"]
            keep = people.index
            if age:
                keep = people.index[people["age"] < age]
            if rookies:
                keep = keep.intersection(people.index[people["experience"] == 1])
            games = games[games["player_id"].isin(keep)].sort_values(["player_id", "game_date"])
            if not len(games):
                continue
            totals = games.groupby("player_id")[key].rolling(n).sum().reset_index(level=0, drop=True)
            games = games.assign(run=totals, first=games.groupby("player_id")["game_date"].shift(n - 1)).dropna(subset=["run"])
            top = games.sort_values("run", ascending=False).drop_duplicates("player_id").head(TOP * 2)
            for _, r in top.iterrows():
                best.append({"player_id": int(r["player_id"]), "name": people.loc[r["player_id"], "full_name"], "season": season, "club": teams.get(r["team"], ""),
                             "total": int(r["run"]), "first": pd.Timestamp(r["first"]), "last": pd.Timestamp(r["game_date"])})
    group = "teenagers" if age == 20 else f"players under {age}" if age else "rookies" if rookies else "players"
    span = seasons[0] if len(seasons) == 1 else f"{seasons[0]} to {seasons[-1]}"
    plan = [f"Seasons: {span}, each season on its own (a run of games does not cross seasons)",
            f"Every {n} games in a row that each {group[:-1] if group.endswith('s') else group} played, {word} added up; each player's best run counts once"]
    title = f"Most {word} in {n} games in a row by {group}, {span}"
    if not best:
        return Fact(title, f"No {group} played {n} games in a row in {span}.", "", plan=plan)
    every = sorted(best, key=lambda b: -b["total"])
    seen, ranked = set(), []
    for b in every:  # one line per player: his best run of any season
        if b["player_id"] not in seen:
            seen.add(b["player_id"])
            ranked.append(b)
    ranked = ranked[:TOP]
    days = lambda b: f"{b['first'].day} {b['first'].strftime('%B %Y')} to {b['last'].day} {b['last'].strftime('%B %Y')}"  # noqa: E731
    head = ranked[0]
    answer = (f"{head['name']} ({head['season']}, {head['club']}): {head['total']} {word} in {n} games in a row, {head['total'] / n:.1f} a game, "
              f"from {days(head)}, the most by {group} in {span}.")
    if len(ranked) > 1:
        answer += " Next: " + "; ".join(f"{b['name']} ({b['season']}) {b['total']}, {b['total'] / n:.1f} a game" for b in ranked[1:]) + "."
    table = {"columns": ["#", "Player", "Season", "Team", f"{word.title()} in {n} games", "A game", "From", "To"],
             "rows": [[k, b["name"], b["season"], b["club"], b["total"], f"{b['total'] / n:.1f}", str(b["first"].date()), str(b["last"].date())] for k, b in enumerate(ranked, 1)]}
    return Fact(title, answer, "", "league", [b["player_id"] for b in ranked], [], table, plan, id_seasons=[b["season"] for b in ranked])
