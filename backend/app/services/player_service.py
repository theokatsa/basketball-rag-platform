from sqlalchemy import text
from sqlalchemy.orm import Session

from app.models.player import Player
from app.core.scope import scope


def get_players_directory(db: Session, season: str | None = None):
    s = scope()
    season = season or s.season
    sql = text(
        f"""
         select p.id as player_id,
             p.nba_player_id,
               p.full_name,
               p.is_active,
               s.season,
               t.abbreviation as club,
               t.full_name as club_full_name,
               t.nba_team_id as club_team_id,
               s.games_played,
               s.minutes,
               s.points,
               s.rebounds,
               s.assists,
               s.steals,
               s.blocks,
               s.turnovers,
               s.field_goal_pct * 100 as field_goal_pct,
               s.three_point_pct * 100 as three_point_pct,
               s.free_throw_pct * 100 as free_throw_pct,
               prof.position,
               prof.age,
               exists (select 1 from player_rookie_seasons r where r.player_id = p.id and r.season = s.season) as is_rookie
        from players p
        left join lateral (
             select ps.player_id,
                 ps.season,
                   ps.team_id,
                   ps.games_played,
                 ps.minutes,
                   ps.points,
                   ps.rebounds,
                 ps.assists,
                 ps.steals,
                 ps.blocks,
                 ps.turnovers,
                 ps.field_goal_pct,
                 ps.three_point_pct,
                 ps.free_throw_pct
            from {s.table("player_season_stats")} ps
            where ps.player_id = p.id
              and ps.season = :season{"" if s.regular else " and " + s.where("ps").split(" and ", 1)[1]}
            order by ps.season desc
            limit 1
        ) s on true
        left join teams t on t.id = s.team_id
        left join player_profiles prof on prof.player_id = p.id
        where s.player_id is not null
        order by p.full_name
        """
    )
    return db.execute(sql, {"season": season}).mappings().all()


def get_player_by_id(db: Session, player_id: int):
    return db.query(Player).filter(Player.id == player_id).first()


def get_player_season_stats(db: Session, player_id: int):
    sql = text(
        f"""
        with lines as (
            select ps.player_id, ps.season, ps.team_id, ps.games_played, ps.minutes, ps.points, ps.rebounds, ps.assists, ps.steals, ps.blocks,
                   ps.turnovers, ps.field_goal_pct, ps.three_point_pct, ps.free_throw_pct, 'regular' as kind
            from player_season_stats ps
            union all
            select ps.player_id, ps.season, ps.team_id, ps.games_played, ps.minutes, ps.points, ps.rebounds, ps.assists, ps.steals, ps.blocks,
                   ps.turnovers, ps.field_goal_pct, ps.three_point_pct, ps.free_throw_pct,
                   case ps.season_type when 'PlayIn' then 'playin' else 'playoffs' end as kind
            from postseason_player_season_stats ps
        ), ranked_stats as (
            select ps.*,
                   profile.position,
                   percent_rank() over (partition by ps.season, ps.kind order by ps.points desc) as points_percentile,
                   percent_rank() over (partition by ps.season, ps.kind order by ps.rebounds desc) as rebounds_percentile,
                   percent_rank() over (partition by ps.season, ps.kind order by ps.assists desc) as assists_percentile,
                   percent_rank() over (partition by ps.season, ps.kind order by ps.steals desc) as steals_percentile,
                   percent_rank() over (partition by ps.season, ps.kind order by ps.blocks desc) as blocks_percentile,
                   percent_rank() over (partition by ps.season, ps.kind order by ps.field_goal_pct desc) as field_goal_percentile,
                   percent_rank() over (partition by ps.season, ps.kind, profile.position order by ps.points desc) as position_points_percentile,
                   percent_rank() over (partition by ps.season, ps.kind, profile.position order by ps.rebounds desc) as position_rebounds_percentile,
                   percent_rank() over (partition by ps.season, ps.kind, profile.position order by ps.assists desc) as position_assists_percentile,
                   percent_rank() over (partition by ps.season, ps.kind, profile.position order by ps.steals desc) as position_steals_percentile,
                   percent_rank() over (partition by ps.season, ps.kind, profile.position order by ps.blocks desc) as position_blocks_percentile,
                   percent_rank() over (partition by ps.season, ps.kind, profile.position order by ps.field_goal_pct desc) as position_field_goal_percentile,
                   rank() over (partition by ps.season, ps.kind order by ps.points desc) as points_rank,
                   rank() over (partition by ps.season, ps.kind order by ps.rebounds desc) as rebounds_rank,
                   rank() over (partition by ps.season, ps.kind order by ps.assists desc) as assists_rank,
                   rank() over (partition by ps.season, ps.kind order by ps.steals desc) as steals_rank,
                   rank() over (partition by ps.season, ps.kind order by ps.blocks desc) as blocks_rank,
                   rank() over (partition by ps.season, ps.kind order by ps.turnovers) as turnovers_rank,
                   rank() over (partition by ps.season, ps.kind order by ps.field_goal_pct desc) as field_goal_rank,
                   rank() over (partition by ps.season, ps.kind order by ps.three_point_pct desc) as three_point_rank,
                   rank() over (partition by ps.season, ps.kind order by ps.free_throw_pct desc) as free_throw_rank
            from lines ps
            left join player_profiles profile on profile.player_id = ps.player_id
        )
        select r.*, t.abbreviation as team, t.nba_team_id,
               exists (select 1 from player_rookie_seasons rk where rk.player_id = r.player_id and rk.season = r.season) as is_rookie
        from ranked_stats r left join teams t on t.id = r.team_id
        where r.player_id = :player_id
        order by (season = {scope().sql} and kind = '{scope().kind}') desc, season desc, kind = 'regular' desc, kind = 'playoffs' desc
        """
    )
    return db.execute(sql, {"player_id": player_id}).mappings().all()


