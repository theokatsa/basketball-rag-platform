"""Historical comparables: for each player, the players most like him AT THE SAME AGE since 2000-01, and what they
did in the next three seasons. Tested on seasons whose outcome it never saw.

    python training/train_comparables.py

Like: the learned similarity of Find similar (models/similarity.npz, its "overall" projection), on each season's
42 features measured against that season's own league, so a 2005 player is compared by how he stood in 2005.
Same age: within a year. Same position: sharing at least one listed position (Guard, Forward, Center;
"Guard-Forward" lists two), so a shooting guard is not compared with a forward. A comparable season must be at least three seasons older than the player's, so that
its next three seasons were already known at the time: nothing is borrowed from the future, in the test or on
the site.

From the ten closest (each weighted by its similarity, and by recency: a season six years older counts half,
since the game has changed):
  next season    his points and Game Score now, plus the comparables' average change
  star potential the weighted share of comparables who had a star season within their next three seasons. A
                 star season is any of: an All-NBA team, an All-Star selection (scripts/fetch_awards.py), or being his
                 team's best player (the highest Game Score per game on the team he played most games for, 40+ games)

Tests:
  next season    2024-25 players against their real 2025-26, beside "no change" and the projection model
                 (training/train_projections.py, whose check view scores the same players)
  star potential players 23 or younger in 2022-23 who were not stars yet: did they have a star season in
                 2023-24 .. 2025-26? Brier score against always saying the base rate, and how well it ranks (AUC)

Writes models/comparables.json (what the site shows, for the latest season) and evaluation/results/comparables.json.
Needs data/history (scripts/fetch_history.py, scripts/fetch_history_games.py).
"""

import gc
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.stdout.reconfigure(encoding="utf-8")

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from sqlalchemy import text  # noqa: E402

from app.core.scope import SEASONS  # noqa: E402
from app.db import SessionLocal  # noqa: E402
from app.services.style_model import load_model, positions  # noqa: E402
from training import train_projections as tp  # noqa: E402
from training.train_similarity_seasons import HISTORY_DIR, history_view, season_views  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
MODEL_FILE = ROOT / "models" / "comparables.json"
RESULTS = ROOT / "evaluation" / "results" / "comparables.json"
ORDER = sorted(SEASONS)
K, SHOW, GAP, HALF_LIFE, STAR_GAMES, YOUNG = 10, 8, 3, 6, 40, 23
LEVELS = [0.0, 0.5, 1.0, 2.0]
AWARDS = tp.HISTORY / "awards.parquet"
GAMES_DIR = HISTORY_DIR


def start(season: str) -> int:
    return int(season[:4])


def season_name(year: int) -> str:
    return f"{year}-{str(year + 1)[2:]}"


