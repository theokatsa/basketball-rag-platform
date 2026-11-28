"""Players across seasons: who played with whom, for which teams, and every meeting of two players.

The season tables (league_data) answer questions about one season. These answer them across all of
the seasons held (SEASONS), with the regular season, the play-in and the playoffs kept apart:

  stints      each player's teams in each season and kind of games: games, minutes, first and last game
  teammates   players who played at least one game for the same team, by season (a traded player is a
              teammate only of the players he actually played with)
  meetings    games two players played on opposite teams, with both lines and the result
  duels       the NBA's matchup tracking between two players (who guarded whom), by season

Teammates and meetings are read from the box scores, so "teammates" means "played in the same game for
the same team": a player who never got on the floor for a team is not counted as its player.
"""

from __future__ import annotations

import pandas as pd
from sqlalchemy import text

from app.core.scope import CURRENT_SEASON, KINDS, SEASONS, use_scope
from app.services.cache import cached, rows

_KIND = "case when season_type = 'Playoffs' then 'playoffs' else 'playin' end"
_LINE = "nba_game_id, player_id, nba_team_id, season, game_date, minutes, points, fgm, fga, tpm, tpa, ftm, fta, oreb, dreb, reb, ast, stl, blk, tov, pf, plus_minus"
_TEAM = "nba_game_id, nba_team_id, opponent_nba_team_id, is_home, won, points, opponent_points"
KIND_ORDER = {k: n for n, k in enumerate(KINDS)}  # regular, playoffs, playin


def _box(where: str) -> str:
    """Box score lines of every season and kind of games; `where` filters both tables."""
    return f"""(select 'regular' as kind, {_LINE} from player_box_scores where season = any(:seasons) and {where}
               union all select {_KIND} as kind, {_LINE} from postseason_player_box_scores where season = any(:seasons) and {where})"""


def _teams_box() -> str:
    return f"""(select {_TEAM} from team_box_scores where season = any(:seasons)
               union all select {_TEAM} from postseason_team_box_scores where season = any(:seasons))"""


def _fixed(key, load):
    """Cached once for the site, whichever season a request shows (these tables span every season)."""
    with use_scope(CURRENT_SEASON):
        return cached(key, load)


def team_names(db) -> dict[int, str]:
    return _fixed("history_team_names", lambda: {r["nba_team_id"]: r["full_name"] for r in rows(db, text("select nba_team_id, full_name from teams"))})


def stints(db) -> pd.DataFrame:
    """One row per player, season, kind of games and team, in date order within a season."""
    def load():
        found = rows(db, text(f"""
            select kind, season, player_id, nba_team_id as team, count(*) as games, sum(minutes)::float as minutes, sum(points)::float as points,
                   sum(reb)::float as rebounds, sum(ast)::float as assists, min(game_date) as first_game, max(game_date) as last_game
            from {_box("true")} b group by 1, 2, 3, 4"""), {"seasons": list(SEASONS)})
        frame = pd.DataFrame(found)
        frame["first_game"], frame["last_game"] = pd.to_datetime(frame["first_game"]), pd.to_datetime(frame["last_game"])
        return frame.sort_values(["season", "first_game"]).reset_index(drop=True)

    return _fixed("history_stints", load)


def teammates(db, player_id: int) -> pd.DataFrame:
    """Everyone who played a game for the same team as this player: season, kind, team, other_id, games together."""
    def load():
        found = rows(db, text(f"""
            with mine as (select kind, season, nba_game_id, nba_team_id from {_box("player_id = :id")} m)
            select m.kind, m.season, m.nba_team_id as team, b.player_id as other_id, count(*) as games
            from mine m join {_box("player_id <> :id")} b on b.nba_game_id = m.nba_game_id and b.nba_team_id = m.nba_team_id and b.kind = m.kind
            group by 1, 2, 3, 4"""), {"seasons": list(SEASONS), "id": player_id})
        return pd.DataFrame(found, columns=["kind", "season", "team", "other_id", "games"])

    return _fixed(("history_teammates", player_id), load)


