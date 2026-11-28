from sqlalchemy import text

from app.services.cache import cached, rows
from app.core.scope import Scope, kind_of_game, scope

EAST = {"ATL", "BOS", "BKN", "CHA", "CHI", "CLE", "DET", "IND", "MIA", "MIL", "NYK", "ORL", "PHI", "TOR", "WAS"}
COUNTS = ["points", "opponent_points", "fgm", "fga", "tpm", "tpa", "ftm", "fta", "oreb", "dreb", "reb", "ast", "stl", "blk", "tov", "pf"]
GAME_SCORE = "(b.points + 0.4 * b.fgm - 0.7 * b.fga - 0.4 * (b.fta - b.ftm) + 0.7 * b.oreb + 0.3 * b.dreb + b.stl + 0.7 * b.ast + 0.7 * b.blk - 0.4 * b.pf - b.tov)::float"


def list_games(db):
    """Every game of the season (or of its playoffs), newest first, with the best performer by Game Score."""
    def load():
        s = scope()
        games = rows(db, text(f"""
            select h.nba_game_id as game_id, h.game_date::text as game_date, h.season,
                   h.nba_team_id as home_id, a.nba_team_id as away_id,
                   h.points as home_points, a.points as away_points, h.minutes > 245 as overtime
            from {s.table("team_box_scores")} h
            join {s.table("team_box_scores")} a on a.nba_game_id = h.nba_game_id and a.nba_team_id <> h.nba_team_id
            where h.is_home and {s.where("h")}
            order by h.game_date desc, h.nba_game_id desc
        """))
        leaders = rows(db, text(f"""
            select distinct on (b.nba_game_id) b.nba_game_id, b.player_id, b.points, b.reb, b.ast, {GAME_SCORE} as game_score
            from {s.table("player_box_scores")} b where {s.where("b")}
            order by b.nba_game_id, {GAME_SCORE} desc
        """))
        best = {r.pop("nba_game_id"): r for r in leaders}
        return [{**g, "best": best.get(g["game_id"])} for g in games]

    return cached("games", load)


def get_game(db, game_id: str):
    s = Scope("2000-01", kind_of_game(game_id))  # the id says which tables hold the game; the season is not needed
    teams = rows(db, text(f"""
        select b.*, b.game_date::text as game_date, t.abbreviation, t.full_name, '{s.kind}' as kind
        from {s.table("team_box_scores")} b join teams t on t.nba_team_id = b.nba_team_id
        where b.nba_game_id = :id order by b.is_home
    """), {"id": game_id})
    if len(teams) != 2:
        return None
    players = rows(db, text(f"""
        select b.*, b.game_date::text as game_date, p.full_name, p.nba_player_id, {GAME_SCORE} as game_score
        from {s.table("player_box_scores")} b join players p on p.id = b.player_id
        where b.nba_game_id = :id order by b.minutes desc, b.points desc
    """), {"id": game_id})
    shots = rows(db, text(f"""
        select sc.player_id, t.nba_team_id, sc.period, sc.minutes_remaining, sc.seconds_remaining, sc.shot_type,
               sc.action_type, sc.shot_distance, sc.loc_x, sc.loc_y, sc.shot_made
        from {s.table("shot_charts")} sc join teams t on t.id = sc.team_id
        where sc.nba_game_id = :id
        order by sc.period, sc.minutes_remaining desc, sc.seconds_remaining desc
    """), {"id": game_id})
    periods = rows(db, text(f"select nba_team_id, period, points from {s.table('team_period_scores')} where nba_game_id = :id order by period"), {"id": game_id})
    return {"game_id": game_id, "teams": teams, "players": players, "shots": shots, "periods": periods}


