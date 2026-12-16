"""Train the similarity measure on every season held, and test it across seasons.

    python training/train_similarity_seasons.py

Part 9 (training/train_similarity.py) learned the measure from the 2024-25 season alone. With three
seasons there are about three times as many player-seasons to learn from, and a test that one season
cannot give: a player's next season. The tests, all on players the method was not trained on (5 folds,
split by player so that no season of a test player is ever trained on):

  odd/even        a player's odd games against his even games, within a season (as in part 9)
  first/second    the first half of his season against the second half (roles change)
  next season     his whole season against his whole next season, among everyone who played both:
                  the closest match of Jokic 2023-24 among the 2024-25 players should be Jokic 2024-25

Each season is measured against its own league (its own mean and spread), so a league that shoots more
threes every year does not make every player look like someone from an earlier season.

The script then asks how much an earlier season should count when a player is described by several:
the 2024-25 season, with 2023-24 mixed in at weight d, should find the player's own 2025-26 season.
The best d is stored with the model and used by the site's multi-season similarity
(similarity_service.blended), so "the current season counts most" is a measured weight, not a guess.

Writes models/similarity.npz (the model the site uses) and evaluation/results/similarity_seasons.json.
The 2024-25 model of part 9 is kept as models/similarity_2024-25.npz.

    python training/train_similarity_seasons.py --clutch

asks whether clutch time helps (2026-11-30): the same tests with four clutch features added (style_model.
clutch_features, from the play-by-play, data/clutch/ by scripts/build_clutch_games.py), against the same methods
without them. It only measures: it writes evaluation/results/similarity_clutch.json and leaves the model alone.
"""

import argparse
import gc
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.stdout.reconfigure(encoding="utf-8")

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from sqlalchemy import text  # noqa: E402

from app.core.scope import SEASONS, use_scope  # noqa: E402
from app.db import SessionLocal  # noqa: E402
from app.services import cache  # noqa: E402
from app.services import league_data as data  # noqa: E402
from app.services.cache import rows  # noqa: E402
from app.services.shot_service import ZONE_SQL  # noqa: E402
from app.services.style_model import CLUTCH_NAMES, MODEL_FILE, NAMES, STYLE, clutch_features, features, learn, qualified  # noqa: E402
from training.train_similarity import agreement, archetypes, halves, identify, old_vectors, standardise, summary, sums  # noqa: E402

FOLDS, SEED, SIZE = 5, 3, 24
ORDER = sorted(SEASONS)  # oldest first
RESULTS = Path(__file__).resolve().parent.parent / "evaluation" / "results" / "similarity_seasons.json"
CLUTCH_RESULTS = RESULTS.with_name("similarity_clutch.json")
CLUTCH_DIR = Path(__file__).resolve().parents[2] / "data" / "clutch"
CLUTCH = list(range(len(NAMES), len(NAMES) + len(CLUTCH_NAMES)))  # their columns, after the usual ones
DECAYS = [0.0, 0.25, 0.5, 0.75, 1.0]
HISTORY_DIR = Path(__file__).resolve().parents[2] / "data" / "history" / "games"
NOW = int(ORDER[-1][:4])
MINUTE_PRIORS = [0, 500, 1000]  # weight of a season also grows with its minutes: m / (m + prior)


def half_games(box: pd.DataFrame, how: str) -> list[pd.DataFrame]:
    """The (player_id, game_id) of each half, split exactly as train_similarity.halves splits them."""
    box = box.sort_values(["game_date", "game_id"])
    n = box.groupby("player_id").cumcount()
    size = box.groupby("player_id").game_id.transform("size")
    part = n % 2 if how == "odd/even" else (n >= size / 2).astype(int)
    return [box[part == k][["player_id", "game_id"]] for k in (0, 1)]


