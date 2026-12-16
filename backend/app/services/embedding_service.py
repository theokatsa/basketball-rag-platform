import pandas as pd
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.scope import scope, use_scope
from app.services.aspects import compare as compare_aspects, custom_neighbours
from app.services.insight_service import explain_similarity
from app.services.style_model import standardise
from app.services.league_data import people
from app.services.retrieval import stat_neighbours
from app.services.style_model import shares_position
from app.services.similarity_service import blended, explain, neighbours, neighbours_blended, role_name, table
from app.services.stat_vectors import SeasonVectors, describe, load_season
from app.services.text_utils import normalize_name


def _resolve_reference_player(
    vectors: SeasonVectors, player_id: int | None, player_name: str | None
) -> int | None:
    if player_id is not None:
        return player_id if player_id in vectors.index else None
    needle = normalize_name(player_name or "")
    if not needle:
        return None
    matches = [row for row in vectors.rows if needle in normalize_name(row["full_name"])]
    if not matches:
        return None

    def rank(row):
        name = normalize_name(row["full_name"])
        return (name != needle, not name.startswith(needle), -(row["points"] or 0))

    return min(matches, key=rank)["player_id"]


def search_similar_players(
    db: Session,
    player_id: int | None = None,
    player_name: str | None = None,
    season: str | None = None,
    limit: int = 5,
    min_age: int | None = None,
    max_age: int | None = None,
    position: str | None = None,
    is_active: bool | None = None,
    team_id: int | None = None,
    kind: str = "overall",
    span: str = "seasons",
    focus: list[str] | None = None,
    same_position: bool = False,
):
    """kind: "overall" or "style" (learned from shots and box scores) or "production" (twelve averages),
    or "custom": the aspects in `focus` (the model's areas and the ones it does not see, app/services/aspects.py).
    span: "seasons" compares players over every season up to this one, the latest counting most;
    "season" this season alone. The twelve averages are always one season.
    Every match also carries `aspects`: how close the two players are on what the model does not see."""
    vectors = load_season(db, season)
    if vectors is None:
        return None
    reference_id = _resolve_reference_player(vectors, player_id, player_name)
    if reference_id is None:
        return None
    filters = {"min_age": min_age, "max_age": max_age, "position": position, "is_active": is_active, "team_id": team_id}
    # same_position: only players sharing a listed position with him (a shooting guard is not compared with a
    # forward); asked for more, then filtered, so the list still has `limit` players.
    wanted, limit = limit, (min(limit * 5, 120) if same_position else limit)
    span = "season" if kind == "production" else span
    if kind == "custom":
        found = _by_aspects(db, reference_id, focus or [], span, limit, **filters)
    elif kind == "production":
        found = _by_production(db, vectors, reference_id, limit, **filters)
    elif span == "seasons":
        found = neighbours_blended(db, reference_id, kind, limit, **filters)
    else:
        found = neighbours(db, reference_id, kind, limit, **filters)
    styles = blended(db) if span == "seasons" else table(db)
    results = []
    for match in found:
        other = match["player_id"]
        if other not in vectors.index:  # indexed, but gone from the statistics since
            continue
        row = vectors.rows[vectors.index[other]]
        results.append(
            {
                "player_id": other,
                "full_name": row["full_name"],
                "season": row["season"],
                "source_text": describe(vectors, other),
                "similarity": match["similarity"],
                "age": row["age"],
                "position": row["position"],
                "is_active": row["is_active"],
                "shared_traits": vectors.shared_traits(reference_id, other),
                "archetype": styles.at[other, "archetype"] if other in styles.index else None,
                "role": role_name(styles.at[other, "archetype"]) if other in styles.index else None,
                "own_role": role_name(styles.at[reference_id, "archetype"]) if reference_id in styles.index else None,
                "span": span,
                "seasons": [{"season": season, "weight": weight} for season, weight in match.get("seasons", [])],
                "own_seasons": [{"season": season, "weight": weight} for season, weight in styles.at[reference_id, "seasons"]] if span == "seasons" and reference_id in styles.index else [],
                **explain(db, reference_id, other, span),
                **(explain_similarity(vectors, reference_id, other) if kind == "production" else {}),
                "aspects": compare_aspects(db, reference_id, other),
            }
        )
    if same_position:
        own = vectors.rows[vectors.index[reference_id]]["position"]
        results = [r for r in results if shares_position(own, r["position"])]
    return results[:wanted]


def _by_aspects(db, reference_id, focus, span, limit, min_age, max_age, position, is_active, team_id):
    """Nearest players on the chosen aspects, over the same players and filters as the learned search."""
    if span == "seasons":
        frame = blended(db)
        model_z = frame["z"]
    else:
        frame = table(db)
        frame = frame[frame.qualified | (frame.player_id == reference_id)]
        model_z = pd.Series({i: standardise(x, scope().season) for i, x in frame["x"].items()}, dtype=object)
    if reference_id not in frame.index:
        return []
    with use_scope(scope().season):
        folk = people(db)
    pool = frame[frame.player_id != reference_id][[]].join(folk[["age", "position", "team", "is_active"]], how="inner")
    if min_age is not None:
        pool = pool[pool.age >= min_age]
    if max_age is not None:
        pool = pool[pool.age <= max_age]
    if position and position.strip():
        pool = pool[pool.position.str.lower().str.contains(position.strip().lower(), regex=False)]
    if is_active is not None:
        pool = pool[pool.is_active == is_active]
    if team_id is not None:
        pool = pool[pool.team == team_id]
    found = custom_neighbours(db, reference_id, focus, model_z, pool, limit)
    for match in found:
        match["seasons"] = frame.at[match["player_id"], "seasons"] if "seasons" in frame.columns else []
    return found


def _by_production(db, vectors, reference_id, limit, min_age, max_age, position, is_active, team_id):
    conditions, params = ["true"], {}
    for value, name, condition in (
        (min_age, "min_age", "(d.meta->>'age')::float >= :min_age"),
        (max_age, "max_age", "(d.meta->>'age')::float <= :max_age"),
        (team_id, "team_id", "d.team_ids @> array[cast(:team_id as int)]"),
        (position.strip().lower() if position and position.strip() else None, "position", "strpos(lower(d.meta->>'position'), :position) > 0"),
        (is_active, "is_active", "exists (select 1 from players p where p.id = v.player_id and p.is_active = :is_active)"),
    ):
        if value is not None:
            conditions.append(condition)
            params[name] = value
    return stat_neighbours(db, reference_id, vectors.season, limit, extra=" and ".join(conditions), extra_params=params)


YOUNGER_BY = 3  # seasons


def get_similar_players(db: Session, player_id: int, season: str | None = None, limit: int = 5, kind: str = "overall", variant: str = "any", span: str = "seasons", same_position: bool = False):
    """variant: "younger" by three years or more, or "better" by overall score. same_position: only players who
    share a listed position with him."""
    if variant == "any":
        return search_similar_players(db=db, player_id=player_id, season=season, limit=limit, kind=kind, span=span, same_position=same_position) or []
    folk = people(db)
    if player_id not in folk.index:
        return []
    me = folk.loc[player_id]
    if variant == "younger":
        return search_similar_players(db=db, player_id=player_id, season=season, limit=limit, kind=kind, max_age=int(me.age) - YOUNGER_BY, span=span, same_position=same_position) or []
    found = search_similar_players(db=db, player_id=player_id, season=season, limit=60, kind=kind, span=span, same_position=same_position) or []
    return [r for r in found if r["player_id"] in folk.index and (folk.at[r["player_id"], "overall_score"] or 0) > (me.overall_score or 0)][:limit]
