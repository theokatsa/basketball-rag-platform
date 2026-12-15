"""Aspects of a player that the learned similarity model does not see: size, impact on the score,
man-to-man defense, clutch time and how steady he is from game to game.

The learned model (style_model, 42 numbers) is built from box scores and shots. The database holds more
than that, and a scout asks about it: "is he as big?", "does he guard the same players?", "is he as
steady?". These aspects are measured here for every qualified player of the season, as z-scores against
those players, so that

  * every match can be checked on them (`closeness`), and
  * a search can be asked to match on any mix of them and the model's own areas (`custom_neighbours`).

They are NOT part of the learned model: nothing here is trained, and the next-season test of
training/train_similarity_seasons.py does not judge them. A stable number such as height would pass that
test trivially (a player is as tall next season), so it could not say whether size makes better matches.
They describe one season, the regular season of the scope's year, while the model can blend seasons.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from sqlalchemy import text

from app.core.scope import scope, use_scope
from app.services import league_data as data
from app.services.cache import cached, rows
from app.services.style_model import FEATURES as MODEL_FEATURES, GROUPS as MODEL_GROUPS, NAMES as MODEL_NAMES

MIN_GAMES, MIN_MINUTES = 10, 8  # as the statistical vectors: fewer is too noisy to compare

# key: (label, what it tells, [(feature, label, unit)]); unit "%" shows a percentage, "+" a signed number.
EXTRA: dict[str, tuple[str, str, list[tuple[str, str, str]]]] = {
    "size": ("Size", "Height and weight.", [
        ("inches", "Height", "in"), ("weight", "Weight", "lb")]),
    "impact": ("Impact", "What happens to the score with him on the court.", [
        ("net_rating", "Net rating on court", "+"), ("off_rating", "Offensive rating on court", ""),
        ("def_rating", "Defensive rating on court", ""), ("pie", "Share of game events (PIE)", "%"), ("pm36", "Plus-minus per 36", "+")]),
    "matchups": ("Matchup defense", "Whom he guards man to man and how they score against him.", [
        ("guarded_height", "Height of players he guards", "in"), ("guarded_usage", "Usage of players he guards", "%"),
        ("allowed_edge", "Points allowed per 100 vs their usual", "+"), ("defended_fg_diff", "Opponent FG% vs their usual", "+")]),
    "clutch": ("Clutch", "Last five minutes of close games (NBA.com's clutch splits).", [
        ("clutch_minutes", "Clutch minutes per game", ""), ("clutch_pts36", "Clutch points per 36", ""), ("clutch_ts", "Clutch true shooting (adjusted)", "%")]),
    "consistency": ("Consistency", "How much his games swing around his average.", [
        ("points_swing", "Scoring swing, game to game", "%"), ("score_swing", "Game score swing", "%"), ("minutes_sd", "Minutes swing (SD)", "")]),
}
EXTRA_NAMES = [name for _, _, features in EXTRA.values() for name, _, _ in features]
UNITS = {name: unit for _, _, features in EXTRA.values() for name, _, unit in features}

# The learned model's areas, by key, with the indices of their features among its 42.
MODEL = {group.lower().replace(" ", "_"): (group, [i for i, n in enumerate(MODEL_NAMES) if MODEL_FEATURES[n][0] == group]) for group in MODEL_GROUPS}
MODEL_NOTES = {
    "role": "Minutes and plays finished.", "scoring": "Points, shots and free throws per 36.", "touch": "Shooting percentages, adjusted for attempts.",
    "shot_selection": "Where and what kind of shots he takes.", "playmaking": "Assists and turnovers.", "rebounding": "Offensive and defensive rebounds.",
    "defense": "Steals, blocks and fouls.",
}


def catalogue() -> list[dict]:
    """Every aspect a match can be checked or searched on, the model's areas first."""
    model = [{"key": k, "label": g, "note": MODEL_NOTES.get(k, ""), "in_model": True, "features": len(ix)} for k, (g, ix) in MODEL.items()]
    extra = [{"key": k, "label": label, "note": note, "in_model": False, "features": len(f)} for k, (label, note, f) in EXTRA.items()]
    return model + extra


