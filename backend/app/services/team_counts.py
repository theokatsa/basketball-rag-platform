"""Which team had the most players who did something in a season (live site, 2026-12-17).

    "Most qualified players to average at least 10 PPG on a team in a season"
    "Which team had the most rookies averaging at least 10 points?"
    "Most players under age 25 with a double-double for a team"

The structured query (StatQuery) ranks players or teams, but cannot count a team's players, so the model declined
these or answered one player's count (two hand-scored answers with 0). The conditions are read here from the words:
averages ("10 PPG", "averaged 20 points"), an averaged double-double or triple-double (10 or more a game in two or
three of points, rebounds, assists, steals, blocks), an age ("under 25", "teenager") and rookies. Every player counts
for the team he ended the season with, and only qualified players count: the leaderboard's 58 games (in proportion
to the games played so far in an unfinished season). No season named and no word for "now": every season held,
each team's season on its own.
"""

from __future__ import annotations

import re

import pandas as pd

from app.core.scope import chat_seasons, scope, use_scope
from app.services import league_data as data
from app.services.question_reader import Fact, Query, sum_players

WANTED = re.compile(r"\b(?:most|how many|number of) (?:qualif\w+ )?players\b.{0,90}?\b(?:on|for|from|of) (?:a|one|the same|any|each|every) (?:single )?team\b"
                    r"|\bteams? with the most (?:qualif\w+ )?(?:players|rookies|teenagers)\b"
                    r"|\b(?:which|what) teams? (?:had|has|have) the most (?:qualif\w+ )?(?:players|rookies|teenagers)\b"
                    r"|\bmost (?:qualif\w+ )?(?:rookies|teenagers)\b.{0,90}?\b(?:on|for|from|of) (?:a|one|the same|any) (?:single )?team\b", re.I)
STATS = {"ppg": "points", "points": "points", "pts": "points", "rpg": "reb", "rebounds": "reb", "boards": "reb", "apg": "ast", "assists": "ast",
         "spg": "stl", "steals": "stl", "bpg": "blk", "blocks": "blk", "minutes": "minutes", "mpg": "minutes"}
WORDS = {"points": "points", "reb": "rebounds", "ast": "assists", "stl": "steals", "blk": "blocks", "minutes": "minutes"}
AVERAGE = re.compile(r"(?:averag\w*|scor\w*|with|of|at least|over|more than)\s+(?:at least |over |more than |a |an )?(\d+(?:\.\d+)?)\+?\s*"
                     r"(ppg|pts|points|rpg|rebounds|boards|apg|assists|spg|steals|bpg|blocks|mpg|minutes)\b", re.I)
GAMES_MINIMUM = 58


def wanted(english: str) -> bool:
    return len(chat_seasons()[0]) > 1 and bool(WANTED.search(english))


def _conditions(english: str) -> tuple[list[tuple[str, float, bool]], int, int | None, bool, list[str]]:
    """(stat, value, strictly more) averages; 2 or 3 for an averaged double- or triple-double, else 0; the age limit;
    rookies only; the words for each."""
    low = english.lower()
    averages = [(STATS[m.group(2).lower()], float(m.group(1)), "more than" in m.group(0).lower() or "over" in m.group(0).lower()) for m in AVERAGE.finditer(low)]
    doubles = 3 if re.search(r"triple[- ]doubles?", low) else 2 if re.search(r"double[- ]doubles?", low) else 0
    age = None
    if m := re.search(r"\b(?:under|younger than|below) (?:the )?(?:age )?(?:of )?(\d{2})\b", low):
        age = int(m.group(1))
    elif re.search(r"\bteen(?:ager)?s?\b", low):
        age = 20
    rookies = bool(re.search(r"\brookies?\b", low))
    words = [f"averaged {'more than' if strict else 'at least'} {v:g} {WORDS[stat]}" for stat, v, strict in averages]
    if doubles:
        words.append(f"averaged a {'triple' if doubles == 3 else 'double'}-double")
    if age:
        words.insert(0, f"were under {age}")
    if rookies:
        words.insert(0, "were rookies")
    return averages, doubles, age, rookies, words


def _season_rows(db, averages, doubles, age, rookies) -> tuple[pd.DataFrame, int]:
    frame = sum_players(db, Query(text=""))
    if not len(frame):
        return frame, 0
    games = max(1, round(GAMES_MINIMUM * min(1.0, float(frame["gp"].max()) / 82)))
    frame = frame[frame["gp"] >= games].copy()
    per = {k: frame[k] / frame["gp"] for k in ("points", "reb", "ast", "stl", "blk", "minutes")}
    keep = pd.Series(True, index=frame.index)
    for stat, value, strict in averages:
        keep &= per[stat] > value if strict else per[stat] >= value
    if doubles:
        keep &= sum((per[k] >= 10).astype(int) for k in ("points", "reb", "ast", "stl", "blk")) >= doubles
    if age:
        keep &= frame["age"] < age
    if rookies:
        keep &= frame["experience"] == 1
    out = frame[keep].assign(ppg=per["points"][keep], rpg=per["reb"][keep], apg=per["ast"][keep])
    return out, games