def get_player_profile(db: Session, player_id: int):
    sql = text(
        """
        select id, player_id, season, team_id, position, age, height, weight, description, created_at
        from player_profiles
        where player_id = :player_id
        order by season desc
        limit 1
        """
    )
    return db.execute(sql, {"player_id": player_id}).mappings().first()


def get_player_game_logs(db: Session, player_id: int):
    """Every game of the scope from the complete box scores, with opponent and result."""
    s = scope()
    sql = text(
        f"""
        select b.player_id, {"g.id" if s.regular else "null::int"} as game_id, b.season, '{s.kind}' as kind, b.minutes::text as minutes, b.points,
               b.reb as rebounds, b.ast as assists, b.stl as steals, b.blk as blocks, b.tov as turnovers,
               b.fgm as field_goals_made, b.fga as field_goals_attempted,
               b.tpm as three_pointers_made, b.tpa as three_pointers_attempted,
               b.ftm as free_throws_made, b.fta as free_throws_attempted, b.plus_minus,
               b.oreb, b.dreb, b.pf, b.nba_game_id, b.game_date::text as game_date,
               o.abbreviation as opponent, t.is_home, t.won, t.points as team_points, t.opponent_points,
               t.opponent_nba_team_id as opponent_id
        from {s.table("player_box_scores")} b
        join {s.table("team_box_scores")} t on t.nba_game_id = b.nba_game_id and t.nba_team_id = b.nba_team_id
        join teams o on o.nba_team_id = t.opponent_nba_team_id
        {"left join games g on g.nba_game_id = b.nba_game_id" if s.regular else ""}
        where b.player_id = :player_id and {s.where("b")}
        order by b.game_date desc
        """
    )
    return db.execute(sql, {"player_id": player_id}).mappings().all()


PART_SUMS = ["gp", "minutes", "points", "fgm", "fga", "tpm", "tpa", "ftm", "fta", "reb", "ast", "tov", "plus_minus"]
TOTAL_PARTS = {"clutch": "clutch", "q4": "q4"}  # the parts every page gets as columns (clutch_points, q4_points ...)