_MATCHUPS = """
    with usual as (select off_player_id, sum(points) / nullif(sum(possessions), 0) as ppp from player_matchups where season = :season group by 1),
         size as (select player_id, nullif(split_part(height, '-', 1), '')::int * 12 + nullif(split_part(height, '-', 2), '')::int as inches
                  from player_profiles where height ~ '^[0-9]+-[0-9]+$')
    select m.def_player_id as player_id, sum(m.possessions) as possessions, sum(m.points) as points,
           sum(m.possessions * u.ppp) as expected,
           sum(m.possessions * s.inches) / nullif(sum(case when s.inches is not null then m.possessions end), 0) as guarded_height,
           sum(m.possessions * a.usg_pct) / nullif(sum(case when a.usg_pct is not null then m.possessions end), 0) as guarded_usage
    from player_matchups m
    left join usual u on u.off_player_id = m.off_player_id
    left join size s on s.player_id = m.off_player_id
    left join player_advanced_stats a on a.player_id = m.off_player_id and a.season = m.season
    where m.season = :season
    group by 1
"""
ALLOWED_PRIOR = 300  # possessions: a defender with few tracked possessions is pulled toward allowing the usual
CLUTCH_TS_PRIOR, CLUTCH_MIN_PRIOR = 20, 30  # shot attempts, minutes


def raw(db) -> pd.DataFrame:
    """The aspects' numbers for every player of the season (regular season of the scope's year), indexed by player."""
    def load():
        season = scope().season
        folk = data.people(db)
        out = pd.DataFrame(index=folk.index)
        out["qualified"] = (folk.gp.fillna(0) >= MIN_GAMES) & (folk.mpg.fillna(0) >= MIN_MINUTES)
        out["inches"], out["weight"] = folk.inches, folk.weight
        for column in ("net_rating", "off_rating", "def_rating", "pie", "defended_fg_diff"):
            out[column] = folk[column]

        box = data.box_scores(db)
        played = box[box.minutes >= 10]
        per = box.groupby("player_id")[["plus_minus", "minutes"]].sum()
        out["pm36"] = (per.plus_minus * 36 / per.minutes.clip(lower=1)).reindex(out.index)
        stats = played.groupby("player_id").agg(n=("points", "size"), pm=("points", "mean"), psd=("points", "std"), gm=("game_score", "mean"), gsd=("game_score", "std"))
        stats = stats[stats.n >= MIN_GAMES]
        # The swing against the average, with 5 added so a player who averages 2 points is not "unsteady" for scoring 6 once.
        out["points_swing"] = (100 * stats.psd / (stats.pm.clip(lower=0) + 5)).reindex(out.index)
        out["score_swing"] = (100 * stats.gsd / (stats.gm.clip(lower=0) + 5)).reindex(out.index)
        out["minutes_sd"] = box.groupby("player_id").minutes.std().reindex(out.index)

        m = pd.DataFrame(rows(db, text(_MATCHUPS), {"season": season}))
        if len(m):
            m = m.set_index("player_id").astype(float)
            # Points allowed per 100 possessions above what those same scorers usually get, pulled toward 0 on few possessions.
            out["allowed_edge"] = (100 * (m.points - m.expected) / (m.possessions + ALLOWED_PRIOR)).reindex(out.index)
            out["guarded_height"] = m.guarded_height.reindex(out.index)
            out["guarded_usage"] = (100 * m.guarded_usage).reindex(out.index)
        else:
            out["allowed_edge"] = out["guarded_height"] = out["guarded_usage"] = np.nan

        c = pd.DataFrame(rows(db, text(f"select player_id, minutes, points, fga, fta from {scope().table('player_part_stats')} where part = 'clutch' and {scope().where()}")))
        if len(c):
            c = c.set_index("player_id").astype(float).reindex(out.index)
            tsa = c.fga + 0.44 * c.fta
            league_ts = c.points.sum() / (2 * tsa.sum())
            league_rate = c.points.sum() / c.minutes.sum()
            out["clutch_minutes"] = (c.minutes.fillna(0) / folk.gp.clip(lower=1)).where(folk.gp.notna())
            out["clutch_pts36"] = 36 * (c.points.fillna(0) + CLUTCH_MIN_PRIOR * league_rate) / (c.minutes.fillna(0) + CLUTCH_MIN_PRIOR)
            out["clutch_ts"] = 100 * (c.points.fillna(0) + 2 * CLUTCH_TS_PRIOR * league_ts) / (2 * (tsa.fillna(0) + CLUTCH_TS_PRIOR))
        else:
            out["clutch_minutes"] = out["clutch_pts36"] = out["clutch_ts"] = np.nan
        return out[["qualified", *EXTRA_NAMES]]

    with use_scope(scope().season):  # the regular season of the year, as the similarity model
        return cached("aspects_raw", load)


