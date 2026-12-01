"""Single plays and the flow of every game, from the play-by-play (play_by_play.py).

The box scores say how many points a player scored, not when. The play-by-play says when, and with the score at
that moment, which is what questions about single plays need: buzzer-beaters, game-winners, go-ahead and tying
shots, the last shot, the longest shots, and-ones, comebacks, blown leads, lead changes, runs, technical and
flagrant fouls and ejections. scripts/build_plays.py reads every downloaded game once (part 26's files) and writes
two small files per season to data/plays/ (git-ignored, like the play-by-play):

  <season>_plays.csv.gz  one row per made field goal and free throw, per miss in the last two minutes of the fourth
                         quarter or overtime or in the last 3 seconds of any period, and per technical foul, flagrant
                         foul and ejection of a player
  <season>_games.csv.gz  one row per team and game: the final score, the largest lead and deficit, lead changes,
                         times tied and the longest run of unanswered points

The definitions, said in every answer that uses them (play_facts.py):
  buzzer-beater   a made field goal with 1.0 second or less on the clock, the last shot of its period
  go-ahead        a made shot or free throw that put the team in front (from tied or behind)
  lead for good   the winning team's last go-ahead score: after it the team never trailed or was tied again
  game-winner     a lead-for-good field goal in the last 24 seconds of the game (a question may name another window)
  forced overtime the tying score that ended the fourth quarter (or an overtime) level
  and-one         a made field goal followed, at the same moment, by one free throw ("1 of 1") of the same player
  lead changes    the times the team in front changed, ties in between included (NBA.com's count)
  times tied      the times the score became level after the first basket
  run             points scored by one team in a row, without the other scoring
Rows are counted from NBA.com's own events, so a score that a replay review later took away is counted as NBA.com
listed it.
"""

from __future__ import annotations

import re
from pathlib import Path

import pandas as pd

from app.services.cache import cached

PLAYS_DIR = Path(__file__).resolve().parents[3] / "data" / "plays"
BUZZER_SECONDS = 1.0
WINNER_SECONDS = 24.0
CRUNCH_SECONDS = 120.0  # misses are kept in the last two minutes of the fourth quarter and overtime
END_SECONDS = 3.0  # and in the last seconds of every period (missed buzzer-beaters)
TECHNICAL = ("Technical", "Double Technical")  # unsportsmanlike technicals, the ones counted against a player
FLAGRANT = ("Flagrant Type 1", "Flagrant Type 2")
START = re.compile(r"\((\d{1,2}):(\d{2}) (AM|PM)")
DOUBLE_TECHNICAL = re.compile(r"Double Technical - (.+?), (.+?) \(")

PLAY_COLUMNS = ["game_id", "kind", "date", "start", "n", "period", "seconds", "last_period", "team", "opp", "home", "won", "player_id", "name",
                "event", "subtype", "made", "value", "distance", "assist_id", "own_before", "opp_before", "own_after", "opp_after",
                "go_ahead", "tying", "for_good", "buzzer", "forced_ot", "and_one", "first_fg", "team_last_shot", "game_last_shot", "text"]
GAME_COLUMNS = ["game_id", "kind", "date", "start", "team", "opp", "home", "won", "points", "opp_points", "periods",
                "largest_lead", "largest_deficit", "lead_changes", "times_tied", "longest_run", "opp_longest_run"]
FLAGS = ["go_ahead", "tying", "for_good", "buzzer", "forced_ot", "and_one", "first_fg", "team_last_shot", "game_last_shot"]


def _start_minutes(events: list[dict]) -> int | None:
    """The tip-off, as minutes after midnight Eastern time ("Start of 1st Period (7:12 PM EST)")."""
    for e in events:
        if e["kind"] == "period" and (m := START.search(e["text"] or "")):
            hour = int(m[1]) % 12 + (12 if m[3] == "PM" else 0)
            return hour * 60 + int(m[2])
    return None


def _surname(name: str) -> str:
    from app.services.play_by_play import SUFFIX, plain
    return plain(SUFFIX.sub("", name)).split(" ")[-1]


