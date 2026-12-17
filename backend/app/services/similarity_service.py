"""Similar players with the learned distance, and why they are similar.

The vectors are stored in pgvector (player_style_vectors), one per player and regular season; the
features behind them are kept as numbers so that a match can be explained by area of the game. A
playoff scope uses the regular season of its year.

Two spans:
  season   one season against the same season (pgvector search, `neighbours`)
  seasons  every season up to the scope's, the latest counting most (`blended`): a player is the
           weighted mean of his seasons, with weight decay^(seasons back) x minutes / (minutes + prior).
           decay and prior were measured by training/train_similarity_seasons.py: the mix that best
           finds a player's own next season (a quarter for the season before, then a sixteenth).
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from sqlalchemy import text

from app.services import league_data as data
from app.services.cache import cached, rows
from app.services.query_embedding_service import to_literal
from app.services.question_reader import Query, sum_players
from app.services.style_model import FEATURES, GROUPS, NAMES, features, load_model, project, project_z, qualified, similarity, standardise
from app.core.scope import SEASONS, scope, use_scope

KINDS = ("overall", "style")
PERCENT = {"ts", "two_pct", "three_pct", "ft_pct", "three_rate", "ast_share", "tov_rate"}


def compute(db) -> pd.DataFrame:
    """Features of every player this season, with the qualified flag; used to build the index."""
    box = sum_players(db, Query(""))
    out = features(box, data.shots(db))
    out["qualified"] = qualified(box)
    return out


def table(db) -> pd.DataFrame:
    """Stored features and vectors, one row per player."""
    def load():
        found = rows(db, text(f"select player_id, qualified, features, overall::text as overall, style::text as style, archetype from player_style_vectors where season = {scope().sql}"))
        frame = pd.DataFrame([{"player_id": r["player_id"], "qualified": r["qualified"], "archetype": r["archetype"], "x": np.array([r["features"][n] for n in NAMES]), **{k: np.array(r[k].strip("[]").split(","), dtype=float) for k in KINDS}} for r in found])
        return frame.set_index("player_id", drop=False)

    return cached("style_table", load)


def rows_for_index(db) -> list[tuple]:
    frame = compute(db)
    x = frame[NAMES].to_numpy()
    vectors = {k: project(x, k, scope().season) for k in KINDS}
    labels = archetypes(vectors["overall"], x)
    return [
        (int(i), bool(frame.qualified.iloc[n]), {name: round(float(v), 6) for name, v in zip(NAMES, x[n])}, to_literal(vectors["overall"][n]), to_literal(vectors["style"][n]), labels[n] if frame.qualified.iloc[n] else None)
        for n, i in enumerate(frame.index)
    ]


# The learned groups are named by their three most distinctive features ("Shoots mostly threes, shoots
# from far, wing threes"), which reads like a list. Short role names for the people reading the page;
# a group the model renames after retraining keeps its generated name.
ROLE_NAMES = {
    "High usage, many shots, scoring": "Shot creator",
    "Pass first, passing, driving": "Playmaker",
    "Driving, shots in the lane, draws fouls": "Slasher",
    "Cutting, tip-ins and putbacks, offensive rebounds": "Rim runner",
    "Physical, tip-ins and putbacks, shot blocking": "Hustle big",
    "Corner threes, fast breaks, spot-up shooting": "Spot-up wing",
    "Shoots mostly threes, shoots from far, wing threes": "Floor spacer",
    "Defensive rebounds, hooks, fadeaways": "Interior force",
}


def role_name(archetype: str | None) -> str | None:
    return ROLE_NAMES.get(archetype, archetype) if archetype else None


def archetypes(vectors: np.ndarray, x: np.ndarray | None = None) -> list[str]:
    model = load_model()
    centres = model["centres"]
    nearest = ((vectors[:, None, :] - centres[None, :, :]) ** 2).sum(axis=2).argmin(axis=1)
    return [str(model["centre_names"][i]) for i in nearest]


def neighbours(db, player_id: int, kind: str = "overall", limit: int = 10, min_age=None, max_age=None, position=None, is_active=None, team_id=None) -> list[dict]:
    """Nearest players; the filters and the vector distance are one pgvector query."""
    if kind not in KINDS:
        raise ValueError("unknown kind of similarity")
    conditions = ["v.season = me.season", "v.player_id <> me.player_id", "v.qualified"]
    params = {"me": player_id, "limit": limit}
    for value, name, condition in (
        (min_age, "min_age", "(d.meta->>'age')::float >= :min_age"), (max_age, "max_age", "(d.meta->>'age')::float <= :max_age"), (team_id, "team_id", "d.team_ids @> array[cast(:team_id as int)]"),
        (position.strip().lower() if position and position.strip() else None, "position", "strpos(lower(d.meta->>'position'), :position) > 0"),
        (is_active, "is_active", "exists (select 1 from players p where p.id = v.player_id and p.is_active = :is_active)"),
    ):
        if value is not None:
            conditions.append(condition)
            params[name] = value
    db.execute(text("set local hnsw.iterative_scan = strict_order"))
    db.execute(text("set local hnsw.ef_search = 100"))
    found = rows(db, text(f"""
        select v.player_id, v.archetype, v.{kind} <-> me.{kind} as distance, d.content, d.title, d.entity, d.kind, d.season, d.player_ids, d.team_ids
        from (select * from player_style_vectors where player_id = :me and season = {scope().sql}) me
        join player_style_vectors v on true
        join rag_documents d on d.kind = 'player_season' and d.entity = 'player:' || v.player_id and d.season = v.season
        where {' and '.join(conditions)} order by v.{kind} <-> me.{kind} limit :limit
    """), params)
    for r in found:
        r["similarity"] = float(similarity(r["distance"], kind))
    return found


def shown(name: str, value: float) -> tuple[float, bool]:
    """The value as people know it: shares were stored as square roots."""
    if name.startswith(("zone:", "type:")):
        return value**2 * 100, True
    if name == "ft_rate":
        return value**2, False
    return (value * 100, True) if name in PERCENT else (value, False)


def explain(db, a: int, b: int, span: str = "season") -> dict:
    """Closeness by area of the game, and the features that bring two players together or apart."""
    if span == "seasons":
        frame = blended(db)
        if a not in frame.index or b not in frame.index:
            return {"areas": [], "alike": [], "apart": []}
        return _explain(frame.at[a, "x"], frame.at[b, "x"], frame.at[a, "z"], frame.at[b, "z"])
    frame = table(db)
    if a not in frame.index or b not in frame.index:
        return {"areas": [], "alike": [], "apart": []}
    xa, xb = frame.at[a, "x"], frame.at[b, "x"]
    return _explain(xa, xb, standardise(xa, scope().season), standardise(xb, scope().season))


def _explain(xa, xb, za, zb) -> dict:
    items = []
    for i, name in enumerate(NAMES):
        group, label = FEATURES[name]
        own, percent = shown(name, xa[i])
        other, _ = shown(name, xb[i])
        gap = abs(float(za[i] - zb[i]))
        together = min(abs(za[i]), abs(zb[i])) if za[i] * zb[i] > 0 else 0
        items.append({"name": name, "group": group, "label": label, "percent": percent, "own": own, "other": other, "gap": gap, "shared": float(together) - gap, "closeness": max(0.0, 1 - gap / 2), "high": bool(za[i] > 0.3 and zb[i] > 0.3)})
    areas = [{"label": g, "closeness": float(np.exp(-np.mean([i["gap"] ** 2 for i in items if i["group"] == g]) / 2))} for g in GROUPS]
    # Distinctive numbers both players share come first; matching on an average number says little.
    alike = sorted(items, key=lambda d: -d["shared"])[:6]
    apart = [d for d in sorted(items, key=lambda d: -d["gap"]) if d["gap"] >= 0.6 and d not in alike][:4]

    def slim(d):
        return {k: d[k] for k in ("label", "percent", "own", "other", "closeness", "high")}

    return {"areas": areas, "alike": [slim(d) for d in alike], "apart": [slim(d) for d in apart]}


# ------------------------------------------------------------------ several seasons

def seasons_up_to() -> list[str]:
    """The regular seasons held up to the scope's, newest first."""
    return [s for s in sorted(SEASONS, reverse=True) if s <= scope().season]