def pair_ratings(db, a: int, b: int) -> list[dict]:
    """Net rating of two teammates while both were on the floor (regular seasons; player_pairs keeps pairs with real minutes)."""
    return rows(db, text("""
        select season, nba_team_id as team, games, minutes::float as minutes, net_rating::float as net_rating, off_rating::float as off_rating, def_rating::float as def_rating
        from player_pairs where ((player_a = :a and player_b = :b) or (player_a = :b and player_b = :a)) and season = any(:seasons) order by season desc"""),
        {"a": a, "b": b, "seasons": list(SEASONS)})


def lines(db, ids: list[int]) -> pd.DataFrame:
    """Every game of these players in every season, with the team's result, shaped like a game log."""
    found = rows(db, text(f"""
        select b.kind, b.season, b.player_id, b.nba_game_id, b.game_date::text as game_date, b.nba_team_id as team, b.minutes::text as minutes, b.points,
               b.reb as rebounds, b.ast as assists, b.stl as steals, b.blk as blocks, b.tov as turnovers, b.fgm as field_goals_made, b.fga as field_goals_attempted,
               b.tpm as three_pointers_made, b.tpa as three_pointers_attempted, b.ftm as free_throws_made, b.fta as free_throws_attempted, b.plus_minus,
               b.oreb, b.dreb, b.pf, t.is_home, t.won, t.points as team_points, t.opponent_points, t.opponent_nba_team_id as opponent_id, o.abbreviation as opponent
        from {_box("player_id = any(:ids)")} b
        join {_teams_box()} t on t.nba_game_id = b.nba_game_id and t.nba_team_id = b.nba_team_id
        join teams o on o.nba_team_id = t.opponent_nba_team_id
        order by b.game_date desc"""), {"seasons": list(SEASONS), "ids": ids})
    return pd.DataFrame(found)


def head_to_head(db, ids: list[int]) -> dict:
    """Every season of these players against each other: meetings (both lines), games as teammates, and matchup tracking."""
    frame = lines(db, ids)
    meetings, together = [], []
    if len(frame):
        for (kind, season, game), group in frame.groupby(["kind", "season", "nba_game_id"]):
            if len(group) < 2:
                continue
            for i, a in group.iterrows():
                for j, b in group.iterrows():
                    if a.player_id < b.player_id:
                        record = {"kind": kind, "season": season, "nba_game_id": game, "game_date": a.game_date}
                        if a.team != b.team:
                            meetings.append(record | {"a": _clean(a), "b": _clean(b)})
                        else:
                            together.append(record | {"team": int(a.team), "players": [int(a.player_id), int(b.player_id)]})
    duels = _duels(db, ids)
    order = lambda r: (r["season"], -KIND_ORDER[r["kind"]])  # noqa: E731
    return {
        "seasons": sorted(SEASONS, reverse=True),
        "meetings": sorted(meetings, key=lambda m: m["game_date"], reverse=True),
        "together": [t | {"team_name": team_names(db).get(t["team"], "")} for t in _together(together)],
        "duels": sorted(duels, key=order, reverse=True),
    }


_MATCHUP = "season, off_player_id, def_player_id, games, seconds, possessions, points, fgm, fga, tpm, tpa, ftm, fta, ast, tov, blk"


def _duels(db, ids: list[int]) -> list[dict]:
    """Matchup tracking between these players in every season and kind of games, with each scorer's usual
    points per matchup possession in that season and kind (the same baseline as insight_service)."""
    matchups = f"""(select 'regular' as kind, {_MATCHUP} from player_matchups where season = any(:seasons) and off_player_id = any(:ids)
                    union all select {_KIND} as kind, {_MATCHUP} from postseason_player_matchups where season = any(:seasons) and off_player_id = any(:ids))"""
    found = rows(db, text(f"select * from {matchups} m where def_player_id = any(:ids)"), {"seasons": list(SEASONS), "ids": ids})
    if not found:
        return []
    usual = {(r["kind"], r["season"], r["off_player_id"]): r["v"] for r in rows(db, text(
        f"select kind, season, off_player_id, (sum(points) / nullif(sum(possessions), 0))::float as v from {matchups} m group by 1, 2, 3"), {"seasons": list(SEASONS), "ids": ids})}
    return [{**r, "usual": (usual.get((r["kind"], r["season"], r["off_player_id"])) or 0) * 100} for r in found]


