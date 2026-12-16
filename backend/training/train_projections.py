"""Project each player's next regular season, and test the projection on a season it never saw.

    python training/train_projections.py

The question: from a player's season (and his age), what will his per-game numbers be next season, and how
far off might that be? Six numbers are projected: minutes, points, rebounds, assists, true shooting and Game
Score (the site's "production").

Data: every player who played at least MIN_GAMES regular-season games in a season and at least one game in
the next. The three seasons in the database (2023-24 .. 2025-26) are joined by older seasons from
data/history (scripts/fetch_history.py, 2000-01 .. 2022-23, kept on this computer), which give

  2002-03 -> 2003-04 ... 2023-24 -> 2024-25   training (22 pairs, about 8,000 player-seasons)
  2024-25 -> 2025-26                          test (never used for fitting or for choosing anything)

(2000-01 and 2001-02 only give history to the first pairs.)

Method: a ridge regression predicts the CHANGE from this season to the next, from this season's numbers,
age and age squared, and from the player's history: his games-weighted level over the last three seasons
(weights 5-4-3), his best season so far, seasons played and last season's games. Predicting the change (not
the level) means "nothing changes" is the starting point and the model only learns what moves players: young
players grow, older ones fall back, unusually good or bad seasons drift back towards the player's level.
Ageing depends on how good a player is, so age is crossed with his level (stars past 30 keep more; good young
players grow more), and with the era (players last longer now). A pair counts half as much as one six seasons
more recent. These features were chosen on the 2023-24 -> 2024-25 pair (training on the pairs before it),
before the test pair was scored; with the first, two-season version of this model, stars aged 32+ were
projected about 1.6 Game Score too low. Ridge's strength, and the choice between ridge and a gradient-boosted
tree model, are made by 5-fold cross-validation (players kept apart across folds) on the training pairs alone.

Each player counts by how much his next season can be trusted: a per-game number from 4 games is noise, so a
row's weight grows with next season's games (true shooting: with next season's shot attempts).

Ranges: the cross-validation errors on the training pairs (out of fold, so the model never saw those rows)
give the 10th and 90th percentile of "actual minus projected", separately for players 24 or younger and for
the rest (young players move more). A projection's range is projection + those two errors, an 80% range.
The test pair then checks how often the real number actually fell inside it.

Baselines it has to beat, on the test pair:
  same       next season = this season
  age        this season + the average change of players of that age (from the training pair)

Writes models/projections.json (what the site shows) and evaluation/results/projections.json (the test).
The site's projections for 2025-26 -> 2026-27 come from the same method refitted on every pair; those for
2024-25 -> 2025-26 come from the test model, so the page can show them next to what really happened.
"""

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.stdout.reconfigure(encoding="utf-8")

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from sklearn.ensemble import HistGradientBoostingRegressor  # noqa: E402
from sklearn.linear_model import Ridge  # noqa: E402
from sklearn.model_selection import KFold  # noqa: E402
from sklearn.pipeline import make_pipeline  # noqa: E402
from sklearn.preprocessing import StandardScaler  # noqa: E402
from sqlalchemy import text  # noqa: E402

from app.core.scope import SEASONS  # noqa: E402
from app.db import SessionLocal  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
MODEL_FILE = ROOT / "models" / "projections.json"
RESULTS = ROOT / "evaluation" / "results" / "projections.json"
ORDER = sorted(SEASONS)  # oldest first
MIN_GAMES = 20
YOUNG = 24
FOLDS, SEED = 5, 7
ALPHAS = [0.3, 1, 3, 10, 30, 100]
TARGETS = ["minutes", "points", "rebounds", "assists", "ts", "production"]
LEVEL_STATS = ["minutes", "points", "rebounds", "assists", "ts", "production"]
FEATURES = ["age", "age2", "games", "minutes", "points", "rebounds", "oreb", "assists", "steals", "blocks",
            "turnovers", "fga", "fta", "threes_att", "ts", "production", "usage", "pie",
            *[f"level_{k}" for k in LEVEL_STATS], "last_games", "seasons_in", "best_production", "age_x_level",
            "old_x_level", "old_x_points", "young_x_level", "age_x_era"]
HISTORY = ROOT.parent / "data" / "history"
HALF_LIFE = 6  # a season pair counts half as much as one six seasons more recent
FIRST_PAIR = "2002-03"  # older seasons only give history (two seasons back) to the first pairs


def next_season(season: str) -> str:
    start = int(season[:4]) + 1
    return f"{start}-{str(start + 1)[2:]}"


