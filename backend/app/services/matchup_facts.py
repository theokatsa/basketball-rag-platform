"""One-on-one matchups from the tracking table player_matchups (live site, 2026-12-17).

    "Who guards Jokic best?"                          defenders of one player, fewest points per 100 possessions
    "Which defender held Tatum to the lowest FG%?"   defenders of one player, lowest field goal percentage
    "Who did Booker score the most against?"         defenders of one player, most points
    "Which defenders did Curry face most?"           defenders of one player, most possessions
    "Who does Tatum score best against?"             defenders of one player, most points per 100 possessions
    "Who does Wembanyama guard most?"                attackers one player guarded
    "Jokic matchups against Embiid"                  two players, each way

The model reads these as topic "other" (its prompt sends who-guards-whom to the platform), and a coverage sweep
found four of five declined. No season named: every regular season held, summed; a season named: that one.
Small samples are left out of the efficiency rankings (MIN_POSSESSIONS, MIN_SHOTS).
"""
from __future__ import annotations

import re

import pandas as pd
from sqlalchemy import text

from app.core.scope import chat_seasons
from app.services.cache import rows
from app.services.question_reader import Fact

MIN_POSSESSIONS = 40
MIN_SHOTS = 15
LIMIT = 8

DEFENCE = re.compile(r"\bguard(?:s|ed|ing)?\b|\bdefend(?:s|ed|ing|ers?)?\b|\bmatch[- ]?ups?\b|\bheld\b|\bfaced?\b|\bfaces\b"
                     r"|\b(?:score[sd]?|scoring|shoots?|shot) (?:the )?(?:most|best|worst|least)?\s*(?:points )?against\b|\btoughest (?:defenders?|covers?)\b", re.I)
TEAM_WORDS = re.compile(r"\bteams?\b|\blakers|celtics|knicks|thunder|nuggets|suns|spurs|warriors|bucks|heat|76ers|sixers|mavericks|clippers\b", re.I)


def wanted(english: str, players: list[str]) -> bool:
    """A matchup question: a player named and a word for guarding, or two players and "vs" or "against"."""
    if len(chat_seasons()[0]) < 1 or not players or re.search(r"\b(?:five|5|three|3)[- ]man\b|\blineups?\b|\bteammates?\b|\bduos?\b|\bpairs?\b", english, re.I):
        return False
    # "Booker's opponent field goal percentage when he defends", "compare Booker and Jokic in ...": a season statistic named
    # after defending, not who guarded whom (coverage sweep run 2, 2026-12-17)
    if re.search(r"\bcompare\b|\bwhen (?:he|she|they) (?:defends?|guards?)\b|\bwhen guarding\b|\bdefended (?:field goal|fg)|opponent(?:s'?)? (?:field goal|fg)|\bdefensive rating\b", english, re.I) \
            and not re.search(r"\bmatch[- ]?ups?\b|\bhead[- ]to[- ]head\b|\bguarded by\b|\bguarding each other\b|\bwho (?:guards|defends|held)\b|\bwhich defenders?\b", english, re.I):
        return False
    if len(players) >= 2:
        if re.search(r"\bmatch[- ]?ups?\b|\bguard|\bdefend|\bhead[- ]to[- ]head\b|\bscore[sd]? (?:on|against)\b|\bscoring (?:on|against)\b", english, re.I):
            return True
        # "Booker vs Edwards in points per game" compares two seasons' lines; "Jokic against Embiid" is the matchup
        return bool(re.search(r"\bvs\.?\b|\bversus\b|\bagainst\b", english, re.I)) and not re.search(
            r"per game|averag|percentage|%|\bstats?\b|\bseasons?\b|\bcareers?\b|\bcompare|rebounds|assists|steals|blocks|\bpoints\b", english, re.I)
    return bool(DEFENCE.search(english)) and not TEAM_WORDS.search(english.replace("guards", ""))


def _plain(s: str) -> str:
    import unicodedata
    return "".join(c for c in unicodedata.normalize("NFKD", s) if not unicodedata.combining(c)).lower()


def players_in(db, english: str) -> list[dict]:
    """The players the question names, in the order it names them ("Jokic against Embiid": Jokić first)."""
    from app.services.history_service import everyone
    from app.services.query_planner import find_players
    found = find_players(english, everyone(db).to_dict("records"), limit=3)
    low = _plain(english)
    at = lambda p: min([i for w in _plain(p["full_name"]).split() if (i := low.find(w)) >= 0] or [999])  # noqa: E731
    return sorted(found, key=at)


def _seasons(season: str | None) -> list[str]:
    held = sorted(chat_seasons()[0])
    return [season] if season in held else held


def _frame(db, seasons: list[str], column: str, ids: list[int]) -> pd.DataFrame:
    sql = text(f"""select off_player_id, def_player_id, sum(possessions) as poss, sum(points) as pts, sum(fgm) as fgm, sum(fga) as fga,
                   sum(tpm) as tpm, sum(tpa) as tpa, sum(games) as games
                   from player_matchups where season = any(:s) and {column} = any(:ids) group by 1, 2""")
    frame = pd.DataFrame(rows(db, sql, {"s": seasons, "ids": ids}))
    if frame.empty:
        return frame
    frame["per100"] = 100 * frame["pts"] / frame["poss"].where(frame["poss"] > 0)
    frame["fg_pct"] = 100 * frame["fgm"] / frame["fga"].where(frame["fga"] > 0)
    return frame


def _names(db, ids) -> dict[int, str]:
    found = rows(db, text("select id, full_name from players where id = any(:ids)"), {"ids": [int(i) for i in ids]})
    return {r["id"]: r["full_name"] for r in found}