def best_games(db, limit: int):
    """Best single games of the season by Game Score."""
    s = scope()
    return rows(db, text(f"""
        select b.player_id, b.nba_game_id as game_id, b.game_date::text as game_date, b.points, b.reb as rebounds, b.ast as assists,
               b.stl as steals, b.blk as blocks, b.fgm as field_goals_made, b.fga as field_goals_attempted, {GAME_SCORE} as game_score,
               b.nba_team_id as team_id, t.opponent_nba_team_id as opponent_id, o.abbreviation as opponent, t.is_home, t.won,
               t.points as team_points, t.opponent_points
        from {s.table("player_box_scores")} b
        join {s.table("team_box_scores")} t on t.nba_game_id = b.nba_game_id and t.nba_team_id = b.nba_team_id
        join teams o on o.nba_team_id = t.opponent_nba_team_id
        where {s.where("b")}
        order by game_score desc, b.nba_game_id limit :limit
    """), {"limit": limit})


def _factors(total: dict, games: int) -> dict:
    possessions = total["fga"] + 0.44 * total["fta"] - total["oreb"] + total["tov"]
    return {
        **{key: total[key] / games for key in COUNTS},
        "possessions": possessions / games,
        "off_rating": 100 * total["points"] / possessions,
        "fg_pct": 100 * total["fgm"] / total["fga"], "three_pct": 100 * total["tpm"] / total["tpa"], "ft_pct": 100 * total["ftm"] / total["fta"],
        "efg": 100 * (total["fgm"] + 0.5 * total["tpm"]) / total["fga"],
        "ts": 100 * total["points"] / (2 * (total["fga"] + 0.44 * total["fta"])),
        "tov_pct": 100 * total["tov"] / possessions,
        "ft_rate": 100 * total["ftm"] / total["fga"],
        "three_rate": 100 * total["tpa"] / total["fga"],
    }


def _record(games):
    wins = sum(g["won"] for g in games)
    return [wins, len(games) - wins]


def team_summaries(db):
    def load():
        s = scope()
        lines = rows(db, text(f"""
            select b.*, b.game_date::text as day, t.abbreviation, t.full_name, t.city, t.nickname, t.year_founded
            from {s.table("team_box_scores")} b join teams t on t.nba_team_id = b.nba_team_id
            where {s.where("b")} order by b.game_date, b.nba_game_id
        """))
        grouped: dict[int, list[dict]] = {}
        for line in lines:
            grouped.setdefault(line["nba_team_id"], []).append(line)
        by_key = {(line["nba_game_id"], line["nba_team_id"]): line for line in lines}
        result = []
        for team_id, own in grouped.items():
            against = [by_key[(g["nba_game_id"], g["opponent_nba_team_id"])] for g in own]
            total = {k: sum(g[k] for g in own) for k in COUNTS}
            allowed = {k: sum(g[k] for g in against) for k in COUNTS}
            n = len(own)
            offense, defense = _factors(total, n), _factors(allowed, n)
            streak = 1
            for g in reversed(own[:-1]):
                if g["won"] != own[-1]["won"]:
                    break
                streak += 1
            first, (wins, losses) = own[0], _record(own)
            result.append({
                "team_id": team_id, "abbreviation": first["abbreviation"], "name": first["full_name"],
                "city": first["city"], "nickname": first["nickname"], "founded": first["year_founded"],
                "conference": "East" if first["abbreviation"] in EAST else "West",
                "wins": wins, "losses": losses, "win_pct": wins / n,
                "home": _record([g for g in own if g["is_home"]]), "away": _record([g for g in own if not g["is_home"]]),
                "last10": _record(own[-10:]), "close": _record([g for g in own if abs(g["points"] - g["opponent_points"]) <= 5]),
                "streak": streak if own[-1]["won"] else -streak,
                "margin": (total["points"] - total["opponent_points"]) / n,
                "pace": 48 * (offense["possessions"] + defense["possessions"]) / 2 / (sum(g["minutes"] for g in own) / 5 / n),
                "offense": {**offense, "oreb_pct": 100 * total["oreb"] / (total["oreb"] + allowed["dreb"])},
                "defense": {**defense, "oreb_pct": 100 * allowed["oreb"] / (allowed["oreb"] + total["dreb"])},
                "net_rating": offense["off_rating"] - defense["off_rating"],
                "results": [{"game_id": g["nba_game_id"], "date": g["day"], "opponent_id": g["opponent_nba_team_id"], "home": g["is_home"], "won": g["won"], "points": g["points"], "opponent_points": g["opponent_points"]} for g in own],
            })
        return sorted(result, key=lambda t: -t["win_pct"])

    return cached("team_summaries", load)