RAW = ["games", "minutes", "points", "rebounds", "oreb", "dreb", "assists", "steals", "blocks", "turnovers", "fgm", "fga",
       "ftm", "fta", "threes_att", "pf"]


def load(db, season: str) -> pd.DataFrame:
    """A season held in the database: each player's regular-season totals, age and rates."""
    sql = text(
        """
        with box as (
            select player_id, count(*) as games, sum(minutes) as minutes, sum(points) as points, sum(reb) as rebounds,
                   sum(oreb) as oreb, sum(dreb) as dreb, sum(ast) as assists, sum(stl) as steals, sum(blk) as blocks,
                   sum(tov) as turnovers, sum(fgm) as fgm, sum(fga) as fga, sum(ftm) as ftm, sum(fta) as fta,
                   sum(tpa) as threes_att, sum(pf) as pf
            from player_box_scores where season = :season group by player_id
        )
        select box.*, a.season_age as age, a.usg_pct * 100 as usage, a.pie * 100 as pie
        from box left join player_advanced_stats a on a.player_id = box.player_id and a.season = :season
        """
    )
    t = pd.DataFrame(db.execute(sql, {"season": season}).mappings().all()).astype({"player_id": int})
    return per_game(t.set_index("player_id").astype(float))


def load_history(season: str, ids: dict) -> pd.DataFrame:
    """An older season from data/history (scripts/fetch_history.py), on the database's player ids."""
    t = pd.read_parquet(HISTORY / f"{season}.parquet")
    t = t[t["player_id"].isin(ids)].assign(player_id=lambda d: d["player_id"].map(ids))
    t = t.rename(columns={"reb": "rebounds", "ast": "assists", "stl": "steals", "blk": "blocks", "tov": "turnovers",
                          "tpa": "threes_att"})
    t["usage"], t["pie"] = t["usg_pct"] * 100, t["pie"] * 100
    return per_game(t.set_index("player_id")[RAW + ["age", "usage", "pie"]].astype(float))


def per_game(t: pd.DataFrame) -> pd.DataFrame:
    """Season totals -> one row per player: per-game numbers, true shooting, Game Score, age and rates."""
    t = t[t["games"] > 0]
    g = t["games"]
    shots = t["fga"] + 0.44 * t["fta"]
    out = pd.DataFrame(index=t.index)
    out["games"] = g
    out["age"] = t["age"]
    for k in ["minutes", "points", "rebounds", "oreb", "assists", "steals", "blocks", "turnovers", "fga", "fta", "threes_att"]:
        out[k] = t[k] / g
    out["ts"] = np.where(shots > 0, t["points"] / (2 * shots.where(shots > 0, 1)) * 100, np.nan)
    out["shots"] = shots  # season total, the weight of a true-shooting target
    out["production"] = (t["points"] + 0.4 * t["fgm"] - 0.7 * t["fga"] - 0.4 * (t["fta"] - t["ftm"]) + 0.7 * t["oreb"]
                         + 0.3 * t["dreb"] + t["steals"] + 0.7 * t["assists"] + 0.7 * t["blocks"] - 0.4 * t["pf"]
                         - t["turnovers"]) / g
    out["usage"] = t["usage"]
    out["pie"] = t["pie"]
    out["age2"] = out["age"] ** 2
    return out


def add_history(seasons: dict[str, pd.DataFrame]) -> None:
    """Give each season's rows what came before: the player's level over his last three seasons (5-4-3 weights,
    times games, so a 20-game season counts less), his best season so far, how many seasons he has played and
    last season's games. One good season regresses; three good seasons in a row are a level."""
    order = sorted(seasons)
    best = {}  # player -> best Game Score in a season of MIN_GAMES+ games so far
    played = {}  # player -> seasons seen so far
    for i, s in enumerate(order):
        f = seasons[s]
        back = [seasons[order[j]] for j in range(i - 1, max(i - 3, -1), -1)]  # last season first
        for stat in LEVEL_STATS:
            num = f[stat].fillna(0) * f["games"] * 5
            den = f["games"] * 5
            for w, prev in zip((4, 3), back):
                v, g = prev[stat].reindex(f.index), prev["games"].reindex(f.index).fillna(0)
                num = num + v.fillna(0) * g * w
                den = den + g.where(v.notna(), 0) * w
            f[f"level_{stat}"] = num / den
        f["last_games"] = back[0]["games"].reindex(f.index).fillna(0) if back else 0.0
        f["seasons_in"] = [played.get(p, 0) for p in f.index]
        f["best_production"] = [max(best.get(p, -99), 0) for p in f.index]
        f["best_production"] = np.maximum(f["best_production"], f["production"].fillna(0))
        # Ageing depends on how good a player is (stars keep more as they age, good young players grow more)
        # and on the era (players now last longer than in the 2000s).
        f["start"] = float(s[:4])
        f["age_x_level"] = (f["age"] - 27) * f["level_production"]
        f["old_x_level"] = np.clip(f["age"] - 30, 0, None) * f["level_production"]
        f["old_x_points"] = np.clip(f["age"] - 30, 0, None) * f["level_points"]
        f["young_x_level"] = np.clip(25 - f["age"], 0, None) * f["level_production"]
        f["age_x_era"] = (f["age"] - 27) * (f["start"] - 2015)
        for p, prod, g in zip(f.index, f["production"], f["games"]):
            played[p] = played.get(p, 0) + 1
            if g >= MIN_GAMES and not np.isnan(prod):
                best[p] = max(best.get(p, -99), prod)


