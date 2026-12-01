"""Every event of a game, from NBA.com's play-by-play (stats.nba.com, PlayByPlayV3).

The full play-by-play of three seasons (about 4,000 games, two million events) does not fit in the free
database, so each game is kept as one compressed file in data/pbp/<game id>.json.gz (git-ignored), exactly
as NBA.com sent it. A game that is not there yet is fetched the first time its page asks for it;
scripts/download_pbp.py fetches them all in advance.

NBA.com's rows, and how they are read:
  Made Shot / Missed Shot   a field goal; shotValue 2 or 3; the assist is only in the text, "(Haliburton 1 AST)"
  Free Throw                made unless the text starts with "MISS"
  Rebound                   offensive when the last missed shot or free throw was by the same team;
                            a team rebound has the team's id as personId
  ''  (no type)             a steal ("STEAL") or a block ("BLOCK"), same actionNumber as the turnover or miss
  Turnover, Foul            a personal foul carries its count, "(P2.T3)", or "(P2)" for an offensive foul; technicals
                            (Technical, Flopping, Defense 3 Second) can carry one too and are not personal fouls;
                            a Double Personal is one row with a personal foul for a player of each team
  Substitution              personId is the player going out; the one coming in is only named, "SUB: Niang FOR Allen"
  Timeout, Jump Ball, Violation, period (start / end), and a few rarer ones
Names in the text are matched to the game's box score, team by team: surname, or the first letters of the first name and
the surname when two teammates share one ("Ja. Green", "Je. Green").
"""

from __future__ import annotations

import gzip
import json
import re
import time
import unicodedata
from pathlib import Path

PBP_DIR = Path(__file__).resolve().parents[3] / "data" / "pbp"
TRIES = 3

ASSIST = re.compile(r"\(([^()]+?) \d+ AST\)")
SUB = re.compile(r"SUB: (.+?) FOR ")
DOUBLE = re.compile(r"- (.+?) \(\d+ PF\), (.+?) \(\d+ PF\)")  # "Double Personal - Holiday (1 PF), Tucker (2 PF)"
PERSONAL = re.compile(r"\(P\d+[.)]")
NOT_PERSONAL = ("Technical", "Flopping", "Defense 3 Second")  # technicals, though some carry a count
SUFFIX = re.compile(r"\s+(Jr\.?|Sr\.?|II|III|IV)$")
CLOCK = re.compile(r"PT(\d+)M([\d.]+)S")
KINDS = {"Made Shot": "shot", "Missed Shot": "shot", "Free Throw": "free_throw", "Rebound": "rebound", "Turnover": "turnover", "Foul": "foul",
         "Substitution": "substitution", "Timeout": "timeout", "Jump Ball": "jump_ball", "Violation": "violation", "period": "period"}
BOX_FIELDS = ["points", "fgm", "fga", "tpm", "tpa", "ftm", "fta", "oreb", "dreb", "reb", "ast", "stl", "blk", "tov", "pf"]


class NotAvailable(Exception):
    """Not downloaded yet, and NBA.com did not answer."""


def path_of(game_id: str) -> Path:
    return PBP_DIR / f"{game_id}.json.gz"


def fetch(game_id: str) -> dict:
    """NBA.com's rows for one game, as {"columns": [...], "data": [[...], ...]}."""
    from nba_api.stats.endpoints import playbyplayv3

    error = None
    for attempt in range(TRIES):
        try:
            frame = playbyplayv3.PlayByPlayV3(game_id=game_id, timeout=30).get_data_frames()[0]
            if frame.empty:
                raise ValueError("no rows")
            return json.loads(frame.to_json(orient="split", index=False))
        except Exception as caught:  # noqa: BLE001 - the API throttles, times out and loses DNS now and then
            error = caught
            time.sleep(2 * (attempt + 1))
    raise NotAvailable(f"NBA.com did not send the play-by-play of game {game_id} ({type(error).__name__}).")


def raw(game_id: str, download: bool = True) -> dict:
    path = path_of(game_id)
    if path.exists():
        return json.loads(gzip.decompress(path.read_bytes()))
    if not download:
        raise NotAvailable(f"The play-by-play of game {game_id} is not downloaded.")
    found = fetch(game_id)
    PBP_DIR.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".tmp")
    temporary.write_bytes(gzip.compress(json.dumps(found, separators=(",", ":")).encode("utf-8")))
    temporary.replace(path)  # never a half-written file
    return found


