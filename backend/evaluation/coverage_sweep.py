"""Coverage sweep of the live chat (development data, written 2026-12-17; not a test set).

Every stored statistic in the common question forms (one value, leader, two players compared, closest to a player,
team value and ranking, filters, splits) plus teammates and opponent matchups, asked of the running back end.
A one-value question is checked against the database; every answer is triaged by signs of failure
(declined, "the sources do not ...", no number, an error).

    python -m evaluation.coverage_sweep [--only FORM] [--limit N] > out.txt
Writes evaluation/results/coverage_sweep_<date>.jsonl.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import sys
import time
from pathlib import Path

import httpx

sys.stdout.reconfigure(encoding="utf-8")

URL = "http://localhost:8002/ask"

# How people name each statistic (player keys, then team-only keys).
P_WORDS = {
    "points": "points per game", "rebounds": "rebounds per game", "assists": "assists per game", "steals": "steals per game",
    "blocks": "blocks per game", "turnovers": "turnovers per game", "fouls": "fouls per game", "minutes": "minutes per game",
    "fgm": "field goals made per game", "fga": "FGA", "fg_pct": "field goal percentage", "tpm": "threes made per game",
    "tpa": "three-point attempts per game", "three_pct": "3P%", "ftm": "free throws made per game", "fta": "free throw attempts per game",
    "ft_pct": "free throw percentage", "ts": "TS%", "efg": "effective field goal percentage", "oreb": "offensive rebounds per game",
    "dreb": "defensive rebounds per game", "usg_pct": "usage rate", "ast_to": "assist to turnover ratio", "ast_pct": "assist percentage",
    "oreb_pct": "offensive rebound percentage", "dreb_pct": "defensive rebound percentage", "reb_pct": "rebound percentage",
    "tov_pct": "turnover percentage", "off_rating": "offensive rating", "def_rating": "defensive rating", "net_rating": "net rating",
    "pie": "PIE", "plus_minus": "plus-minus", "game_score": "game score", "double_doubles": "double-doubles", "triple_doubles": "triple-doubles",
    "defended_fg_pct": "opponent field goal percentage when he defends", "defended_fg_diff": "defended field goal difference",
    "overall_score": "overall score", "offense_score": "offense score", "defense_score": "defense score",
    "games": "games played", "height": "height", "weight": "weight", "age": "age", "experience": "years of experience",
}
T_WORDS = {
    "wins": "wins", "losses": "losses", "points": "points per game", "opp_points": "points allowed per game", "margin": "average margin",
    "pace": "pace", "off_rating": "offensive rating", "def_rating": "defensive rating", "net_rating": "net rating", "ts": "true shooting",
    "efg": "effective field goal percentage", "three_pct": "three-point percentage", "three_rate": "three-point attempt rate",
    "ft_rate": "free throw rate", "tov_pct": "turnover percentage", "oreb_pct": "offensive rebound percentage",
    "opp_three_pct": "opponent three-point percentage", "opp_efg": "opponent effective field goal percentage",
    "forced_tov": "forced turnovers per game", "opp_oreb": "offensive rebounds allowed per game", "opp_reb": "rebounds allowed per game",
    "close": "close games", "rebounds": "rebounds per game", "assists": "assists per game", "steals": "steals per game", "blocks": "blocks per game",
    "turnovers": "turnovers per game", "fouls": "fouls per game", "tpm": "threes made per game", "tpa": "three-point attempts per game",
    "fta": "free throw attempts per game", "ftm": "free throws made per game", "ft_pct": "free throw percentage", "fg_pct": "field goal percentage",
    "oreb": "offensive rebounds per game", "dreb": "defensive rebounds per game",
}
PLAYERS = ["Devin Booker", "Nikola Jokic", "Jayson Tatum", "Victor Wembanyama", "Cade Cunningham", "Anthony Edwards"]
TEAMS = ["Suns", "Celtics", "Thunder", "Knicks", "Spurs", "Nuggets"]


def questions() -> list[dict]:
    out: list[dict] = []
    add = lambda form, q, **k: out.append({"form": form, "q": q, **k})  # noqa: E731
    for i, (key, w) in enumerate(P_WORDS.items()):
        p, p2 = PLAYERS[i % len(PLAYERS)], PLAYERS[(i + 1) % len(PLAYERS)]
        add("player_value", f"What is {p}'s {w} this season?", stat=key, player=p)
        add("player_leader", f"Who has the highest {w} this season?" if key not in ("turnovers", "fouls", "def_rating", "defended_fg_pct") else f"Who has the lowest {w} this season?", stat=key)
        if i % 2 == 0:
            add("compare_two", f"Compare {p} and {p2} in {w}", stat=key)
        if i % 3 == 0:
            add("closest", f"Who is closest to {p} in {w}?", stat=key)
    for i, (key, w) in enumerate(T_WORDS.items()):
        t = TEAMS[i % len(TEAMS)]
        add("team_value", f"What is the {t}' {w} this season?", stat=key)
        low = key in ("losses", "opp_points", "def_rating", "turnovers", "fouls", "tov_pct", "opp_three_pct", "opp_efg", "opp_oreb", "opp_reb")
        add("team_leader", f"Which team has the {'fewest' if key in ('losses', 'turnovers', 'fouls') else 'lowest' if low else 'most' if key in ('wins', 'close') else 'best'} {w} this season?", stat=key)
        if i % 3 == 0:
            add("team_compare", f"{t} vs {TEAMS[(i + 1) % len(TEAMS)]} {w} this season", stat=key)
    for q in [  # filters, splits, stretches
        "Which guards have a usage rate over 30% this season?", "Centers who shoot over 35% from three this season",
        "Rookies with the most assists per game this season", "Players under 25 with the best net rating this season",
        "Booker's points per game at home and on the road", "Jokic's rebounds against the Lakers this season",
        "Tatum in his last 10 games", "Edwards' scoring in December 2025", "Cunningham's assists in the playoffs",
        "Who scored the most points in the fourth quarter this season?", "Who has the best clutch field goal percentage?",
        "Which team allows the fewest points in the paint?", "Suns record in close games this season",
        "How many 40-point games did Booker have this season?", "Best three-point shooting team on the road",
    ]:
        add("filter_split", q)
    for q in [  # teammates and opponent matchups
        "Who is Booker's best teammate pairing?", "How do the Suns do when Booker and Durant play together?",
        "Best two-man duos in the league this season", "Which Celtics pair has the best net rating?",
        "Who guards Jokic best?", "How does Wembanyama score against Jokic?", "Who did Booker score the most against when guarded?",
        "Which defender held Tatum to the lowest field goal percentage?", "Jokic matchups against Embiid",
        "Edwards against the Thunder this season", "Who are Cunningham's teammates?", "Who does Tatum score best against?",
        "Best five-man lineup for the Knicks", "Which defenders did Curry face most?", "Booker vs Edwards head to head",
    ]:
        add("matchup_teammate", q)
    return out


FAIL = re.compile(r"(?:sources?|database|data) (?:do(?:es)? not|don't|did not) (?:contain|provide|include|give|have|list|show)|not (?:in|found in) the sources|"
                  r"cannot be (?:determined|answered|calculated)|no data|not available|unable to|no player had|no team had|isn't recorded|is not recorded", re.I)


def expected_values() -> dict[tuple[str, str], str]:
    """The one-value answers, from the database: (player, stat) -> the number as the site shows it."""
    from app.db import SessionLocal
    from app.services import query_executor as qe
    from app.services.stat_query import StatQuery
    db, out = SessionLocal(), {}
    for item in questions():
        if item["form"] != "player_value":
            continue
        s = StatQuery.model_validate({"answerable": True, "topic": "season", "entity": "player", "measure": {"stat": item["stat"], "basis": "per_game"}, "operation": "list"})
        try:
            values, _, measure, _ = qe.season_values(db, s, minimums=False)
            pid = qe._players(db, [item["player"]])[0]["player_id"]
            out[(item["player"], item["stat"])] = measure.show(values[pid])
        except Exception as e:  # noqa: BLE001
            out[(item["player"], item["stat"])] = f"?{type(e).__name__}"
    return out


def triage(item: dict, r: dict, want: str | None) -> str:
    a = r.get("answer") or ""
    if r.get("_error"):
        return "error"
    if r.get("provider") == "declined":
        return "declined"
    if r.get("provider") == "clarify":
        return "clarify"
    if FAIL.search(a):
        return "no_answer"
    if not re.search(r"\d", a):
        return "no_number"
    if want and not want.startswith("?"):
        bare = want.rstrip("%").lstrip("+")
        if bare not in a:
            return f"wrong_value(want {want})"
    if (r.get("confidence") or 0) <= 0.3:
        return "ok_low_confidence"
    return "ok"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--only")
    ap.add_argument("--limit", type=int)
    args = ap.parse_args()
    items = [i for i in questions() if not args.only or i["form"] == args.only][: args.limit]
    want = expected_values()
    path = Path(__file__).parent / "results" / f"coverage_sweep_{dt.date.today():%Y%m%d}.jsonl"
    counts: dict[str, dict[str, int]] = {}
    with path.open("w", encoding="utf-8") as f, httpx.Client(timeout=180) as http:
        for n, item in enumerate(items, 1):
            t = time.perf_counter()
            try:
                r = http.post(URL, json={"question": item["q"], "log": False}).json()
            except Exception as e:  # noqa: BLE001
                r = {"_error": repr(e)}
            w = want.get((item.get("player"), item.get("stat"))) if item["form"] == "player_value" else None
            verdict = triage(item, r, w)
            counts.setdefault(item["form"], {}).setdefault(verdict.split("(")[0], 0)
            counts[item["form"]][verdict.split("(")[0]] += 1
            row = {**item, "verdict": verdict, "provider": r.get("provider"), "intent": r.get("intent"), "confidence": r.get("confidence"),
                   "restated": (r.get("query") or {}).get("restated") if isinstance(r.get("query"), dict) else None,
                   "query": r.get("query"), "answer": r.get("answer"), "error": r.get("_error"), "s": round(time.perf_counter() - t, 1)}
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
            f.flush()
            print(f"[{n}/{len(items)}] {verdict:<22} {item['form']:<16} {item['q']}", flush=True)
    print("\nBy form:")
    for form, c in counts.items():
        print(f"  {form:<18} " + ", ".join(f"{k} {v}" for k, v in sorted(c.items(), key=lambda kv: -kv[1])))
    print(f"\nWritten to {path}")


if __name__ == "__main__":
    main()