def game_rows(parsed: dict, game: dict, kind: str, day: str) -> tuple[list[dict], list[dict]]:
    """parsed: play_by_play.parse of one game; game: its teams (away first) and players. Returns (plays, two game rows)."""
    away, home = game["teams"][0]["nba_team_id"], game["teams"][1]["nba_team_id"]
    events = parsed["events"]
    last_period = max((e["period"] for e in events), default=4)
    start = _start_minutes(events)
    team_of = {p["player_id"]: p["nba_team_id"] for p in game["players"]}
    name_of = {p["player_id"]: p["full_name"] for p in game["players"]}
    by_surname: dict[str, list[int]] = {}
    for pid, name in name_of.items():
        by_surname.setdefault(_surname(name), []).append(pid)

    score = [0, 0]  # away, home: the score before the row
    lead_changes = times_tied = last_sign = 0
    largest = {away: 0, home: 0}
    run_team, run_points, longest = None, 0, {away: 0, home: 0}
    shots: list[dict] = []  # every field goal and free throw, in order
    others: list[dict] = []  # technical and flagrant fouls, ejections
    for e in events:
        before, after = list(score), list(e["score"])
        team = e["team"]
        if e["kind"] in ("shot", "free_throw") and team in (home, away) and e["player_id"]:
            i = 1 if team == home else 0
            row = {"n": e["n"], "period": e["period"], "seconds": e["seconds"], "team": team, "opp": away if team == home else home, "home": team == home,
                   "player_id": e["player_id"], "name": e["name"], "event": "fg" if e["kind"] == "shot" else "ft", "subtype": e["subtype"] or "",
                   "made": bool(e["made"]), "value": e.get("value", 1) if e["kind"] == "shot" else 1, "distance": e.get("distance") if e["kind"] == "shot" else None,
                   "assist_id": (e.get("assist") or {}).get("player_id"), "own_before": before[i], "opp_before": before[1 - i], "own_after": after[i], "opp_after": after[1 - i],
                   "text": e["text"] or ""}
            row["go_ahead"] = row["made"] and row["own_before"] <= row["opp_before"] and row["own_after"] > row["opp_after"]
            row["tying"] = row["made"] and row["own_before"] < row["opp_before"] and row["own_after"] == row["opp_after"]
            shots.append(row)
        elif e["kind"] == "foul" and (e["subtype"] in TECHNICAL or e["subtype"] in FLAGRANT):
            event = "technical" if e["subtype"] in TECHNICAL else "flagrant"
            players = [e["player_id"]] if e["player_id"] else []
            if e["subtype"] == "Double Technical" and (m := DOUBLE_TECHNICAL.search(e["text"] or "")):
                players = [found[0] for who in (m[1], m[2]) if len(found := by_surname.get(_surname(who), [])) == 1] or players
            for pid in dict.fromkeys(players):
                if pid in team_of:
                    others.append({"n": e["n"], "period": e["period"], "seconds": e["seconds"], "player_id": pid, "event": event, "subtype": e["subtype"], "text": e["text"] or ""})
        elif "Ejection" in (e["text"] or "") and e["player_id"] in team_of:
            others.append({"n": e["n"], "period": e["period"], "seconds": e["seconds"], "player_id": e["player_id"], "event": "ejection", "subtype": e["subtype"] or "", "text": e["text"] or ""})
        if after != before:
            gained_home, gained_away = after[1] - before[1], after[0] - before[0]
            lead = after[1] - after[0]  # home minus away
            sign = (lead > 0) - (lead < 0)
            if sign == 0 and before[1] != before[0] and (gained_home > 0 or gained_away > 0):
                times_tied += 1
            if sign and last_sign and sign != last_sign:
                lead_changes += 1
            last_sign = sign or last_sign
            largest[home], largest[away] = max(largest[home], lead), max(largest[away], -lead)
            if gained_home > 0 or gained_away > 0:
                scorer, gained = (home, gained_home) if gained_home > 0 else (away, gained_away)
                run_points = run_points + gained if scorer == run_team else gained
                run_team = scorer
                longest[scorer] = max(longest[scorer], run_points)
            score = after

    final = score
    winner = home if final[1] > final[0] else away if final[0] > final[1] else None
    for row in shots:
        row["for_good"] = row["buzzer"] = row["forced_ot"] = row["and_one"] = row["first_fg"] = row["team_last_shot"] = row["game_last_shot"] = False
    ahead = [r for r in shots if r["go_ahead"] and r["team"] == winner]
    if ahead:
        ahead[-1]["for_good"] = True
    fgs = [r for r in shots if r["event"] == "fg"]
    made = [r for r in fgs if r["made"]]
    if made:
        made[0]["first_fg"] = True
    for period in {r["period"] for r in fgs}:  # the period's last field goal attempt, made, in its last second
        last = [r for r in fgs if r["period"] == period][-1]
        last["buzzer"] = last["made"] and last["seconds"] <= BUZZER_SECONDS
    for period in range(4, last_period):  # a period that ended level, with another one to play
        scored = [r for r in shots if r["made"] and r["period"] == period]
        if scored and scored[-1]["tying"]:
            scored[-1]["forced_ot"] = True
    for team in (home, away):
        own = [r for r in fgs if r["team"] == team]
        if own:
            own[-1]["team_last_shot"] = True
    if fgs:
        fgs[-1]["game_last_shot"] = True
    for k, r in enumerate(shots):  # and-ones: one free throw of the same player at the same moment, before the next field goal
        if r["event"] == "fg" and r["made"]:
            for later in shots[k + 1:]:
                if later["period"] != r["period"] or later["seconds"] != r["seconds"] or later["event"] == "fg":
                    break
                if later["player_id"] == r["player_id"] and "1 of 1" in later["subtype"]:
                    r["and_one"] = True
                    break

    common = {"game_id": parsed["game_id"], "kind": kind, "date": day, "start": start, "last_period": last_period}
    plays = []
    for r in shots:
        flagged = any(r[f] for f in FLAGS) or (r["distance"] or 0) >= 35
        keep = r["made"] or (r["seconds"] <= END_SECONDS) or (r["period"] >= 4 and r["seconds"] <= CRUNCH_SECONDS) or r["team_last_shot"]
        if keep:
            plays.append({**common, **r, "won": r["team"] == winner, "text": r["text"] if flagged or not r["made"] or r["period"] >= 4 and r["seconds"] <= CRUNCH_SECONDS else ""})
    for r in others:
        team = team_of[r["player_id"]]
        plays.append({**common, **r, "team": team, "opp": away if team == home else home, "home": team == home, "won": team == winner, "name": name_of.get(r["player_id"], ""),
                      "made": False, "value": 0, "distance": None, "assist_id": None, **dict.fromkeys(["own_before", "opp_before", "own_after", "opp_after"], None),
                      **dict.fromkeys(FLAGS, False)})
    games = []
    for team, opp, i in ((home, away, 1), (away, home, 0)):
        games.append({"game_id": parsed["game_id"], "kind": kind, "date": day, "start": start, "team": team, "opp": opp, "home": team == home, "won": team == winner,
                      "points": final[i], "opp_points": final[1 - i], "periods": last_period, "largest_lead": largest[team], "largest_deficit": largest[opp],
                      "lead_changes": lead_changes, "times_tied": times_tied, "longest_run": longest[team], "opp_longest_run": longest[opp]})
    return plays, games