ROUNDS = ["First round", "Conference semifinals", "Conference finals", "NBA Finals"]


def team_seasons(db, team_id: int) -> dict:
    """A team's record in every season and kind of games, with how far it went in the playoffs."""
    def load():
        found = rows(db, text("""
            select season, 'regular' as kind, nba_game_id, game_date, opponent_nba_team_id as opp, won, points, opponent_points
            from team_box_scores where nba_team_id = :t
            union all
            select season, case season_type when 'PlayIn' then 'playin' else 'playoffs' end, nba_game_id, game_date, opponent_nba_team_id, won, points, opponent_points
            from postseason_team_box_scores where nba_team_id = :t
            order by season desc, game_date
        """), {"t": team_id})
        out: dict[tuple[str, str], dict] = {}
        for g in found:
            line = out.setdefault((g["season"], g["kind"]), {"season": g["season"], "kind": g["kind"], "games": 0, "wins": 0, "points": 0, "allowed": 0, "opponents": []})
            line["games"] += 1
            line["wins"] += int(g["won"])
            line["points"] += g["points"]
            line["allowed"] += g["opponent_points"]
            if not line["opponents"] or line["opponents"][-1] != g["opp"]:
                line["opponents"].append(g["opp"])
            line["last_won"] = bool(g["won"])
        result = []
        for line in out.values():
            n = line["games"]
            entry = {"season": line["season"], "kind": line["kind"], "games": n, "wins": line["wins"], "losses": n - line["wins"], "margin": (line["points"] - line["allowed"]) / n}
            if line["kind"] == "playoffs":
                reached = min(len(line["opponents"]), 4)
                entry["round"] = ROUNDS[reached - 1]
                entry["result"] = "Won the NBA title" if reached == 4 and line["last_won"] else f"Lost in the {ROUNDS[reached - 1].lower().replace('nba finals', 'NBA Finals')}"
            if line["kind"] == "playin":
                entry["result"] = "Reached the playoffs" if line["last_won"] else "Out in the play-in"
            result.append(entry)
        # The site shows no play-in view: it becomes part of the season's outcome, not a row of its own.
        playin = {e["season"]: e for e in result if e["kind"] == "playin"}
        for e in result:
            if e["kind"] == "playoffs" and e["season"] in playin:
                e["result"] += " (through the play-in)"
        played = {(e["season"], e["kind"]) for e in result}
        loaded = {r["season"] for r in rows(db, text("select distinct season from postseason_team_box_scores"))}
        for e in result:  # a season whose postseason is loaded, without this team in it
            if e["kind"] == "regular" and e["season"] in loaded and (e["season"], "playoffs") not in played:
                e["result"] = "Out in the play-in" if e["season"] in playin else "Missed the playoffs"
        result = [e for e in result if e["kind"] != "playin"]
        order = {"regular": 0, "playoffs": 1, "playin": 2}
        team = rows(db, text("select full_name as name, abbreviation from teams where nba_team_id = :t"), {"t": team_id})
        return {"team": team[0] if team else None, "seasons": sorted(result, key=lambda e: (e["season"], -order[e["kind"]]), reverse=True)}

    return cached(("team_seasons", team_id), load)