def season_views(db, season: str, clutch: bool = False) -> dict:
    """Everything the tests need from one season, as small matrices; the raw frames are dropped after.
    clutch: add the clutch features (columns CLUTCH) from data/clutch/<season>.csv.gz."""
    with use_scope(season):
        box = data.box_scores(db)[["player_id", "game_id", "game_date", *data.SUMS]]
        folk = data.people(db)[["full_name", "position"]]
        shots = pd.DataFrame(rows(db, text(f"""
            select sc.player_id, sc.nba_game_id as game_id, {ZONE_SQL} as zone, sc.action_type as action, count(*) as tries, sum(sc.shot_distance) as feet
            from shot_charts sc where sc.season = '{season}' and sc.player_id is not null group by 1, 2, 3, 4""")))
    full = sums(box)
    pool = full.index[qualified(full) & (full.gp >= 30)]
    pool = pool[pool.isin(folk.index)]
    games = pd.read_csv(CLUTCH_DIR / f"{season}.csv.gz", dtype={"game_id": str}) if clutch else None
    box = box.assign(game_id=box.game_id.astype(str))

    def described(summed, shot_rows, which):
        x = features(summed, shot_rows)
        return pd.concat([x, clutch_features(which, games, x.index)], axis=1) if clutch else x

    x = described(full, shots, box[["player_id", "game_id"]]).loc[pool]
    mean, spread = x.mean().to_numpy(), x.std().to_numpy()

    def z(frame):
        return np.clip((frame.loc[pool].to_numpy() - mean) / spread, -4, 4)

    out = {"season": season, "pool": np.array(pool), "names": folk.loc[pool, "full_name"].to_numpy(), "minutes": full.loc[pool, "minutes"].to_numpy(),
           "positions": np.array([folk.loc[i, "position"].split("-")[0] for i in pool]), "mean": mean, "spread": spread, "full": z(x),
           "old_full": old_vectors(full).loc[pool].to_numpy()}
    for how in ("odd/even", "first/second"):
        (sa, ha), (sb, hb) = halves(box, shots, how)
        ga, gb = half_games(box, how)
        out[how] = (z(described(sa, ha, ga)), z(described(sb, hb, gb)))
        out[f"old {how}"] = standardise(old_vectors(sa).loc[pool].to_numpy(), old_vectors(sb).loc[pool].to_numpy())
    del box, shots, full
    cache._store.clear()
    gc.collect()
    print(f"{season}: {len(pool)} players")
    return out


def pairs_next(views: list[dict]) -> list[tuple[dict, dict, np.ndarray, np.ndarray]]:
    """(season, next season, row numbers in each) for the players in both pools."""
    out = []
    for a, b in zip(views, views[1:]):
        both = np.intersect1d(a["pool"], b["pool"])
        out.append((a, b, rows_of(a, both), rows_of(b, both)))
    return out


def rows_of(view: dict, ids) -> np.ndarray:
    position = {p: n for n, p in enumerate(view["pool"])}
    return np.array([position[p] for p in ids], dtype=int)


def zones(shots: pd.DataFrame) -> np.ndarray:
    """shot_service.ZONE_SQL, for shots held in files."""
    x, y = shots.loc_x.to_numpy(), shots.loc_y.to_numpy()
    three, r2, left, mid = shots.shot_type.str.startswith("3").to_numpy(), x * x + y * y, x < 0, np.abs(x) <= 80
    side = lambda a, b: np.where(left, a, b)  # noqa: E731
    return np.select(
        [y > 418, three & (y <= 89) & (np.abs(x) >= 200), three & (r2 >= 78400), three & mid, three & (y < np.abs(x)), three,
         r2 <= 1600, mid & (y <= 70), mid & (y <= 137), mid & (r2 <= 36100), mid, y < 80],
        ["backcourt", side("corner-L", "corner-R"), "deep", "top", side("wing-L", "wing-R"), side("slot-L", "slot-R"),
         "rim", "lane-low", "lane-high", "ft", "key", side("base-L", "base-R")],
        default=side("midw-L", "midw-R")).astype(object)