def _together(games: list[dict]) -> list[dict]:
    """Games as teammates, grouped by season, kind of games, team and pair."""
    out: dict[tuple, dict] = {}
    for g in games:
        key = (g["season"], g["kind"], g["team"], *g["players"])
        out.setdefault(key, {"season": g["season"], "kind": g["kind"], "team": g["team"], "players": g["players"], "games": 0})["games"] += 1
    return sorted(out.values(), key=lambda r: (r["season"], -KIND_ORDER[r["kind"]]), reverse=True)


def _clean(row) -> dict:
    out = {}
    for key, value in row.items():
        if key in ("kind", "team"):
            continue
        out[key] = None if pd.isna(value) else (value.item() if hasattr(value, "item") else value)
    return out


# ------------------------------------------------------------------ answers for the chat (StatQuery topic "roster")

LISTED_PER_SEASON = 8


def everyone(db) -> pd.DataFrame:
    """Every player of every season held (player_id, full_name, points), to find a name in any season."""
    def load():
        totals = stints(db).groupby("player_id")["points"].sum()
        names = pd.DataFrame(rows(db, text("select id as player_id, full_name from players where id = any(:ids)"), {"ids": [int(i) for i in totals.index]}))
        return names.set_index("player_id", drop=False).join(totals)

    return _fixed("history_everyone", load)


