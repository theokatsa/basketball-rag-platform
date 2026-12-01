from pydantic import BaseModel


class PlayerGameLogResponse(BaseModel):
    player_id: int
    game_id: int | None
    season: str
    minutes: str
    points: int
    rebounds: int
    assists: int
    steals: int
    blocks: int
    turnovers: int
    field_goals_made: int
    field_goals_attempted: int
    three_pointers_made: int
    three_pointers_attempted: int
    free_throws_made: int
    free_throws_attempted: int
    plus_minus: int | None
    nba_game_id: str | None
    game_date: str | None
    opponent: str | None = None
    is_home: bool | None = None
    oreb: int
    dreb: int
    pf: int
    won: bool
    team_points: int
    opponent_points: int
    opponent_id: int


class PlayerTotalsResponse(BaseModel):
    player_id: int
    games_played: int
    minutes: int
    points: int
    rebounds: int
    assists: int
    steals: int
    blocks: int
    turnovers: int
    field_goals_made: int
    field_goals_attempted: int
    three_pointers_made: int
    three_pointers_attempted: int
    free_throws_made: int
    free_throws_attempted: int
    plus_minus: int
    oreb: int
    dreb: int
    pf: int
    double_doubles: int
    triple_doubles: int
    season_age: int | None = None
    off_rating: float | None = None
    def_rating: float | None = None
    net_rating: float | None = None
    ast_pct: float | None = None
    ast_to: float | None = None
    oreb_pct: float | None = None
    dreb_pct: float | None = None
    efg_pct: float | None = None
    usg_pct: float | None = None
    pace: float | None = None
    pie: float | None = None
    defended_fga: float | None = None
    defended_fg_pct: float | None = None
    defended_fg_diff: float | None = None
    # Clutch time (last 5 minutes of the fourth quarter or overtime, score within 5) and fourth quarters, season totals
    # from NBA.com's splits; null until scripts/ingest_season.py parts has run (player_service.TOTAL_PARTS).
    clutch_gp: int | None = None
    clutch_minutes: float | None = None
    clutch_points: int | None = None
    clutch_fgm: int | None = None
    clutch_fga: int | None = None
    clutch_tpm: int | None = None
    clutch_tpa: int | None = None
    clutch_ftm: int | None = None
    clutch_fta: int | None = None
    clutch_reb: int | None = None
    clutch_ast: int | None = None
    clutch_tov: int | None = None
    clutch_plus_minus: int | None = None
    q4_gp: int | None = None
    q4_minutes: float | None = None
    q4_points: int | None = None
    q4_fgm: int | None = None
    q4_fga: int | None = None
    q4_tpm: int | None = None
    q4_tpa: int | None = None
    q4_ftm: int | None = None
    q4_fta: int | None = None
    q4_reb: int | None = None
    q4_ast: int | None = None
    q4_tov: int | None = None
    q4_plus_minus: int | None = None


class PartStatResponse(BaseModel):
    """One part of the game (q1-q4, first_half, second_half, overtime, clutch, last_2_minutes), season totals."""
    part: str
    gp: int
    won: int
    lost: int
    minutes: float
    points: int
    fgm: int
    fga: int
    tpm: int
    tpa: int
    ftm: int
    fta: int
    oreb: int
    dreb: int
    reb: int
    ast: int
    stl: int
    blk: int
    tov: int
    pf: int
    plus_minus: int


class BestGameResponse(BaseModel):
    player_id: int
    game_id: str
    game_date: str | None
    team_id: int
    opponent_id: int
    opponent: str
    is_home: bool
    won: bool
    team_points: int
    opponent_points: int
    points: int
    rebounds: int
    assists: int
    steals: int
    blocks: int
    field_goals_made: int
    field_goals_attempted: int
    game_score: float