def plain(name: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", name) if not unicodedata.combining(c)).lower().replace(".", "").strip()


def _seconds(clock: str) -> float:
    found = CLOCK.fullmatch(clock or "")
    return int(found[1]) * 60 + float(found[2]) if found else 0.0


def _shown(seconds: float) -> str:
    """10:29 as the scoreboard shows it; tenths in the last minute (24.5), as NBA.com does."""
    whole = int(seconds)
    if seconds >= 60 or seconds == whole:
        return f"{whole // 60}:{whole % 60:02d}"
    return f"{seconds:.1f}"


def _number(value) -> int | None:
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def parse(found: dict, game: dict) -> dict:
    """Events in order, with players resolved to the site's ids, and totals checked against the box score.

    game: game_service.get_game (teams: away first, then home; players with nba_player_id)."""
    columns = found["columns"]
    away, home = game["teams"]
    side_of = {"h": home["nba_team_id"], "v": away["nba_team_id"]}
    people = {p["nba_player_id"]: p for p in game["players"]}
    # Names as the text writes them, per team: surname, and initial + surname for two players of one surname.
    names: dict[int, dict[str, int | None]] = {away["nba_team_id"]: {}, home["nba_team_id"]: {}}

    def learn(team: int, nba_id: int, short: str) -> None:
        if team not in names:
            return
        short = plain(short)
        surname = short.split(" ", 1)[1] if re.match(r"^\w+ ", short) and len(short.split(" ", 1)[0]) <= 2 else short
        for key in {surname, short}:
            if names[team].get(key, nba_id) != nba_id:
                names[team][key] = None  # two players: the surname alone is not enough
            else:
                names[team][key] = nba_id

    rows = [dict(zip(columns, r)) for r in found["data"]]
    for r in rows:
        if r["personId"] in people and r["playerNameI"]:
            learn(people[r["personId"]]["nba_team_id"], r["personId"], r["playerNameI"])
    for p in game["players"]:  # players named only in assists and substitutions
        first, _, rest = p["full_name"].partition(" ")
        rest = SUFFIX.sub("", rest)  # "Butler" for Jimmy Butler III, "Porter" for Craig Porter Jr.
        if rest:
            for key in (plain(rest), *(plain(f"{first[:k]} {rest}") for k in (1, 2, 3))):  # "Ja. Green" and "Je. Green"
                names[p["nba_team_id"]].setdefault(key, p["nba_player_id"])

    def named(team: int | None, text: str) -> dict | None:
        nba_id = names.get(team, {}).get(plain(text))
        person = people.get(nba_id)
        return {"player_id": person["player_id"], "nba_player_id": nba_id, "name": person["full_name"]} if person else None

    events, unresolved = [], 0
    score = [0, 0]
    last_miss_team = None
    for r in rows:
        kind = KINDS.get(r["actionType"]) or ("steal" if "STEAL" in r["description"] else "block" if "BLOCK" in r["description"] else "other")
        team = side_of.get(r["location"]) if r["location"] in side_of else (r["teamId"] or None)
        person = people.get(r["personId"])
        home_score, away_score = _number(r["scoreHome"]), _number(r["scoreAway"])
        if home_score is not None and away_score is not None and r["scoreHome"] != "":
            score = [away_score, home_score]
        seconds = _seconds(r["clock"])
        event = {"n": r["actionNumber"], "period": r["period"], "clock": _shown(seconds), "seconds": seconds, "kind": kind, "subtype": r["subType"] or None,
                 "team": team, "side": "home" if team == home["nba_team_id"] else "away" if team == away["nba_team_id"] else None,
                 "player_id": person["player_id"] if person else None, "nba_player_id": r["personId"] if person else None, "name": person["full_name"] if person else None,
                 "score": list(score), "text": r["description"]}
        if kind == "shot":
            event |= {"made": r["actionType"] == "Made Shot", "value": int(r["shotValue"] or 2), "distance": r["shotDistance"], "x": r["xLegacy"], "y": r["yLegacy"]}
            if event["made"] and (m := ASSIST.search(r["description"])):
                event["assist"] = named(team, m[1])
                unresolved += event["assist"] is None
        elif kind == "free_throw":
            event["made"] = not r["description"].startswith("MISS")
        elif kind == "rebound":
            event["offensive"] = last_miss_team == team
            event["team_rebound"] = person is None
        elif kind == "foul":
            event["personal"] = not any(t in (r["subType"] or "") for t in NOT_PERSONAL) and bool(PERSONAL.search(r["description"]))
            if r["subType"] == "Double Personal" and (m := DOUBLE.search(r["description"])):  # a personal foul on each side
                other = away["nba_team_id"] if team == home["nba_team_id"] else home["nba_team_id"]
                event["personal"], event["also"] = True, named(other, m[2])
                unresolved += event["also"] is None
        elif kind == "substitution" and (m := SUB.search(r["description"])):
            event["sub_in"] = named(team, m[1])
            unresolved += event["sub_in"] is None
        if kind in ("shot", "free_throw"):
            last_miss_team = None if event["made"] else team
        elif kind in ("rebound", "turnover"):
            last_miss_team = None
        events.append(event)
    totals = player_totals(events)
    return {"game_id": game["game_id"], "events": events, "totals": totals, "check": check(totals, game["players"]), "unresolved_names": unresolved}


def player_totals(events: list[dict]) -> dict[int, dict]:
    """Box-score lines added up from the events, by the site's player id."""
    out: dict[int, dict] = {}

    def line(player_id):
        return out.setdefault(player_id, dict.fromkeys(BOX_FIELDS, 0))

    for e in events:
        pid = e["player_id"]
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
        elif e["kind"] == "rebound" and pid:
            t = line(pid)
            t["reb"] += 1
            t["oreb" if e["offensive"] else "dreb"] += 1
        elif e["kind"] in ("steal", "block") and pid:
            line(pid)["stl" if e["kind"] == "steal" else "blk"] += 1
        elif e["kind"] == "turnover" and pid:
            line(pid)["tov"] += 1
        elif e["kind"] == "foul" and e["personal"]:
            for who in (pid, (e.get("also") or {}).get("player_id")):
                if who:
                    line(who)["pf"] += 1
    return out


CHECKED = ["points", "fgm", "fga", "tpm", "tpa", "ftm", "fta", "reb", "ast", "stl", "blk", "tov", "pf"]


def check(totals: dict[int, dict], players: list[dict]) -> dict:
    """The play-by-play against the box score, number by number: how many agree, and where they do not."""
    agree, differences = 0, []
    for p in players:
        mine = totals.get(p["player_id"], dict.fromkeys(BOX_FIELDS, 0))
        for field in CHECKED:
            if mine[field] == (p.get(field) or 0):
                agree += 1
            else:
                differences.append({"player_id": p["player_id"], "name": p["full_name"], "field": field, "play_by_play": mine[field], "box_score": p.get(field) or 0})
    return {"numbers": agree + len(differences), "agree": agree, "differences": differences}