def roster_fact(db, s, seasons: list[str]):
    """Teammates and teams across seasons, as a calculated answer (a question_reader.Fact)."""
    from app.services import query_executor as qx
    from app.services.question_reader import Fact

    words = seasons[0] if len(seasons) == 1 else f"{seasons[0]} to {seasons[-1]}"
    names = team_names(db)
    players = qx._players(db, s.players, everyone(db), f"any season from {seasons[0]} to {seasons[-1]}") if s.players else []
    teams = qx._teams(db, s.on_teams or s.teams) if (s.on_teams or s.teams) else []
    team_ids = [t["nba_team_id"] for t in teams]
    who = {int(i): n for i, n in everyone(db)["full_name"].items()}
    kind = s.roster or ("teams" if players and not teams and len(players) == 1 and s.roster is None else "teammates")
    plan = [f"Seasons: {words} (regular season and playoffs)", "From the box scores: players who played in the same game for the same team"]

    def together(pid: int) -> pd.DataFrame:
        t = teammates(db, pid)
        t = t[t.season.isin(seasons)]
        wide = t.pivot_table(index=["season", "team", "other_id"], columns="kind", values="games", aggfunc="sum", fill_value=0).reset_index()
        for k in KINDS:
            if k not in wide:
                wide[k] = 0
        return wide.sort_values(["season", "regular", "playoffs"], ascending=[False, False, False])

    def games_words(r) -> str:
        extra = f" (+{int(r.playoffs)} playoffs)" if r.playoffs else ""
        return f"{int(r.regular)}{extra}" if r.regular else f"{int(r.playoffs)} in the playoffs"

    def together_words(r) -> str:
        if not r.regular:
            return f"{int(r.playoffs)} playoff games together"
        return f"{int(r.regular)} games together" + (f" (and {int(r.playoffs)} in the playoffs)" if r.playoffs else "")

    if kind in ("teammates", "former_teammates") and len(players) >= 2:  # were these players teammates?
        parts, table_rows = [], []
        for n, a in enumerate(players):
            for b in players[n + 1:]:
                t = together(a["player_id"])
                t = t[t.other_id == b["player_id"]]
                if len(t):
                    spells = "; ".join(f"{r.season} with the {names.get(r.team, 'team')}, {together_words(r)}" for r in t.itertuples())
                    rating = [r for r in pair_ratings(db, a["player_id"], b["player_id"]) if r["season"] in seasons]
                    on_floor = " ".join(f"With both on the floor in {r['season']} ({r['minutes']:.0f} minutes) the net rating was {r['net_rating']:+.1f}." for r in rating)
                    parts.append(f"Yes: {a['full_name']} and {b['full_name']} were teammates: {spells}. {on_floor}".strip())
                    table_rows += [[f"{a['full_name']} and {b['full_name']}", r.season, names.get(r.team, ""), int(r.regular), int(r.playoffs)] for r in t.itertuples()]
                else:
                    met = lines(db, [a["player_id"], b["player_id"]])
                    meetings = 0
                    if len(met):
                        games = met.groupby("nba_game_id")["team"].nunique()
                        meetings = int((games > 1).sum())
                    parts.append(f"No: {a['full_name']} and {b['full_name']} never played for the same team in {words}" + (f"; they played against each other {meetings} times." if meetings else "."))
        table = {"columns": ["Players", "Season", "Team", "Games together", "Playoff games together"], "rows": table_rows} if table_rows else None
        ids = [p["player_id"] for p in players]
        return Fact(f"{' and '.join(p['full_name'] for p in players)} as teammates", " ".join(parts), "", "league", ids, [], table, plan)

    if kind in ("teammates", "former_teammates"):
        if not players:
            raise qx.QueryError("Name the player whose teammates to list.")
        p = players[0]
        t = together(p["player_id"])
        now = max(seasons)
        if kind == "former_teammates":
            current = set(t[t.season == now].other_id)
            t = t[(t.season < now) & ~t.other_id.isin(current) & (t.other_id != p["player_id"])]
            if team_ids:  # former teammates who play for these teams now
                latest = stints(db)
                latest = latest[(latest.season == now) & (latest.kind == "regular")].sort_values("last_game").groupby("player_id").tail(1).set_index("player_id")["team"]
                t = t[t.other_id.map(latest).isin(team_ids)]
                t = t.assign(now_team=t.other_id.map(latest))
        if not len(t):
            where = f" now on the {' or '.join(tm['full_name'] for tm in teams)}" if team_ids and kind == "former_teammates" else ""
            return Fact(f"{p['full_name']}: {'former ' if kind == 'former_teammates' else ''}teammates", f"{p['full_name']} has no {'former ' if kind == 'former_teammates' else ''}teammates{where} in {words}.", "", f"player:{p['player_id']}", [p["player_id"]], [], None, plan)
        parts = []
        if kind == "former_teammates":
            best = t.groupby("other_id")[["regular", "playoffs"]].sum().sort_values(["regular", "playoffs"], ascending=False)
            spell = t.sort_values("season").groupby("other_id").agg(season=("season", lambda x: ", ".join(sorted(set(x)))), team=("team", "last"))
            listed = [f"{who.get(i, i)} ({spell.at[i, 'season']}, {names.get(spell.at[i, 'team'], '')}" + ")" for i in best.index[:25]]
            answer = f"{p['full_name']}'s former teammates" + (f" now on the {' or '.join(tm['full_name'] for tm in teams)}" if team_ids else f" (not his teammates in {now})") + f", most games together first: {', '.join(listed)}" + (f" and {len(best) - 25} more" if len(best) > 25 else "") + "."
            table = {"columns": ["Teammate", "Seasons", "Games together", "Playoff games together"], "rows": [[who.get(i, i), spell.at[i, "season"], int(r.regular), int(r.playoffs)] for i, r in best.iterrows()]}
            ids = [p["player_id"], *[int(i) for i in best.index[:11]]]
        else:
            for (season, team), group in t.groupby(["season", "team"], sort=False):
                top = group.head(LISTED_PER_SEASON)
                more = f" and {len(group) - len(top)} more" if len(group) > len(top) else ""
                parts.append(f"{season}, {names.get(team, 'team')}: " + ", ".join(f"{who.get(r.other_id, r.other_id)} {games_words(r)}" for r in top.itertuples()) + more)
            answer = f"{p['full_name']}'s teammates by games played together: " + "; ".join(parts) + "."
            table = {"columns": ["Season", "Team", "Teammate", "Games together", "Playoff games together"],
                     "rows": [[r.season, names.get(r.team, ""), who.get(r.other_id, r.other_id), int(r.regular), int(r.playoffs)] for r in t.head(80).itertuples()]}
            ids = [p["player_id"], *[int(i) for i in t.other_id.head(11)]]
        return Fact(f"{p['full_name']}: {'former ' if kind == 'former_teammates' else ''}teammates, {words}", answer, "", f"player:{p['player_id']}", ids, team_ids, table, plan)

    st = stints(db)
    st = st[st.season.isin(seasons)]
    if kind == "teams":
        if not players:
            raise qx.QueryError("Name the player whose teams to list.")
        parts, table_rows = [], []
        for p in players:
            mine = st[st.player_id == p["player_id"]]
            seasons_words = []
            for season, group in mine.groupby("season"):
                regular = group[group.kind == "regular"].sort_values("first_game")
                playoff = group[group.kind == "playoffs"]
                spell = " then ".join(f"{names.get(r.team, '')} ({int(r.games)} games)" for r in regular.itertuples())
                if len(playoff):
                    spell += f", playoffs with the {names.get(playoff.team.iloc[0], '')} ({int(playoff.games.sum())} games)"
                seasons_words.append(f"{season} {spell}")
                table_rows += [[p["full_name"], season, KINDS[r.kind], names.get(r.team, ""), int(r.games), str(r.first_game.date()), str(r.last_game.date())] for r in group.sort_values("first_game").itertuples()]
            parts.append(f"{p['full_name']}: " + ("; ".join(seasons_words) if seasons_words else f"no games in {words}"))
        table = {"columns": ["Player", "Season", "Games", "Team", "Games played", "First game", "Last game"], "rows": table_rows}
        ids = [p["player_id"] for p in players]
        return Fact(f"Teams of {' and '.join(p['full_name'] for p in players)}, {words}", ". ".join(parts) + ".", "", f"player:{ids[0]}" if len(ids) == 1 else "league", ids, [], table,
                    [f"Seasons: {words}", "From the box scores: the teams each player played for, in date order"])

    regular = st[st.kind == "regular"]
    if kind == "changed_teams":
        moved = regular.groupby(["season", "player_id"]).filter(lambda g: g.team.nunique() > 1)
        if team_ids:
            moved = moved.groupby(["season", "player_id"]).filter(lambda g: g.team.isin(team_ids).any())
        parts, table_rows, ids = [], [], []
        for season, group in moved.groupby("season", sort=False):
            people_ = []
            for pid, own in group.sort_values("first_game").groupby("player_id", sort=False):
                path = " to ".join(names.get(t_, "") for t_ in own.team)
                people_.append((own.first_game.iloc[-1], who.get(pid, pid), path, pid))
                table_rows.append([season, who.get(pid, pid), path, " / ".join(str(int(g)) for g in own.games)])
            people_.sort()
            ids += [p_[3] for p_ in people_]
            parts.append(f"{season} ({len(people_)} players): " + ", ".join(f"{n} ({path})" for _, n, path, _ in people_[:20]) + (f" and {len(people_) - 20} more" if len(people_) > 20 else ""))
        about = f" involving the {' or '.join(t['full_name'] for t in teams)}" if team_ids else ""
        answer = (f"Players who played for more than one team in a season{about}: " + "; ".join(sorted(parts, reverse=True)) + ".") if parts else f"No player changed teams during a season{about} in {words}."
        return Fact(f"Players who changed teams during a season, {words}", answer, "", "league", [int(i) for i in ids[:12]], team_ids,
                    {"columns": ["Season", "Player", "Teams, in order", "Games for each"], "rows": table_rows} if table_rows else None,
                    [f"Seasons: {words}", "From the box scores: players with regular-season games for two or more teams in one season"])

    if kind == "played_for":
        if len(team_ids) < 1:
            raise qx.QueryError("Name the teams.")
        played = st[st.team.isin(team_ids)].groupby("player_id")
        found = [(pid, g) for pid, g in played if set(team_ids) <= set(g.team)]
        found.sort(key=lambda item: -item[1].games.sum())
        listed = [f"{who.get(pid, pid)} ({'; '.join(f'{names.get(t_, '')} {', '.join(sorted(set(g[g.team == t_].season)))}' for t_ in team_ids)})" for pid, g in found[:30]]
        teams_words = " and ".join(t["full_name"] for t in teams)
        answer = (f"{len(found)} players played for the {teams_words} in {words}: {', '.join(listed)}" + (f" and {len(found) - 30} more" if len(found) > 30 else "") + ".") if found else f"No player played for the {teams_words} in {words}."
        return Fact(f"Players of the {teams_words}, {words}", answer, "", "league", [int(pid) for pid, _ in found[:12]], team_ids, None, [f"Seasons: {words}", f"Teams: {teams_words}", "From the box scores"])

    raise qx.QueryError("This roster question is not known.")