def _part_columns(db: Session) -> tuple[str, str]:
    """The select list and join that add clutch time and fourth quarters to the totals; nulls before
    scripts/ingest_season.py parts has run (the table does not exist, or holds nothing for the scope)."""
    s = scope()
    table = s.table("player_part_stats")
    nulls = ", ".join(f"null::int as {prefix}_{c}" for prefix in TOTAL_PARTS for c in PART_SUMS)
    if not db.execute(text("select to_regclass(:t) is not null"), {"t": f"public.{table}"}).scalar():
        return nulls, ""
    columns = ", ".join(f"max({c}) filter (where part = '{part}') as {prefix}_{c}" for prefix, part in TOTAL_PARTS.items() for c in PART_SUMS)
    return ", ".join(f"parts.{prefix}_{c}" for prefix in TOTAL_PARTS for c in PART_SUMS), (
        f"left join (select player_id, {columns} from {table} where {s.where()} group by player_id) parts on parts.player_id = box.player_id")


def get_player_parts(db: Session, player_id: int) -> list[dict]:
    """One player's season totals in every part of the game (quarters, halves, overtime, clutch time); empty before
    the parts step has run for the scope."""
    s = scope()
    table = s.table("player_part_stats")
    if not db.execute(text("select to_regclass(:t) is not null"), {"t": f"public.{table}"}).scalar():
        return []
    return [dict(r) for r in db.execute(text(
        f"select part, gp, won, lost, minutes, points, fgm, fga, tpm, tpa, ftm, fta, oreb, dreb, reb, ast, stl, blk, tov, pf, plus_minus from {table} where player_id = :p and {s.where()}"
    ), {"p": player_id}).mappings()]


def get_player_totals(db: Session):
    """Summed box scores and advanced rates per player for the scope's season and kind of games, with clutch time
    and fourth quarters (NBA.com's splits) when they are loaded."""
    s = scope()
    parts_select, parts_join = _part_columns(db)
    sql = text(
        f"""
        with box as (
            select player_id, count(*) as games_played, sum(minutes)::int as minutes, sum(points) as points,
                   sum(reb) as rebounds, sum(ast) as assists, sum(stl) as steals, sum(blk) as blocks, sum(tov) as turnovers,
                   sum(fgm) as field_goals_made, sum(fga) as field_goals_attempted,
                   sum(tpm) as three_pointers_made, sum(tpa) as three_pointers_attempted,
                   sum(ftm) as free_throws_made, sum(fta) as free_throws_attempted,
                   sum(plus_minus)::int as plus_minus, sum(oreb) as oreb, sum(dreb) as dreb, sum(pf) as pf,
                   count(*) filter (where (points >= 10)::int + (reb >= 10)::int + (ast >= 10)::int + (stl >= 10)::int + (blk >= 10)::int >= 2) as double_doubles,
                   count(*) filter (where (points >= 10)::int + (reb >= 10)::int + (ast >= 10)::int + (stl >= 10)::int + (blk >= 10)::int >= 3) as triple_doubles
            from {s.table("player_box_scores")}
            where {s.where()}
            group by player_id
        )
        select box.*, a.season_age, a.off_rating, a.def_rating, a.net_rating, a.ast_pct * 100 as ast_pct, a.ast_to,
               a.oreb_pct * 100 as oreb_pct, a.dreb_pct * 100 as dreb_pct, a.efg_pct * 100 as efg_pct, a.usg_pct * 100 as usg_pct,
               a.pace, a.pie * 100 as pie, a.defended_fga, a.defended_fg_pct * 100 as defended_fg_pct, a.defended_fg_diff * 100 as defended_fg_diff,
               {parts_select}
        from box
        left join {s.table("player_advanced_stats")} a on a.player_id = box.player_id and {s.where("a")}
        {parts_join}
        """
    )
    return db.execute(sql).mappings().all()


def get_player_shots(db: Session, player_id: int):
    s = scope()
    sql = text(
        f"""
        select player_id,
               nba_player_id,
               nba_game_id,
               season,
               team_id,
               period,
               minutes_remaining,
               seconds_remaining,
               event_type,
               action_type,
               shot_type,
               shot_zone_basic,
               shot_zone_area,
               shot_zone_range,
               shot_distance,
               loc_x,
               loc_y,
               shot_made,
               game_date::text as game_date,
               matchup
        from {s.table("shot_charts")}
        where player_id = :player_id and {s.where()}
        order by game_date desc nulls last
        """
    )
    return db.execute(sql, {"player_id": player_id}).mappings().all()