def answer(db, english: str, every_season: bool, named: str | None = None) -> Fact | None:
    """every_season: no season named and nothing meaning "now" (season_span._unnamed); named: the season the model read."""
    averages, doubles, age, rookies, words = _conditions(english)
    if not (averages or doubles):
        return None  # no condition read: the usual way answers it
    seasons = [named] if named else [x for x in sorted(chat_seasons()[0]) if x <= scope().season] if every_season else [scope().season]
    parts, minimum = [], {}
    for season in seasons:
        with use_scope(season):
            rows, minimum[season] = _season_rows(db, averages, doubles, age, rookies)
            if len(rows):
                teams = data.team_list(db)["full_name"]
                parts.append(rows.assign(season=season, club=rows["team"].map(teams), player_id=rows.index))
    span = seasons[0] if len(seasons) == 1 else f"{seasons[0]} to {seasons[-1]}"
    what = " who " + " and ".join(words) if words else ""
    plan = [f"Seasons: {span}" + (", each team's season counted on its own" if len(seasons) > 1 else ""),
            f"Players{what}, with at least {minimum[seasons[-1]]} games (the leaderboard minimum; in proportion for an unfinished season)",
            "Counted for the team each player ended the season with", "Teams ranked by how many of their players qualify"]
    if not parts:
        return Fact(f"Players{what}, {span}", f"No qualified player{what} in {span}.", "", plan=plan)
    every = pd.concat(parts)
    every["strength"] = every["ppg"] + every["rpg"] + every["apg"]
    counts = every.groupby(["club", "season"]).size().sort_values(ascending=False)
    line = lambda r: f"{r['full_name']} ({r['ppg']:.1f} points, {r['rpg']:.1f} rebounds, {r['apg']:.1f} assists)"  # noqa: E731
    label = lambda club, season: f"the {club}" + (f" ({season})" if len(seasons) > 1 else "")  # noqa: E731
    top = int(counts.iloc[0])
    if top == 1:
        best = every.sort_values("strength", ascending=False).head(5)
        answer = (f"No team had more than one qualified player{what} in {span}: {len(every)} {'player' if len(every) == 1 else 'players'} did it, each on a different team. "
                  + ("The top five by points, rebounds and assists together: " if len(every) > 5 else "All of them, best first: ") + "; ".join(f"{line(r)}, {label(r['club'], r['season'])}" for _, r in best.iterrows()) + ".")
        table_rows = [[k, r["full_name"], r["club"], r["season"], f"{r['ppg']:.1f}", f"{r['rpg']:.1f}", f"{r['apg']:.1f}"] for k, (_, r) in enumerate(best.iterrows(), 1)]
        ids, id_seasons = [int(i) for i in best["player_id"]], list(best["season"])
    else:
        leaders = [k for k, v in counts.items() if v == top]
        said = []
        for club, season in leaders[:3]:
            players = every[(every["club"] == club) & (every["season"] == season)].sort_values("ppg", ascending=False)
            said.append(f"{label(club, season)} had {top}: " + ", ".join(line(r) for _, r in players.iterrows()))
        answer = "; ".join(said)
        answer = answer[0].upper() + answer[1:] + f". That is the most of any team{' season from ' + span if len(seasons) > 1 else ' in ' + span}."
        rest = [(k, v) for k, v in counts.items() if k not in leaders][:5]
        if rest:
            answer += " Next: " + ", ".join(f"{label(c, s)} {v}" for (c, s), v in rest) + "."
        if len(leaders) > 3:
            answer += f" {len(leaders) - 3} more team seasons also had {top}."
        shown = every.set_index(["club", "season"]).loc[[k for k in counts.index[:8]]].reset_index()
        table_rows = [[k, r["full_name"], r["club"], r["season"], f"{r['ppg']:.1f}", f"{r['rpg']:.1f}", f"{r['apg']:.1f}"] for k, (_, r) in enumerate(shown.iterrows(), 1)]
        ids, id_seasons = [int(i) for i in shown["player_id"]][:12], list(shown["season"])[:12]
    table = {"columns": ["#", "Player", "Team", "Season", "Points", "Rebounds", "Assists"], "rows": table_rows}
    return Fact(f"Teams by players{what}, {span}", answer, "", "league", ids, [], table, plan, id_seasons=id_seasons)