def history_view(season: str, ids: dict) -> dict:
    """An older season from data/history/games (scripts/fetch_history_games.py), for training only: its own
    league's mean and spread, whole seasons and odd/even halves. Shot labels the NBA did not use yet that
    season (no "pull-ups" in 2003-04) have no spread; they are left at the league average."""
    box = pd.read_parquet(HISTORY_DIR / f"{season}_box.parquet")
    box = box[box.player_id.isin(ids)].assign(player_id=lambda d: d.player_id.map(ids), game_id=lambda d: d.game_id.astype(str))
    box[data.SUMS] = box[data.SUMS].astype(float)
    raw = pd.read_parquet(HISTORY_DIR / f"{season}_shots.parquet")
    raw = raw[raw.player_id.isin(ids)].assign(player_id=lambda d: d.player_id.map(ids), game_id=lambda d: d.game_id.astype(str), zone=zones)
    shots = raw.groupby(["player_id", "game_id", "zone", "action"], as_index=False).agg(tries=("feet", "size"), feet=("feet", "sum"))
    full = sums(box)
    pool = full.index[qualified(full) & (full.gp >= 30)]
    x = features(full, shots).loc[pool]
    mean, spread = x.mean().to_numpy(), x.std().to_numpy().copy()
    spread[~(spread > 1e-9)] = 1

    def z(frame):
        return np.nan_to_num(np.clip((frame.loc[pool].to_numpy() - mean) / spread, -4, 4))

    (sa, ha), (sb, hb) = halves(box, shots, "odd/even")
    out = {"season": season, "pool": np.array(pool), "minutes": full.loc[pool, "minutes"].to_numpy(), "full": z(x),
           "odd/even": (z(features(sa, ha)), z(features(sb, hb)))}
    print(f"{season}: {len(pool)} players (training only)", flush=True)
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--clutch", action="store_true", help="measure the clutch features; leaves the model alone")
    clutch = parser.parse_args().clutch
    with SessionLocal() as db:
        views = [season_views(db, s, clutch) for s in ORDER]
        ids = dict(db.execute(text("select nba_player_id, id from players")).all())
    older = [] if clutch else sorted(p.name.removesuffix("_shots.parquet") for p in HISTORY_DIR.glob("*_shots.parquet"))
    history = [history_view(s, ids) for s in older if s < ORDER[0]]
    players = np.unique(np.concatenate([v["pool"] for v in views]))
    fold_of = dict(zip(players, np.random.default_rng(SEED).permutation(len(players)) % FOLDS))
    for v in views + history:  # an older season of a test player is never trained on either (-1: never tested)
        v["fold"] = np.array([fold_of.get(p, -1) for p in v["pool"]])
        v["start"] = int(v["season"][:4])
    nexts = pairs_next(views)
    # Consecutive older seasons, and the last of them with the first held season.
    chain = history + views[:1]
    history_nexts = [n for n in pairs_next(chain) if int(n[1]["season"][:4]) - int(n[0]["season"][:4]) == 1]
    if history:
        print(f"older seasons for training: {history[0]['season']} .. {history[-1]['season']}, {sum(len(v['pool']) for v in history)} player-seasons, "
              f"{sum(len(ia) for *_, ia, _ in history_nexts)} next-season pairs")
    print(f"{len(players)} players, {sum(len(v['pool']) for v in views)} player-seasons, "
          f"{sum(len(ia) for *_, ia, _ in nexts)} pairs of consecutive seasons")

    def training_rows(f: int, seasons: list[str], with_next: bool, columns, since: str | None = None, half: float | None = None):
        """Matched views of the players outside fold f: odd/even halves, and optionally consecutive seasons.
        since: also the older seasons from this one on; half: a season this many years older counts half.
        Returns the two sides and each row's weight."""
        a, b, w = [], [], []
        older = [v for v in history if since and v["season"] >= since]
        pairs = nexts + ([n for n in history_nexts if n[0]["season"] >= since] if since else [])

        def add(rows_a, rows_b, start):
            a.append(rows_a[:, columns])
            b.append(rows_b[:, columns])
            w.append(np.full(len(rows_a), 0.5 ** ((NOW - start) / half) if half else 1.0))

        for v in [v for v in views if v["season"] in seasons] + older:
            keep = v["fold"] != f
            add(v["odd/even"][0][keep], v["odd/even"][1][keep], v["start"])
        if with_next:
            for va, vb, ia, ib in pairs:
                keep = va["fold"][ia] != f
                add(va["full"][ia[keep]], vb["full"][ib[keep]], vb["start"])
        return np.vstack(a), np.vstack(b), np.concatenate(w)

    every = list(range(len(NAMES)))
    methods = {"12 statistics, Euclidean (part 9, before)": None, "42 features, Euclidean": "raw"}
    if clutch:  # the same learned methods with and without the clutch columns; the rest as before
        methods = {}
        for size in (16, 24, 32):
            methods[f"learned on all seasons, {size} dimensions"] = (ORDER, False, every, size)
            methods[f"learned on all seasons, {size} dimensions, with clutch"] = (ORDER, False, every + CLUTCH, size)
            methods[f"learned on all seasons and next-season pairs, {size} dimensions"] = (ORDER, True, every, size)
            methods[f"learned on all seasons and next-season pairs, {size} dimensions, with clutch"] = (ORDER, True, every + CLUTCH, size)
    for size in (() if clutch else (16, 24, 32)):
        methods[f"learned on 2024-25 only, {size} dimensions (part 9)"] = (["2024-25"], False, every, size)
        methods[f"learned on all seasons, {size} dimensions"] = (ORDER, False, every, size)
        methods[f"learned on all seasons and next-season pairs, {size} dimensions"] = (ORDER, True, every, size)
    if not clutch:
        methods["learned on all seasons, style only, 24 dimensions"] = (ORDER, False, STYLE, 24)
        methods["learned on all seasons and next-season pairs, style only, 24 dimensions"] = (ORDER, True, STYLE, 24)
    if history:  # older seasons added to the training side (the tests stay on the held seasons)
        first = history[0]["season"]
        for since in sorted({first, "2010-11", "2013-14"} & {v["season"] for v in history}):
            for half in (None, 6, 3):
                for size in (24, 32):
                    weight = "all alike" if half is None else f"half-life {half}"
                    methods[f"+ older seasons from {since} ({weight}), next-season pairs, {size} dimensions"] = (ORDER, True, every, size, since, half)
                    if size == 24:
                        methods[f"+ older seasons from {since} ({weight}), next-season pairs, style only, 24 dimensions"] = (ORDER, True, STYLE, 24, since, half)

    results, fitted = {}, {}
    for label, how in methods.items():
        ranks = {"odd/even": [], "first/second": [], "next season": []}
        hits = []
        for f in range(FOLDS):
            if how is None or how == "raw":
                project, columns = (lambda x: x[:, every]), every
            else:
                seasons, with_next, columns, size, *more = how
                ta, tb, tw = training_rows(f, seasons, with_next, columns, *more)
                w = learn(ta, tb, size, weights=tw)
                fitted[(label, f)] = w
                project = (lambda w: lambda x: x @ w)(w)
            for v in views:
                test = v["fold"] == f
                for test_name in ("odd/even", "first/second"):
                    if how is None:
                        a, b = v[f"old {test_name}"]
                    else:
                        a, b = (project(x[:, columns]) for x in v[test_name])
                    ranks[test_name].append(identify(a, b, only=test))
                    if test_name == "odd/even":  # position agreement, never trained on: the five nearest within the season
                        hits.append(agreement((a + b) / 2, v["positions"], only=test))
            for va, vb, ia, ib in nexts:
                test = va["fold"][ia] == f
                if how is None:
                    a, b = standardise(va["old_full"][ia], vb["old_full"][ib])
                else:
                    a, b = project(va["full"][ia][:, columns]), project(vb["full"][ib][:, columns])
                ranks["next season"].append(identify(a, b, only=test))
        results[label] = {t: summary(np.concatenate(r)) for t, r in ranks.items()} | {"position": float(np.concatenate(hits).mean())}

    print("\n| Method | Odd/even: own half first | First/second half: own half first | Next season: own next season first | Next season in top 5 | Same position (5 nearest) |")
    print("|---|---|---|---|---|---|")
    for label, r in results.items():
        print(f"| {label} | {r['odd/even']['top1']:.3f} | {r['first/second']['top1']:.3f} | {r['next season']['top1']:.3f} | {r['next season']['top5']:.3f} | {r['position']:.3f} |")
    if clutch:
        weights = {}
        for label, how in methods.items():
            if how[2] is not every:  # how much of the learned projection the clutch columns carry
                w = np.mean([np.sqrt((fitted[(label, f)] ** 2).sum(axis=1)) for f in range(FOLDS)], axis=0)
                weights[label] = {CLUTCH_NAMES[k]: round(float(w[len(NAMES) + k]), 3) for k in range(len(CLUTCH_NAMES))} | {"median of the others": round(float(np.median(w[:len(NAMES)])), 3)}
                print(f"  weights, {label}: {weights[label]}")
        CLUTCH_RESULTS.write_text(json.dumps({"seasons": ORDER, "players": int(len(players)), "methods": results, "clutch_weights": weights}, indent=1), encoding="utf-8")
        print(f"saved {CLUTCH_RESULTS.name}; the model was not changed")
        return

    # The method the site uses: chosen by the next-season test, the one closest to what multi-season similarity needs.
    learned = [k for k, how in methods.items() if isinstance(how, tuple) and how[2] is every]
    chosen = max(learned, key=lambda k: (results[k]["next season"]["mrr"], results[k]["first/second"]["mrr"]))
    _, with_next, _, size, *more = methods[chosen]
    style_label = next(k for k, how in methods.items() if isinstance(how, tuple) and how[2] is STYLE and how[1] == with_next and list(how[4:]) == more)
    print(f"\nchosen: {chosen}; style: {style_label}")

    # How much should an earlier season count? 2024-25 with 2023-24 at weight d, against the 2025-26 seasons.
    triple = None
    if len(views) >= 3:
        old, mid, new = views[-3], views[-2], views[-1]
        both = np.intersect1d(np.intersect1d(old["pool"], mid["pool"]), new["pool"])
        io, im, inew = rows_of(old, both), rows_of(mid, both), rows_of(new, both)
        decay_rows = {}
        for d in DECAYS:
            for prior in MINUTE_PRIORS:
                ranks = []
                for f in range(FOLDS):
                    w = fitted[(chosen, f)]
                    test = new["fold"][inew] == f
                    reliability = (lambda m: np.ones_like(m) if prior == 0 else m / (m + prior))
                    wm, wo = reliability(mid["minutes"][im])[:, None], d * reliability(old["minutes"][io])[:, None]
                    blend = (wm * mid["full"][im] + wo * old["full"][io]) / (wm + wo)
                    ranks.append(identify(blend @ w, new["full"][inew] @ w, only=test))
                decay_rows[(d, prior)] = summary(np.concatenate(ranks))
        older_alone = []
        for f in range(FOLDS):
            w = fitted[(chosen, f)]
            older_alone.append(identify(old["full"][io] @ w, new["full"][inew] @ w, only=new["fold"][inew] == f))
        older_alone = summary(np.concatenate(older_alone))
        print(f"\nDescribing a player by earlier seasons: {len(both)} players with all three; does it find his {new['season']} season first?")
        print(f"| Earlier season weight d | Minutes prior | Own {new['season']} first | In top 5 | MRR |\n|---|---|---|---|---|")
        for (d, prior), r in decay_rows.items():
            print(f"| {d} | {prior} | {r['top1']:.3f} | {r['top5']:.3f} | {r['mrr']:.3f} |")
        print(f"| {old['season']} alone | | {older_alone['top1']:.3f} | {older_alone['top5']:.3f} | {older_alone['mrr']:.3f} |")
        best_d, best_prior = max(decay_rows, key=lambda k: (round(decay_rows[k]["mrr"], 3), -k[0]))
        triple = {"players": int(len(both)), "rows": [{"decay": d, "minutes_prior": p, **r} for (d, p), r in decay_rows.items()],
                  "older_alone": older_alone, "decay": best_d, "minutes_prior": best_prior}
        print(f"chosen weight d = {best_d}, minutes prior {best_prior}")

    # The final model: every player, every season.
    all_a, all_b, all_w = training_rows(-1, ORDER, with_next, every, *more)
    sa, sb, sw = training_rows(-1, ORDER, with_next, STYLE, *more)
    model = {
        "mean": np.mean([v["mean"] for v in views], axis=0), "spread": np.mean([v["spread"] for v in views], axis=0),
        "season_names": np.array(ORDER), "season_means": np.vstack([v["mean"] for v in views]), "season_spreads": np.vstack([v["spread"] for v in views]),
        "overall": learn(all_a, all_b, size, weights=all_w), "style": learn(sa, sb, int(methods[style_label][3]), weights=sw),
        "decay": np.array(triple["decay"] if triple else 0.5), "minutes_prior": np.array(triple["minutes_prior"] if triple else 500),
        "trained_on": np.array(f"{chosen}; tested on {', '.join(ORDER)}"),
    }
    full_z = np.vstack([v["full"] for v in views])
    names = np.concatenate([[f"{n} {v['season']}" for n in v["names"]] for v in views])
    for kind, columns in (("overall", every), ("style", STYLE)):
        scales = []
        for v in views:  # the median pair within a season gets 10%
            p = v["full"][:, columns] @ model[kind]
            d = np.sqrt(((p[:, None, :] - p[None, :, :]) ** 2).sum(axis=2))[np.triu_indices(len(p), 1)]
            scales.append(np.median(d))
        model[f"{kind}_scale"] = np.array(np.mean(scales) / np.sqrt(np.log(10)))
        latest = views[-1]
        p = latest["full"][:, columns] @ model[kind]
        for who in ("Nikola Jokić", "Stephen Curry", "Rudy Gobert", "Draymond Green"):
            found = np.where(latest["names"] == who)[0]
            if len(found):
                di = np.sqrt(((p - p[found[0]]) ** 2).sum(axis=1))
                print(f"  {kind} {latest['season']}", who, [(latest["names"][j], round(float(np.exp(-(di[j] / model[f"{kind}_scale"]) ** 2)), 2)) for j in di.argsort()[1:7]])
    model["centres"], model["centre_names"] = archetypes(full_z @ model["overall"], full_z, names, None)
    weights = np.sqrt((model["overall"] ** 2).sum(axis=1))
    print("most important features:", [(NAMES[i], round(float(weights[i]), 2)) for i in weights.argsort()[::-1][:12]])
    np.savez(MODEL_FILE, **model)
    RESULTS.write_text(json.dumps({"seasons": ORDER, "players": int(len(players)), "player_seasons": int(sum(len(v["pool"]) for v in views)),
                                   "methods": results, "chosen": chosen, "style": style_label, "earlier_seasons": triple}, indent=1), encoding="utf-8")
    print(f"saved {MODEL_FILE.name} and {RESULTS.name}")


if __name__ == "__main__":
    main()