def main():
    model = load_model()
    w, scale = model["overall"], float(model["overall_scale"])
    with SessionLocal() as db:
        lines = {s: tp.load(db, s) for s in ORDER}
        ids = dict(db.execute(text("select nba_player_id, id from players")).all())
        names = dict(db.execute(text("select id, full_name from players")).all())
        listed = dict(db.execute(text("select player_id, position from player_profiles")).all())
        nba = {v: k for k, v in ids.items()}
        views = {s: season_views(db, s) for s in ORDER}
        held = pd.DataFrame(db.execute(text("select season, player_id, nba_team_id as team, count(*) as g from player_box_scores group by 1, 2, 3")).mappings().all())
    main_teams = {s: g.sort_values("g").groupby("player_id").team.last() for s, g in held.groupby("season")}
    for path in sorted(GAMES_DIR.glob("*_box.parquet")):
        s = path.name.removesuffix("_box.parquet")
        b = pd.read_parquet(path, columns=["player_id", "team_id"])
        b = b[b.player_id.isin(ids)].assign(player_id=lambda d: d.player_id.map(ids))
        main_teams[s] = b.groupby(["player_id", "team_id"]).size().rename("g").reset_index().sort_values("g").groupby("player_id").team_id.last()
    older = sorted(p.name.removesuffix("_shots.parquet") for p in HISTORY_DIR.glob("*_shots.parquet"))
    for s in older:
        if s < ORDER[0]:
            views[s] = history_view(s, ids)
            gc.collect()
    for path in sorted(tp.HISTORY.glob("????-??.parquet")):
        if path.stem not in lines:
            lines[path.stem] = tp.load_history(path.stem, ids)
    seasons = sorted(views)
    print(f"seasons with style: {seasons[0]} .. {seasons[-1]}")

    # Star seasons: season -> {player: "All-NBA" | "All-Star" | "Best on his team"} (the highest of the three).
    star = {s: {} for s in lines}
    for s, f in lines.items():  # best on his team: main team (most games), highest Game Score per game, 40+ games
        team = main_teams.get(s)
        if team is None:
            continue
        ok = f[(f["games"] >= STAR_GAMES)].join(team.rename("team"), how="inner")
        for pid in ok.sort_values("production", ascending=False).groupby("team").head(1).index:
            star[s][pid] = "Best on his team"
    if AWARDS.exists():
        awards = pd.read_parquet(AWARDS).dropna(subset=["season"])
        for award, label in (("NBA All-Star", "All-Star"), ("All-NBA", "All-NBA")):
            for pid, s in awards[awards.award == award][["person_id", "season"]].itertuples(index=False):
                if s in star and int(pid) in ids:
                    star[s][ids[int(pid)]] = label
    else:
        print("no data/history/awards.parquet: star seasons are only 'best on his team'")
    print("star seasons per season:", {s: len(v) for s, v in sorted(star.items())[-4:]})

    # Every player-season with a style vector: projected, with age and line.
    rows = []
    for s in seasons:
        v, f = views[s], lines[s]
        p = v["full"] @ w
        for n, pid in enumerate(v["pool"]):
            if pid in f.index and not np.isnan(f.at[pid, "age"]):
                rows.append((pid, s, start(s), float(f.at[pid, "age"]), n))
    table = pd.DataFrame(rows, columns=["player", "season", "year", "age", "row"])
    # A comparable shares a listed position with him (a guard is not compared with a forward).
    kinds = {p: frozenset(positions(listed.get(p))) for p in table.player.unique()}
    table["kinds"] = table.player.map(kinds)
    # His level: Game Score per game against his season's players (z-score), so "as good" is matched as well as
    # "plays like him". How much it counts (LEVELS) is chosen on an earlier season, before the test.
    prod = np.array([lines[s].at[p, "production"] for p, s in zip(table.player, table.season)], dtype=float)
    table["level"] = (prod - table.groupby("season").season.transform(lambda g: np.nanmean(prod[g.index]))) / \
        table.groupby("season").season.transform(lambda g: np.nanstd(prod[g.index]))
    level = table["level"].fillna(0).to_numpy()
    use = {"level": 0.0}
    vectors = np.vstack([views[s]["full"][r] @ w for s, r in zip(table.season, table.row)])

    def future(pid: int, s: str) -> list[dict]:
        out = []
        for k in range(1, 4):
            nxt = season_name(start(s) + k)
            f = lines.get(nxt)
            if f is not None and pid in f.index:
                r = f.loc[pid]
                out.append({"season": nxt, "games": int(r["games"]), "points": round(float(r["points"]), 1),
                            "production": round(float(r["production"]), 1), "star": star.get(nxt, {}).get(pid)})
            else:
                out.append({"season": nxt, "games": 0})
        return out

    def comparables(i: int) -> tuple[np.ndarray, np.ndarray]:
        """Row numbers and weights of the K closest player-seasons for row i (same age within a year, other
        players, seasons at least GAP older)."""
        me = table.iloc[i]
        same = np.array([not me.kinds or not k or bool(me.kinds & k) for k in table.kinds])
        ok = ((table.year <= me.year - GAP) & ((table.age - me.age).abs() <= 1) & (table.player != me.player)).to_numpy() & same
        cand = np.flatnonzero(ok)
        d = np.sqrt(((vectors[cand] - vectors[i]) ** 2).sum(axis=1) + (use["level"] * scale * (level[cand] - level[i])) ** 2)
        # One season per comparable player: his closest.
        order = cand[np.argsort(d)]
        dd = np.sort(d)
        seen, pick, dist = set(), [], []
        for j, dj in zip(order, dd):
            if table.player.iat[j] in seen:
                continue
            seen.add(table.player.iat[j])
            pick.append(j)
            dist.append(dj)
            if len(pick) == K:
                break
        pick, dist = np.array(pick), np.array(dist)
        # Shown as "alike": playing style only. The weight also counts the level, through the full distance.
        style = np.sqrt(((vectors[pick] - vectors[i]) ** 2).sum(axis=1))
        sim = np.exp(-(style / scale) ** 2)
        fit = np.exp(-(dist / scale) ** 2)
        recency = 0.5 ** ((me.year - table.year.to_numpy()[pick]) / HALF_LIFE)
        return pick, sim, fit * recency

    def outlook(i: int) -> dict:
        me = table.iloc[i]
        pick, sim, weight = comparables(i)
        change_pts, change_prod, wn, stars, ws = 0.0, 0.0, 0.0, 0.0, 0.0
        shown = []
        for j, sj, wj in zip(pick, sim, weight):
            c = table.iloc[j]
            line = lines[c.season].loc[c.player]
            fut = future(int(c.player), c.season)
            if fut[0].get("games", 0) >= 20:
                change_pts += wj * (fut[0]["points"] - line["points"])
                change_prod += wj * (fut[0]["production"] - line["production"])
                wn += wj
            was_star = any(bool(x.get("star")) for x in fut)
            stars += wj * was_star
            ws += wj
            shown.append({"player_id": int(c.player), "nba_player_id": nba.get(int(c.player)), "name": names.get(int(c.player), "?"), "season": c.season, "age": int(c.age),
                          "similarity": round(float(sj), 3), "points": round(float(line["points"]), 1),
                          "production": round(float(line["production"]), 1), "games": int(line["games"]), "future": fut, "star_after": bool(was_star)})
        now = lines[me.season].loc[me.player]
        return {"points": float(now["points"]), "production": float(now["production"]),
                "next_points": float(now["points"] + change_pts / wn) if wn else None,
                "next_production": float(now["production"] + change_prod / wn) if wn else None,
                "star_chance": stars / ws if ws else None, "comparables": shown}

    results = {}
    test_season, real_season = ORDER[-2], ORDER[-1]
    # Test 2: star potential of young players who were not stars yet.
    def star_test(base_season: str) -> dict:
        rows_i = [i for i in np.flatnonzero((table.season == base_season).to_numpy())
                  if table.age.iat[i] <= YOUNG and int(table.player.iat[i]) not in star[base_season]]
        probs, hits = [], []
        for i in rows_i:
            pid = int(table.player.iat[i])
            probs.append(outlook(i)["star_chance"])
            hits.append(any(pid in star.get(season_name(start(base_season) + k), ()) for k in range(1, 4)))
        probs, hits = np.array(probs), np.array(hits, dtype=float)
        base = hits.mean()
        pos, neg = probs[hits == 1], probs[hits == 0]
        auc = float(np.mean([(p > q) + 0.5 * (p == q) for p in pos for q in neg])) if len(pos) and len(neg) else None
        who = sorted(((names.get(int(table.player.iat[i])), round(float(p), 2), bool(h)) for i, p, h in zip(rows_i, probs, hits)), key=lambda x: -x[1])
        return {"season": base_season, "outcome": f"star season in {season_name(start(base_season) + 1)} .. {season_name(start(base_season) + 3)}",
                "players": int(len(hits)), "became_stars": int(hits.sum()), "brier": round(float(np.mean((probs - hits) ** 2)), 4),
                "brier_base_rate": round(float(np.mean((base - hits) ** 2)), 4), "auc": None if auc is None else round(auc, 3), "who": who[:25]}

    # How much the level counts: chosen on 2021-22 (its outcome, 2022-23 .. 2024-25, is held), never on the test.
    check = season_name(start(real_season) - GAP - 1)
    tried = {}
    for lw in LEVELS:
        use["level"] = lw
        r = star_test(check)
        tried[lw] = {k: r[k] for k in ("brier", "brier_base_rate", "auc")}
        print(f"level weight {lw}: {check} brier {r['brier']} (base rate {r['brier_base_rate']}), auc {r['auc']}")
    use["level"] = min(tried, key=lambda lw: (tried[lw]["brier"], -(tried[lw]["auc"] or 0)))
    results["level_weight"] = {"chosen": use["level"], "on": check, "tried": tried}
    print("chosen level weight:", use["level"])
    results["star_potential"] = star_test(season_name(start(real_season) - GAP))  # 2022-23, the test
    print("star potential:", {k: v for k, v in results["star_potential"].items() if k != "who"})
    print("  highest chances:", results["star_potential"]["who"][:12])

    # Test 1: next season, 2024-25 -> 2025-26, beside the projection model's check view (the same players).
    proj = json.loads(tp.MODEL_FILE.read_text(encoding="utf-8"))["seasons"].get(test_season, {}).get("players", {})
    errs = {"comparables": [], "same": [], "projection": [], "blend": []}
    for i in np.flatnonzero((table.season == test_season).to_numpy()):
        pid = int(table.player.iat[i])
        real = lines[real_season]
        if pid not in real.index or real.at[pid, "games"] < 20 or str(pid) not in proj:
            continue
        o = outlook(i)
        if o["next_points"] is None:
            continue
        actual = float(real.at[pid, "points"])
        p_mid = proj[str(pid)]["points"][1]
        errs["comparables"].append(abs(actual - o["next_points"]))
        errs["same"].append(abs(actual - o["points"]))
        errs["projection"].append(abs(actual - p_mid))
        errs["blend"].append(abs(actual - (o["next_points"] + p_mid) / 2))
    results["next_points"] = {"season": f"{test_season} -> {real_season}", "players": len(errs["same"]),
                              "mae": {k: round(float(np.mean(v)), 3) for k, v in errs.items()}}
    print("next-season points, average miss:", results["next_points"])

    # The site: the latest season.
    latest = ORDER[-1]
    site = {}
    for i in np.flatnonzero((table.season == latest).to_numpy()):
        o = outlook(i)
        site[str(int(table.player.iat[i]))] = {"age": int(table.age.iat[i]), "star_chance": None if o["star_chance"] is None else round(o["star_chance"], 3),
                                               "next_points": None if o["next_points"] is None else round(o["next_points"], 1),
                                               "is_star": star[latest].get(int(table.player.iat[i])), "comparables": o["comparables"][:SHOW]}
    meta = {"made": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"), "season": latest, "pool": f"{seasons[0]} .. {season_name(start(latest) - GAP)}",
            "k": K, "half_life": HALF_LIFE, "star": f"All-NBA, All-Star, or his team's best player (Game Score per game, {STAR_GAMES}+ games)", "young": YOUNG}
    MODEL_FILE.write_text(json.dumps({**meta, "test": results, "players": site}), encoding="utf-8")
    RESULTS.write_text(json.dumps({**meta, **results}, indent=1), encoding="utf-8")
    for who in ("Stephen Curry", "Victor Wembanyama", "Cooper Flagg", "Chet Holmgren", "Shai Gilgeous-Alexander"):
        pid = next((k for k, v in names.items() if v == who), None)
        r = site.get(str(pid))
        if r:
            print(who, r["age"], "star chance", r["star_chance"], "next pts", r["next_points"], [(c["name"], c["season"]) for c in r["comparables"][:5]])
    print(f"wrote {MODEL_FILE.relative_to(ROOT)} and {RESULTS.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