def zscores(db) -> pd.DataFrame:
    """The numbers against the season's qualified players (mean 0, spread 1, clipped at 4); missing stays missing."""
    def load():
        frame = raw(db)
        base = frame[frame.qualified][EXTRA_NAMES].astype(float)
        z = (frame[EXTRA_NAMES].astype(float) - base.mean()) / base.std().replace(0, np.nan)
        return z.clip(-4, 4)

    with use_scope(scope().season):
        return cached("aspects_z", load)


def _gap(za: np.ndarray, zb: np.ndarray) -> float | None:
    """Mean squared gap over the features both players have; None when they share none."""
    both = ~(np.isnan(za) | np.isnan(zb))
    return float(np.mean((za[both] - zb[both]) ** 2)) if both.any() else None


def compare(db, a: int, b: int) -> list[dict]:
    """The aspects the model does not see, for two players: closeness (0-1, None when not measured) and the numbers."""
    values, z = raw(db), zscores(db)
    out = []
    for key, (label, note, features) in EXTRA.items():
        names = [f for f, _, _ in features]
        gap = _gap(z.loc[a, names].to_numpy(float), z.loc[b, names].to_numpy(float)) if a in z.index and b in z.index else None
        numbers = []
        for name, flabel, unit in features:
            own = values.at[a, name] if a in values.index else None
            other = values.at[b, name] if b in values.index else None
            numbers.append({"label": flabel, "unit": unit, "own": None if pd.isna(own) else round(float(own), 2), "other": None if pd.isna(other) else round(float(other), 2)})
        out.append({"key": key, "label": label, "note": note, "in_model": False, "closeness": None if gap is None else float(np.exp(-gap / 2)), "numbers": numbers})
    return out


def custom_neighbours(db, player_id: int, focus: list[str], model_z: pd.Series, candidates: pd.DataFrame, limit: int) -> list[dict]:
    """Nearest players on the chosen aspects, each aspect counting the same whatever its number of features.

    model_z: the learned model's 42 z-scores by player (blended over seasons or one season), for its areas.
    candidates: the players allowed by the filters (index player_id). Distance per aspect is the mean squared
    z gap, as `closeness` in the explanations, so a one-aspect search ranks by exactly the closeness shown.
    """
    focus = [k for k in focus if k in MODEL or k in EXTRA] or list(MODEL)
    ids = list(candidates.index)
    if not ids:
        return []
    nan = np.full(len(MODEL_NAMES), np.nan)
    mine = np.asarray(model_z.get(player_id, nan), dtype=float)
    theirs = np.vstack([np.asarray(model_z.get(i, nan), dtype=float) for i in ids])
    z = zscores(db)
    me_extra = z.reindex([player_id]).to_numpy(float)[0]
    them_extra = z.reindex(ids).to_numpy(float)

    def gaps(a: np.ndarray, b: np.ndarray) -> np.ndarray:
        """Per candidate, the mean squared gap over the features both have (NaN when none)."""
        squared = (b - a) ** 2
        with np.errstate(invalid="ignore", divide="ignore"):
            return np.nansum(squared, axis=1) / (~np.isnan(squared)).sum(axis=1)

    columns = []
    for key in focus:
        if key in MODEL:
            ix = MODEL[key][1]
            columns.append(gaps(mine[ix], theirs[:, ix]))
        else:
            ix = [EXTRA_NAMES.index(f) for f, _, _ in EXTRA[key][2]]
            columns.append(gaps(me_extra[ix], them_extra[:, ix]))
    table = np.column_stack(columns)
    measured = (~np.isnan(table)).sum(axis=1)
    with np.errstate(invalid="ignore"):
        distance = np.nanmean(np.where(measured[:, None] > 0, table, 0), axis=1)
    keep = measured * 2 >= len(focus)  # measured on at least half of what was asked
    order = [n for n in np.argsort(distance, kind="stable") if keep[n]][:limit]
    return [{"player_id": int(ids[n]), "distance": float(distance[n]), "similarity": float(np.exp(-distance[n] / 2))} for n in order]