def blended(db) -> pd.DataFrame:
    """One row per player of the scope's season: his seasons up to it, mixed with the learned weights.
    x (features, for showing), z (against each season's league), overall and style vectors, archetype,
    and `seasons`: which seasons were used and how much each one counts."""
    def load():
        seasons = seasons_up_to()
        model = load_model()
        decay, prior = float(model["decay"]) if "decay" in model else 0.25, float(model["minutes_prior"]) if "minutes_prior" in model else 1000.0
        found = rows(db, text("""
            select v.player_id, v.season, v.features, coalesce(s.games_played, 0) * coalesce(s.minutes, 0) as minutes
            from player_style_vectors v left join player_season_stats s on s.player_id = v.player_id and s.season = v.season
            where v.season = any(:seasons) and v.qualified"""), {"seasons": seasons})
        with use_scope(scope().season):
            here = set(data.people(db).index)
        by_player: dict[int, list] = {}
        for r in found:
            if r["player_id"] in here:
                by_player.setdefault(r["player_id"], []).append(r)
        out = []
        for player, own in by_player.items():
            x = np.vstack([np.array([r["features"][n] for n in NAMES]) for r in own])
            z = np.vstack([standardise(x[k], r["season"]) for k, r in enumerate(own)])
            weight = np.array([decay ** seasons.index(r["season"]) * (float(r["minutes"]) / (float(r["minutes"]) + prior) if prior else 1.0) for r in own])
            if weight.sum() <= 0:  # no minutes in the season that counts (decay 0): his latest season describes him
                weight = np.zeros(len(own))
                weight[min(range(len(own)), key=lambda k: seasons.index(own[k]["season"]))] = 1.0
            weight = weight / weight.sum()
            mixed_z = weight @ z
            out.append({"player_id": player, "x": weight @ x, "z": mixed_z, "overall": project_z(mixed_z[None, :], "overall")[0], "style": project_z(mixed_z[None, :], "style")[0],
                        "seasons": sorted(((r["season"], round(float(w), 3)) for r, w in zip(own, weight)), reverse=True)})
        frame = pd.DataFrame(out).set_index("player_id", drop=False) if out else pd.DataFrame(columns=["player_id", "x", "z", "overall", "style", "seasons"])
        frame["archetype"] = archetypes(np.vstack(frame["overall"].to_list()), None) if len(frame) else []
        return frame

    with use_scope(scope().season):  # vectors exist for regular seasons
        return cached("style_blended", load)