def _line(r) -> str:
    fg = f", {int(r['fgm'])} of {int(r['fga'])} from the field ({r['fg_pct']:.1f}%)" if r["fga"] else ""
    return f"{r['poss']:.0f} possessions, {r['pts']:.0f} points ({r['per100']:.1f} per 100 possessions){fg}"


def _order(english: str, defender_side: bool) -> tuple[str, bool, str]:
    """(column, highest first, words) for a list of one player's matchups."""
    e = english.lower()
    if re.search(r"field goal|fg%?|shooting|percentage|shot", e):
        return "fg_pct", bool(re.search(r"\b(?:highest|best|most)\b", e)) and not re.search(r"\bheld\b|\blowest\b", e), "field goal percentage"
    if re.search(r"\b(?:face[ds]?|most often|most possessions|matched up (?:with|against) (?:the )?most|(?:guard|defend)(?:s|ed)? (?:him )?(?:the )?most)\b", e):
        return "poss", True, "possessions"
    if re.search(r"\b(?:score[sd]?|scoring|points) (?:the )?most\b|\bmost points\b", e):
        return "pts", True, "points"
    if re.search(r"\bscore[sd]? (?:the )?best\b|\beasiest\b", e):
        return "per100", True, "points per 100 possessions"
    return "per100", False, "points per 100 possessions"  # "guards him best", "held", "toughest"


def answer(db, english: str, players: list[dict], season: str | None = None) -> Fact | None:
    """players: [{"player_id", "full_name"}] in the order the question names them."""
    seasons = _seasons(season)
    label = seasons[0] if len(seasons) == 1 else f"{seasons[0]} to {seasons[-1]}"
    plan = [f"Seasons: {label}, regular season" + (", summed" if len(seasons) > 1 else ""), "From the tracking data: every possession one player guarded another"]
    if len(players) >= 2:
        a, b = players[0], players[1]
        frame = _frame(db, seasons, "off_player_id", [a["player_id"], b["player_id"]])
        if frame.empty:
            return None
        sides = []
        for x, y in ((a, b), (b, a)):
            hit = frame[(frame.off_player_id == x["player_id"]) & (frame.def_player_id == y["player_id"])]
            sides.append((x, y, hit.iloc[0] if len(hit) else None))
        if all(r is None for *_, r in sides):
            return Fact(f"{a['full_name']} and {b['full_name']}: matchups", f"{a['full_name']} and {b['full_name']} were not recorded guarding each other in {label}.", "",
                        "league", [a["player_id"], b["player_id"]], [], None, plan)
        text_ = " ".join(f"{x['full_name']} with {y['full_name']} guarding him: {_line(r)}." if r is not None else f"{y['full_name']} was not recorded guarding {x['full_name']}."
                         for x, y, r in sides)
        table = {"columns": ["Scorer", "Guarded by", "Possessions", "Points", "Per 100", "FG", "FG%"],
                 "rows": [[x["full_name"], y["full_name"], f"{r['poss']:.0f}", f"{r['pts']:.0f}", f"{r['per100']:.1f}", f"{int(r['fgm'])}-{int(r['fga'])}",
                           f"{r['fg_pct']:.1f}%" if r["fga"] else ""] for x, y, r in sides if r is not None]}
        return Fact(f"{a['full_name']} and {b['full_name']}: matchups, {label}", f"{label}, regular season. {text_}", "", "league",
                    [a["player_id"], b["player_id"]], [], table, plan)

    p = players[0]
    last = p["full_name"].split()[-1].lower()
    # "Who does Wembanyama guard most?": he is the defender; otherwise he is the scorer
    defender_side = bool(re.search(rf"\b(?:does|did|has|can)\s+(?:\w+\s+)?{re.escape(last)}\s+(?:guard|defend)", english.lower()))
    me, them = ("def_player_id", "off_player_id") if defender_side else ("off_player_id", "def_player_id")
    frame = _frame(db, seasons, me, [p["player_id"]])
    if frame.empty:
        return None
    column, highest, words = _order(english, defender_side)
    floor = frame[frame["fga"] >= MIN_SHOTS] if column == "fg_pct" else frame[frame["poss"] >= MIN_POSSESSIONS] if column == "per100" else frame
    floor = floor.dropna(subset=[column]).sort_values([column, "poss"], ascending=[not highest, False]).head(LIMIT)
    if floor.empty:
        return None
    names = _names(db, floor[them])
    who = "attackers he guarded" if defender_side else "defenders who guarded him"
    side = "highest" if highest else "lowest"
    lines = [f"{names.get(r[them], r[them])}: {_line(r)}" for _, r in floor.iterrows()]
    minimum = f" (at least {MIN_POSSESSIONS} possessions)" if column == "per100" else f" (at least {MIN_SHOTS} shots)" if column == "fg_pct" else ""
    plan += [f"Player: {p['full_name']}, as the {'defender' if defender_side else 'scorer'}", f"Ordered by: {words}, {side} first{minimum}"]
    table = {"columns": ["Scorer" if defender_side else "Defender", "Possessions", "Points", "Per 100", "FG", "FG%"],
             "rows": [[names.get(r[them], str(r[them])), f"{r['poss']:.0f}", f"{r['pts']:.0f}", f"{r['per100']:.1f}", f"{int(r['fgm'])}-{int(r['fga'])}",
                       f"{r['fg_pct']:.1f}%" if r["fga"] else ""] for _, r in floor.iterrows()]}
    answer_ = (f"{p['full_name']}, {label}, regular season: the {who}, by {words}, {side} first{minimum}. " + "; ".join(lines) + ".")
    return Fact(f"{p['full_name']}: {who}, {label}", answer_, "", f"player:{p['player_id']}", [p["player_id"], *[int(i) for i in floor[them]]], [], table, plan)
