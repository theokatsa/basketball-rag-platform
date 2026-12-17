from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.db import get_db
from app.services import history_service, recommend_service, team_style
from app.services import form_service, game_service, insight_service, play_by_play, shot_service

router = APIRouter()


@router.get("/games")
def read_games(db: Session = Depends(get_db)):
    return game_service.list_games(db)


@router.get("/games/{game_id}")
def read_game(game_id: str, db: Session = Depends(get_db)):
    game = game_service.get_game(db, game_id)
    if game is None:
        raise HTTPException(404, "Game not found")
    return game


@router.get("/games/{game_id}/play-by-play")
def read_play_by_play(game_id: str, db: Session = Depends(get_db)):
    """Every event of the game (NBA.com's play-by-play), with players' lines added up from it and checked
    against the box score. Fetched from NBA.com the first time, then read from data/pbp/."""
    game = game_service.get_game(db, game_id)
    if game is None:
        raise HTTPException(404, "Game not found")
    try:
        return play_by_play.parse(play_by_play.raw(game_id), game)
    except play_by_play.NotAvailable as error:
        raise HTTPException(503, f"{error} Try again in a minute.") from error


@router.get("/teams/{team_id}/seasons")
def read_team_seasons(team_id: int, db: Session = Depends(get_db)):
    """Every season of a team: regular season, play-in and playoffs, with the round reached."""
    return game_service.team_seasons(db, team_id)


@router.get("/teams/{team_id}/parts")
def read_team_parts(team_id: int, db: Session = Depends(get_db)):
    """The team by part of the game: points scored and allowed per game, the difference and its rank among the
    teams. Quarters, halves and overtime from every game's line score; clutch time once NBA.com's splits are loaded."""
    from app.services import game_parts
    from app.services.question_reader import Query as Slice

    out = []
    for part in ("q1", "q2", "q3", "q4", "first_half", "second_half", "overtime", "clutch", "last_2_minutes"):
        try:
            frame = game_parts.team_frame(db, part, Slice(text=""))
        except ValueError:  # clutch time not loaded for this season
            continue
        if team_id not in frame.index:
            continue
        margin = frame["margin"] / frame["gp"]
        r = frame.loc[team_id]
        out.append({"part": part, "games": int(r.gp), "won": int(r.won), "lost": int(r.gp - r.won), "points": float(r.points / r.gp), "allowed": float(r.a_points / r.gp),
                    "margin": float(margin[team_id]), "rank": int((margin > margin[team_id]).sum()) + 1, "teams": int(len(frame))})
    return out


@router.get("/playoffs/bracket")
def read_playoff_bracket(db: Session = Depends(get_db)):
    """The playoff bracket of the chosen season; {"missing": true} when its playoffs are not loaded."""
    return game_service.playoff_bracket(db) or {"missing": True}


@router.get("/team-summaries")
def read_team_summaries(db: Session = Depends(get_db)):
    return game_service.team_summaries(db)


@router.get("/shots/zones")
def read_zones(opponent: str | None = Query(None, pattern="^[A-Z]{3}$"), db: Session = Depends(get_db)):
    return shot_service.player_zones(db, opponent)


@router.get("/shots/league-zones")
def read_league_zones(db: Session = Depends(get_db)):
    return shot_service.league_zones(db)


@router.get("/shots/team-zones")
def read_team_zones(side: str = Query("offense", pattern="^(offense|defense)$"), db: Session = Depends(get_db)):
    return shot_service.team_zones(db, side)


@router.get("/shots/team-paint")
def read_team_paint(db: Session = Depends(get_db)):
    """Points in the paint per game, scored and allowed, for every team, with league ranks."""
    from app.services import paint_facts
    return paint_facts.teams(db)


@router.get("/form")
def read_form(games: int = Query(10, ge=5, le=20), db: Session = Depends(get_db)):
    return form_service.form(db, games)


@router.get("/insights/players/{player_id}/fit")
def read_fit(player_id: int, db: Session = Depends(get_db)):
    fit = insight_service.player_fit(db, player_id)
    if fit is None:
        raise HTTPException(404, "No statistics for this player")
    return fit


@router.get("/insights/players/{player_id}/replacements")
def read_replacements(player_id: int, partners: str | None = Query(None, pattern=r"^\d+(,\d+){0,3}$"), limit: int = Query(6, ge=1, le=12), db: Session = Depends(get_db)):
    """Players on other teams who could take over this player's role, next to his team's best other players
    (or the partners given)."""
    result = recommend_service.replacement_for(db, player_id, [int(i) for i in partners.split(",")] if partners else None, limit)
    if result is None:
        raise HTTPException(404, "No replacement profile for this player")
    return result


@router.get("/insights/players/{player_id}/defenders")
def read_defenders(player_id: int, db: Session = Depends(get_db)):
    return insight_service.defenders(db, player_id)


@router.get("/insights/head-to-head/history")
def read_head_to_head_history(ids: str = Query(pattern=r"^\d+(,\d+){1,5}$"), db: Session = Depends(get_db)):
    """Every season held: meetings, games as teammates and matchup tracking (not limited to the season shown)."""
    return history_service.head_to_head(db, [int(i) for i in ids.split(",")])


@router.get("/insights/head-to-head")
def read_head_to_head(ids: str = Query(pattern=r"^\d+(,\d+){1,5}$"), db: Session = Depends(get_db)):
    return insight_service.head_to_head(db, [int(i) for i in ids.split(",")])


@router.get("/insights/scores")
def read_scores(db: Session = Depends(get_db)):
    return [{"player_id": p["player_id"], "score": p["score"], "offense": p["offense_score"], "defense": p["defense_score"]} for p in insight_service.load_profiles(db).values()]


@router.get("/insights/teams/{team_id}/targets")
def read_team_targets(team_id: int, limit: int = Query(8, ge=1, le=20), max_age: int | None = Query(None, ge=18, le=50), position: str | None = Query(None, pattern="^(Guard|Forward|Center)$"), db: Session = Depends(get_db)):
    targets = recommend_service.team_targets(db, team_id, limit, max_age, position)
    if targets is None:
        raise HTTPException(404, "No statistics for this team")
    return targets


@router.get("/insights/teams/{team_id}/similar")
def read_similar_teams(team_id: int, limit: int = Query(5, ge=1, le=10), db: Session = Depends(get_db)):
    teams = team_style.similar_teams(db, team_id, limit)
    if teams is None:
        raise HTTPException(404, "No statistics for this team")
    return teams


class SuggestionRequest(BaseModel):
    favorites: list[int] = Field(default=[], max_length=200)
    compared: list[int] = Field(default=[], max_length=20)
    viewed: list[int] = Field(default=[], max_length=50)  # newest first
    limit: int = Field(8, ge=1, le=24)
    max_age: int | None = Field(None, ge=18, le=50)
    position: str | None = Field(None, pattern="^(Guard|Forward|Center)$")


@router.post("/suggestions")
def read_suggestions(payload: SuggestionRequest, db: Session = Depends(get_db)):
    return recommend_service.suggest(db, payload.favorites, payload.compared, payload.viewed, payload.limit, payload.max_age, payload.position)


class LineupRequest(BaseModel):
    player_ids: list[int] = Field(min_length=5, max_length=5)


@router.post("/insights/lineup")
def read_lineup(payload: LineupRequest, db: Session = Depends(get_db)):
    result = insight_service.analyze_lineup(db, payload.player_ids)
    if result is None:
        raise HTTPException(422, "Pick five different players with statistics this season.")
    return result