def neighbours_blended(db, player_id: int, kind: str = "overall", limit: int = 10, min_age=None, max_age=None, position=None, is_active=None, team_id=None) -> list[dict]:
    """Nearest players over several seasons, with the same filters as `neighbours`."""
    if kind not in KINDS:
        raise ValueError("unknown kind of similarity")
    frame = blended(db)
    if player_id not in frame.index:
        return []
    with use_scope(scope().season):
        folk = data.people(db)
    others = frame[frame.player_id != player_id].join(folk[["age", "position", "team", "is_active"]], how="inner")
    if min_age is not None:
        others = others[others.age >= min_age]
    if max_age is not None:
        others = others[others.age <= max_age]
    if position and position.strip():
        others = others[others.position.str.lower().str.contains(position.strip().lower(), regex=False)]
    if is_active is not None:
        others = others[others.is_active == is_active]
    if team_id is not None:
        others = others[others.team == team_id]
    if not len(others):
        return []
    distance = np.sqrt(((np.vstack(others[kind].to_list()) - frame.at[player_id, kind]) ** 2).sum(axis=1))
    order = np.argsort(distance)[:limit]
    return [{"player_id": int(others.index[n]), "archetype": others.archetype.iloc[n], "distance": float(distance[n]), "similarity": float(similarity(distance[n], kind)),
             "seasons": others.seasons.iloc[n]} for n in order]


def matrix(db, kind: str = "overall") -> tuple[list[int], np.ndarray]:
    """Vectors of every player of the season over his seasons (blended), for scoring many candidates at once."""
    frame = blended(db)
    return list(frame.player_id), np.vstack(frame[kind].to_list())


def player_map(db, kind: str = "overall", neighbours_k: int = 6) -> dict:
    """Every qualified player of the scope's season as a point on a flat map of the style vectors (How it works page).

    The 32-number vectors are flattened to two numbers by principal component analysis: the two directions along which
    the players differ most. explained says how much of the spread those two directions keep; the rest is lost on the
    map, so each point also carries its nearest players in the full vectors (the same distance as Similar players)."""
    if kind not in KINDS:
        raise ValueError("unknown kind of similarity")

    def load():
        frame = table(db)
        frame = frame[frame["qualified"]]
        if len(frame) < 3:
            return {"season": scope().season, "kind": kind, "dims": 0, "explained": [], "points": [], "axes": []}
        v = np.vstack(frame[kind].to_list())
        centred = v - v.mean(axis=0)
        _, s, vt = np.linalg.svd(centred, full_matrices=False)
        xy = centred @ vt[:2].T
        share = (s ** 2) / (s ** 2).sum()
        # each axis, read through the features it follows most: correlate the map axis with the player's features
        x = np.vstack(frame["x"].to_list())
        axes = []
        for a in range(2):
            corr = [float(np.corrcoef(xy[:, a], x[:, j])[0, 1]) if np.std(x[:, j]) > 0 else 0.0 for j in range(x.shape[1])]
            order = np.argsort(corr)
            label = lambda j: FEATURES[NAMES[j]][1].replace("Shots: ", "")  # noqa: E731
            axes.append({"low": [label(j) for j in order[:3]], "high": [label(j) for j in order[::-1][:3]]})
        d = ((v[:, None, :] - v[None, :, :]) ** 2).sum(axis=2)
        np.fill_diagonal(d, np.inf)
        near = np.argsort(d, axis=1)[:, :neighbours_k]
        ids = [int(i) for i in frame.index]
        points = [{"id": ids[n], "x": round(float(xy[n, 0]), 4), "y": round(float(xy[n, 1]), 4), "role": role_name(frame["archetype"].iloc[n]),
                   "near": [ids[j] for j in near[n]]} for n in range(len(ids))]
        return {"season": scope().season, "kind": kind, "dims": int(v.shape[1]), "explained": [round(float(share[0]), 4), round(float(share[1]), 4)],
                "points": points, "axes": axes}

    return cached(("player_map", kind, neighbours_k), load)
