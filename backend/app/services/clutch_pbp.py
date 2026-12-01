"""Clutch time game by game, from the play-by-play (play_by_play.py).

NBA.com publishes clutch numbers as season totals only (player_part_stats, part "clutch"). Season totals
cannot be split into a player's odd and even games, which is what the similarity model learns from
(training/train_similarity.py), so clutch numbers are counted here again, one game at a time.

Clutch time, as NBA.com defines it: the last 5 minutes of the fourth quarter or of overtime, with the score
within 5 points. An event counts when the score before it was within 5 and the clock showed 5:00 or less.

Who is on the court is followed from the substitutions. NBA.com's rows do not say who starts a period, so a
player is taken to start it when his first row of the period is not his coming in; a player who starts a
period and is never named in it is missed (his minutes come out low, and the check below shows how often).

One row per player and game with clutch time:
  seconds        seconds on the court in clutch time
  game_seconds   seconds of clutch time in the game (the same for both teams)
  points, fgm, fga, tpm, tpa, ftm, fta, oreb, dreb, ast, stl, blk, tov, pf   his own, in clutch time
  team_plays     his team's plays (shots, 0.44 free throws, turnovers) while he was on, his own included
  plus_minus     the score change while he was on

scripts/build_clutch_games.py writes every season to data/clutch/ and checks the season totals against NBA.com's.
"""

from __future__ import annotations

from collections import defaultdict

CLUTCH_SECONDS = 300
MARGIN = 5
STATS = ["points", "fgm", "fga", "tpm", "tpa", "ftm", "fta", "oreb", "dreb", "ast", "stl", "blk", "tov", "pf"]
COLUMNS = ["game_id", "player_id", "team", "seconds", "game_seconds", *STATS, "team_plays", "plus_minus"]
# Rows that put a player on the court. Technical fouls are left out: a player on the bench can get one.
ON_COURT = {"shot", "free_throw", "rebound", "turnover", "steal", "block", "jump_ball", "violation"}


def _involved(e: dict) -> list[int]:
    """The players a row shows on the court (not the one coming in)."""
    out = []
    if e["player_id"] and (e["kind"] in ON_COURT or (e["kind"] == "foul" and e.get("personal")) or e["kind"] == "substitution"):
        if not (e["kind"] == "rebound" and e.get("team_rebound")):
            out.append(e["player_id"])
    for key in ("assist", "also"):
        if e.get(key):
            out.append(e[key]["player_id"])
    return out


def _starters(period_events: list[dict]) -> set[int]:
    """Players whose first row of the period is not their coming in."""
    seen, starters = set(), set()
    for e in period_events:
        if e["kind"] == "substitution" and e.get("sub_in"):
            seen.add(e["sub_in"]["player_id"])
        for pid in _involved(e):
            if pid not in seen:
                starters.add(pid)
                seen.add(pid)
    return starters


def _clutch_state(period: int, seconds: float, score: list[int]) -> bool:
    return period >= 4 and seconds <= CLUTCH_SECONDS and abs(score[0] - score[1]) <= MARGIN


def game_lines(parsed: dict, team_of: dict[int, int], home_team: int) -> list[dict]:
    """parsed: play_by_play.parse; team_of: player_id -> team id in this game. One row per player with clutch time."""
    events = parsed["events"]
    by_period = defaultdict(list)
    for e in events:
        by_period[e["period"]].append(e)
    lines: dict[int, dict] = {}
    game_seconds = 0.0

    def line(pid: int) -> dict:
        return lines.setdefault(pid, {"seconds": 0.0, **dict.fromkeys(STATS, 0), "team_plays": 0.0, "plus_minus": 0})

    for period in sorted(p for p in by_period if p >= 4):
        rows = by_period[period]
        on = _starters(rows)
        previous = next((e["score"] for e in reversed(events) if e["period"] < period), [0, 0])
        score, clock = list(previous), 720.0 if period == 4 else 300.0
        for e in rows:
            # the time since the last row, in the state the last row left (who was on, the score); only its part under 5:00
            if abs(score[0] - score[1]) <= MARGIN and (elapsed := min(clock, CLUTCH_SECONDS) - e["seconds"]) > 0:
                game_seconds += elapsed
                for pid in on:
                    line(pid)["seconds"] += elapsed
            clutch = _clutch_state(period, e["seconds"], score)
            if clutch:
                pid, team = e["player_id"], e["team"]
                if e["kind"] == "shot" and pid:
                    t = line(pid)
                    t["fga"] += 1
                    t["tpa"] += e["value"] == 3
                    if e["made"]:
                        t["fgm"] += 1
                        t["tpm"] += e["value"] == 3
                        t["points"] += e["value"]
                        if e.get("assist"):
                            line(e["assist"]["player_id"])["ast"] += 1
                elif e["kind"] == "free_throw" and pid:
                    t = line(pid)
                    t["fta"] += 1
                    t["ftm"] += e["made"]
                    t["points"] += e["made"]
                elif e["kind"] == "rebound" and pid and not e.get("team_rebound"):
                    line(pid)["oreb" if e["offensive"] else "dreb"] += 1
                elif e["kind"] in ("steal", "block") and pid:
                    line(pid)["stl" if e["kind"] == "steal" else "blk"] += 1
                elif e["kind"] == "turnover" and pid:
                    line(pid)["tov"] += 1
                elif e["kind"] == "foul" and e.get("personal"):
                    for who in (pid, (e.get("also") or {}).get("player_id")):
                        if who:
                            line(who)["pf"] += 1
                play = 1.0 if e["kind"] == "shot" or e["kind"] == "turnover" else 0.44 if e["kind"] == "free_throw" else 0.0
                if play and team:
                    for other in on:
                        if team_of.get(other) == team:
                            line(other)["team_plays"] += play
                if e["score"] != score:
                    change = (e["score"][1] - score[1]) - (e["score"][0] - score[0])  # home minus away
                    for other in on:
                        side = 1 if team_of.get(other) == home_team else -1
                        line(other)["plus_minus"] += side * change
            if e["kind"] == "substitution":
                if e["player_id"]:
                    on.discard(e["player_id"])
                if e.get("sub_in"):
                    on.add(e["sub_in"]["player_id"])
            for pid in _involved(e):  # someone the substitutions missed is on the court after all
                if e["kind"] != "substitution":
                    on.add(pid)
            score, clock = list(e["score"]), e["seconds"]
    out = []
    for pid, t in lines.items():
        if pid in team_of and (t["seconds"] > 0 or any(t[s] for s in STATS)):
            out.append({"game_id": parsed["game_id"], "player_id": pid, "team": team_of[pid], **t, "game_seconds": game_seconds})
    return out