def pairs(now: pd.DataFrame, nxt: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Players with enough games now who also played next season: (this season, next season)."""
    ids = now.index[(now["games"] >= MIN_GAMES) & now["age"].notna()].intersection(nxt.index)
    return now.loc[ids], nxt.loc[ids]


def weights(nxt: pd.DataFrame, target: str) -> np.ndarray:
    """How far a row can be trusted (next season's games or shots) times how recent it is."""
    recent = 0.5 ** ((int(ORDER[-1][:4]) - nxt["start"].to_numpy()) / HALF_LIFE)
    if target == "ts":
        return np.clip(nxt["shots"].to_numpy() / 300, 0, 1) * recent
    return np.clip(nxt["games"].to_numpy() / 60, 0, 1) * recent


def matrix(frame: pd.DataFrame) -> np.ndarray:
    x = frame[FEATURES].to_numpy(dtype=float)
    col_mean = np.nanmean(x, axis=0)
    return np.where(np.isnan(x), col_mean, x)


def make(kind: str, alpha: float):
    if kind == "ridge":
        return make_pipeline(StandardScaler(), Ridge(alpha=alpha))
    return HistGradientBoostingRegressor(max_depth=3, learning_rate=0.05, max_iter=200, min_samples_leaf=20, random_state=SEED)


def usable(now: pd.DataFrame, nxt: pd.DataFrame, target: str) -> np.ndarray:
    ok = now[target].notna().to_numpy() & nxt[target].notna().to_numpy()
    return ok & (weights(nxt, target) > 0)


def folds(players: np.ndarray):
    """5 folds split by player, so a player in both pairs is never trained on and tested at once."""
    unique = np.unique(players)
    for _, held in KFold(FOLDS, shuffle=True, random_state=SEED).split(unique):
        test = np.isin(players, unique[held])
        yield np.flatnonzero(~test), np.flatnonzero(test)


def cross_validate(now: pd.DataFrame, nxt: pd.DataFrame, target: str, kind: str, alpha: float) -> tuple[float, np.ndarray]:
    """Weighted mean absolute error out of fold, and the out-of-fold residuals (actual - projected; NaN where unusable)."""
    x, ok = matrix(now), usable(now, nxt, target)
    y = (nxt[target] - now[target]).to_numpy()
    w = weights(nxt, target)
    resid = np.full(len(now), np.nan)
    for train, test in folds(now.index.to_numpy()):
        tr, te = train[ok[train]], test[ok[test]]
        m = make(kind, alpha).fit(x[tr], y[tr], **fit_weights(kind, w[tr]))
        resid[te] = y[te] - m.predict(x[te])
    return float(np.average(np.abs(resid[ok]), weights=w[ok])), resid


def fit_weights(kind: str, w: np.ndarray) -> dict:
    return {"ridge__sample_weight": w} if kind == "ridge" else {"sample_weight": w}


def choose(now: pd.DataFrame, nxt: pd.DataFrame, target: str) -> tuple[str, float, np.ndarray, dict]:
    """The model and strength with the lowest cross-validated error on the given pair(s)."""
    tried = {}
    for alpha in ALPHAS:
        tried[f"ridge {alpha}"] = cross_validate(now, nxt, target, "ridge", alpha)
    tried["boosted trees"] = cross_validate(now, nxt, target, "trees", 0)
    best = min(tried, key=lambda k: tried[k][0])
    kind, alpha = ("trees", 0.0) if best == "boosted trees" else ("ridge", float(best.split()[1]))
    return kind, alpha, tried[best][1], {k: round(v[0], 3) for k, v in tried.items()}


def bands(now: pd.DataFrame, resid: np.ndarray) -> dict:
    """10th and 90th percentile of out-of-fold errors, for the young and for the rest."""
    young = (now["age"] <= YOUNG).to_numpy()
    out = {}
    for name, mask in (("young", young), ("older", ~young)):
        r = resid[mask & ~np.isnan(resid)]
        out[name] = [float(np.quantile(r, 0.1)), float(np.quantile(r, 0.9))]
    return out


def fit(now: pd.DataFrame, nxt: pd.DataFrame, target: str, kind: str, alpha: float):
    ok = usable(now, nxt, target)
    x, y, w = matrix(now)[ok], (nxt[target] - now[target]).to_numpy()[ok], weights(nxt, target)[ok]
    return make(kind, alpha).fit(x, y, **fit_weights(kind, w))


def clamp(target: str, v: np.ndarray) -> np.ndarray:
    return np.clip(v, 0, 100) if target == "ts" else np.clip(v, 0 if target != "production" else -5, None)


def project(model, band: dict, now: pd.DataFrame, target: str) -> pd.DataFrame:
    mid = now[target].fillna(now[target].mean()).to_numpy() + model.predict(matrix(now))
    young = (now["age"] <= YOUNG).to_numpy()
    lo = mid + np.where(young, band["young"][0], band["older"][0])
    hi = mid + np.where(young, band["young"][1], band["older"][1])
    return pd.DataFrame({"lo": clamp(target, lo), "mid": clamp(target, mid), "hi": clamp(target, hi)}, index=now.index)


def mae(actual, guess, w) -> float:
    return float(np.average(np.abs(actual - guess), weights=w))


def groups(now: pd.DataFrame, nxt: pd.DataFrame, target: str, mid: pd.Series) -> dict:
    """Error and bias (real minus projected; positive = projected too low) for stars and the rest. Players are
    ranked by this season's Game Score; only those with 20+ games next season count."""
    t = pd.DataFrame({"rank": now["production"].rank(ascending=False), "age": now["age"], "now": now[target],
                      "real": nxt[target], "mid": mid, "games": nxt["games"]}).dropna()
    t = t[t["games"] >= 20]
    sets = {"top 15": t["rank"] <= 15, "16-50": (t["rank"] > 15) & (t["rank"] <= 50), "51-150": (t["rank"] > 50) & (t["rank"] <= 150),
            "rest": t["rank"] > 150, "top 50 aged 32+": (t["rank"] <= 50) & (t["age"] >= 32),
            "top 100 aged 23 or under": (t["rank"] <= 100) & (t["age"] <= 23)}
    out = {}
    for name, m in sets.items():
        g = t[m]
        out[name] = {"players": int(len(g)), "bias": round(float((g["real"] - g["mid"]).mean()), 2),
                     "mae": round(float((g["real"] - g["mid"]).abs().mean()), 2),
                     "mae_same": round(float((g["real"] - g["now"]).abs().mean()), 2)}
    return out


def main():
    if len(ORDER) < 3:
        sys.exit("needs three seasons: one pair to train on and one to test on")
    with SessionLocal() as db:
        seasons = {s: load(db, s) for s in ORDER}
        ids = dict(db.execute(text("select nba_player_id, id from players")).all())
    for path in sorted(HISTORY.glob("????-??.parquet")) if HISTORY.exists() else []:
        if path.stem not in seasons:
            seasons[path.stem] = load_history(path.stem, ids)
    add_history(seasons)
    first, second, latest = ORDER[-3], ORDER[-2], ORDER[-1]
    starts = [s for s in sorted(seasons) if FIRST_PAIR <= s < second and next_season(s) in seasons]
    train = [pairs(seasons[s], seasons[next_season(s)]) for s in starts]
    train_now, train_next = pd.concat([n for n, _ in train]), pd.concat([x for _, x in train])
    test_now, test_next = pairs(seasons[second], seasons[latest])
    trained = f"{len(starts)} season pairs, {starts[0]} -> {second}" if len(starts) > 1 else f"{first} -> {second}"
    print(f"training: {trained}, {len(train_now)} rows   test pairs {second}->{latest}: {len(test_now)}")

    # Average change by age on the training pair: the "age" baseline.
    def age_change(target):
        d = (train_next[target] - train_now[target]).groupby(train_now["age"].clip(19, 36)).mean()
        return lambda ages: ages.clip(19, 36).map(d).fillna(d.mean()).to_numpy()

    test, chosen, test_models, test_bands = {}, {}, {}, {}
    for target in TARGETS:
        kind, alpha, resid, tried = choose(train_now, train_next, target)
        band = bands(train_now, resid)
        model = fit(train_now, train_next, target, kind, alpha)
        p = project(model, band, test_now, target)
        ok = usable(test_now, test_next, target)
        w = weights(test_next, target)[ok]
        actual = test_next[target].to_numpy()[ok]
        same = test_now[target].to_numpy()[ok]
        aged = same + age_change(target)(test_now["age"])[ok]
        guess = p["mid"].to_numpy()[ok]
        young = (test_now["age"] <= YOUNG).to_numpy()[ok]
        inside = (actual >= p["lo"].to_numpy()[ok]) & (actual <= p["hi"].to_numpy()[ok])
        row = {
            "model": kind if kind == "trees" else f"ridge (alpha {alpha:g})",
            "cv_mae_tried": tried,
            "players": int(ok.sum()),
            "mae": {"model": mae(actual, guess, w), "same": mae(actual, same, w), "age": mae(actual, aged, w)},
            "mae_young": {"model": mae(actual[young], guess[young], w[young]), "same": mae(actual[young], same[young], w[young]),
                          "age": mae(actual[young], aged[young], w[young])},
            "range_80_inside": float(np.average(inside, weights=w)),
            "range_80_inside_young": float(np.average(inside[young], weights=w[young])),
            "band": band,
        }
        if target in ("points", "production"):
            row["groups"] = groups(test_now, test_next, target, p["mid"])
        test[target], chosen[target], test_models[target], test_bands[target] = row, (kind, alpha), model, band
        m = row["mae"]
        print(f"{target:11s} {row['model']:18s} MAE model {m['model']:.2f}  same {m['same']:.2f}  age {m['age']:.2f}"
              f"   young: {row['mae_young']['model']:.2f} / {row['mae_young']['same']:.2f} / {row['mae_young']['age']:.2f}"
              f"   inside 80% range {row['range_80_inside']:.0%}")

    # The site: test-model projections of the test season (shown beside what happened), and projections of the
    # latest season from the same method refitted on both pairs (choice of model kept from the training pair).
    both_now, both_next = pd.concat([train_now, test_now]), pd.concat([train_next, test_next])
    latest_now = seasons[latest][(seasons[latest]["games"] >= MIN_GAMES) & seasons[latest]["age"].notna()]
    site = {
        second: {"view": "check", "next": latest, "trained_on": [trained], "players": {}, "actual": {}},
        latest: {"view": "next", "next": next_season(latest), "trained_on": [trained, f"{second} -> {latest}"], "players": {}},
    }
    final_bands = {}
    for target in TARGETS:
        kind, alpha = chosen[target]
        _, resid_both = cross_validate(both_now, both_next, target, kind, alpha)
        final_bands[target] = bands(both_now, resid_both)
        final = fit(both_now, both_next, target, kind, alpha)
        for season, frame, model, band in ((second, test_now, test_models[target], test_bands[target]),
                                           (latest, latest_now, final, final_bands[target])):
            for pid, r in project(model, band, frame, target).iterrows():
                row = site[season]["players"].setdefault(str(pid), {"age": int(frame.at[pid, "age"]) + 1, "now": {}})
                row[target] = [round(r.lo, 1), round(r.mid, 1), round(r.hi, 1)]
                v = frame.at[pid, target]
                row["now"][target] = None if pd.isna(v) else round(float(v), 1)
        for pid in test_now.index:
            v = test_next.at[pid, target]
            site[second]["actual"].setdefault(str(pid), {"games": int(test_next.at[pid, "games"])})[target] = None if pd.isna(v) else round(float(v), 1)

    made = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    meta = {"made": made, "targets": TARGETS, "min_games": MIN_GAMES, "young": YOUNG, "range": "80%",
            "train": trained, "test": f"{second} -> {latest}"}
    MODEL_FILE.write_text(json.dumps({**meta, "test_result": {t: {k: test[t][k] for k in ("mae", "range_80_inside")} for t in TARGETS},
                                      "seasons": site}), encoding="utf-8")
    RESULTS.write_text(json.dumps({**meta, "features": FEATURES, "test_players": len(test_now), "train_players": len(train_now),
                                   "results": test, "final_bands": final_bands}, indent=2), encoding="utf-8")
    print(f"wrote {MODEL_FILE.relative_to(ROOT)} and {RESULTS.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