# ------------------------------------------------------------------ reading the files back

def path_of(season: str, what: str) -> Path:
    return PLAYS_DIR / f"{season}_{what}.csv.gz"


def available(season: str) -> bool:
    return path_of(season, "plays").exists() and path_of(season, "games").exists()


def _read(season: str, what: str) -> pd.DataFrame:
    """One season's file, in small types (a season of plays is about 165,000 rows; the laptop the site runs on is short of memory)."""
    frame = pd.read_csv(path_of(season, what), dtype={"game_id": str})
    frame["date"] = pd.to_datetime(frame["date"])
    frame["game_id"] = frame["game_id"].astype("category")
    frame["kind"] = frame["kind"].fillna("").astype("category")
    small = {"period": "int8", "last_period": "int8", "periods": "int8", "value": "int8", "n": "int32", "team": "int64", "opp": "int64",
             "points": "int16", "opp_points": "int16", "largest_lead": "int16", "largest_deficit": "int16", "lead_changes": "int16", "times_tied": "int16",
             "longest_run": "int16", "opp_longest_run": "int16"}
    for column, kind in small.items():
        if column in frame:
            frame[column] = frame[column].astype(kind)
    for column in ("seconds", "distance", "start", "own_before", "opp_before", "own_after", "opp_after", "player_id", "assist_id"):
        if column in frame:
            frame[column] = frame[column].astype("float32") if column not in ("player_id", "assist_id") else frame[column].astype("float64")
    if what == "plays":
        frame["player_id"] = frame["player_id"].astype("int64")
        for column in ("name", "subtype", "event"):
            frame[column] = frame[column].fillna("").astype("category")
        frame["text"] = frame["text"].fillna("")
        for column in FLAGS + ["made", "home", "won"]:
            frame[column] = frame[column].astype(bool)
    return frame


def plays(season: str) -> pd.DataFrame:
    """Every kept play of a season (all kinds of games; filter on kind). Empty when not built."""
    return cached(("plays_rows", season), lambda: _read(season, "plays") if available(season) else pd.DataFrame(columns=PLAY_COLUMNS))


def games(season: str) -> pd.DataFrame:
    """The flow of every game of a season, one row per team (all kinds; filter on kind). Empty when not built."""
    return cached(("plays_games", season), lambda: _read(season, "games") if available(season) else pd.DataFrame(columns=GAME_COLUMNS))