def playoff_bracket(db) -> dict | None:
    """The playoffs of the scope's season as a bracket, worked out from the games alone.

    Two teams that met form a series; its round is how many opponents each team had met by then.
    The second round says which first-round series sit next to each other, so the bracket has the
    shape of the real one. Seeds come from regular-season records: within each first-round pair the
    better record is the higher seed, and the four higher seeds are ordered by record (the league's
    tiebreakers are not applied, so equal records may swap a 3 and a 4).
    """
    def load():
        season = scope().season
        games = rows(db, text("""
            select nba_game_id, game_date, nba_team_id as team, opponent_nba_team_id as opp, won
            from postseason_team_box_scores where season = :s and season_type = 'Playoffs' order by game_date, nba_game_id
        """), {"s": season})
        if not games:
            return None
        names = {r["id"]: r for r in rows(db, text("select nba_team_id as id, abbreviation as abbr, full_name as name from teams"))}
        records = {r["team"]: (r["wins"], r["margin"]) for r in rows(db, text("""
            select nba_team_id as team, sum(won::int) as wins, avg(points - opponent_points)::float as margin
            from team_box_scores where season = :s group by 1
        """), {"s": season})}
        order: dict[int, list[int]] = {}
        wins: dict[tuple[int, int], int] = {}
        for g in games:
            met = order.setdefault(g["team"], [])
            if g["opp"] not in met:
                met.append(g["opp"])
            wins[(g["team"], g["opp"])] = wins.get((g["team"], g["opp"]), 0) + int(g["won"])
        series: dict[int, list[tuple[int, int]]] = {1: [], 2: [], 3: [], 4: []}
        for team, met in order.items():
            for n, opp in enumerate(met[:4], 1):
                pair = tuple(sorted((team, opp)))
                if pair not in series[n]:
                    series[n].append(pair)

        def winner(pair):
            a, b = pair
            return a if wins.get((a, b), 0) > wins.get((b, a), 0) else b

        better = lambda t: records.get(t, (0, 0))  # noqa: E731
        seed: dict[int, int] = {}
        layout: dict[bool, list[tuple[int, int]]] = {}
        for east in (True, False):
            pairs = [p for p in series[1] if (names[p[0]]["abbr"] in EAST) == east]
            if len(pairs) != 4:  # incomplete playoffs: seeds by record only
                tops = sorted((max(p, key=better) for p in pairs), key=better, reverse=True)
                layout[east] = [next(p for p in pairs if t in p) for t in tops]
            else:
                # The 1 seed has the best record; the pair whose winner met its pair's winner in round 2 is 4 v 5.
                one = max((max(p, key=better) for p in pairs), key=better)
                first = next(p for p in pairs if one in p)
                met = next((q for q in series[2] if winner(first) in q), None)
                four = next((p for p in pairs if p != first and met and winner(p) in met), None)
                rest = [p for p in pairs if p not in (first, four)]
                four = four or max(rest, key=lambda p: better(max(p, key=better)))
                rest = [p for p in pairs if p not in (first, four)]
                two = max(rest, key=lambda p: better(max(p, key=better)))
                three = next(p for p in rest if p != two)
                layout[east] = [first, four, three, two]  # the bracket's order, top to bottom
            for n, pair in zip((1, 4, 3, 2), layout[east]):
                top = max(pair, key=better)
                seed[top], seed[pair[0] if pair[1] == top else pair[1]] = n, 9 - n

        def card(pair):
            a, b = sorted(pair, key=lambda t: seed.get(t, 9))
            done = max(wins.get((a, b), 0), wins.get((b, a), 0)) == 4
            return {
                "teams": [{"id": t, "abbr": names[t]["abbr"], "name": names[t]["name"], "seed": seed.get(t), "wins": wins.get((t, o), 0)} for t, o in ((a, b), (b, a))],
                "winner": winner(pair) if done else None,
            }

        def side(east: bool) -> dict:
            first = layout.get(east, [])
            mine = [p for p in series[2] if (names[p[0]]["abbr"] in EAST) == east]
            second = sorted(mine, key=lambda p: next((i for i, f in enumerate(first) if winner(f) in p), 9))
            final = [p for p in series[3] if (names[p[0]]["abbr"] in EAST) == east]
            return {"first": [card(p) for p in first], "second": [card(p) for p in second], "final": [card(p) for p in final]}

        west, east = side(False), side(True)
        finals = [card(p) for p in series[4]]
        champion = finals[0]["winner"] if finals else None
        return {"season": season, "west": west, "east": east, "finals": finals[0] if finals else None,
                "champion": {"id": champion, **{k: names[champion][k] for k in ("abbr", "name")}} if champion else None}

    return cached("playoff_bracket", load)
