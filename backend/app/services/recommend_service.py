"""Suggested players for a person, and players who would help a team.

Suggestions follow what someone looks at, and work without an account because the lists come
with the request. A person can have several interests at once (rim protectors and passing
guards), so candidates are compared with each seed, not with an average of them, and the final
list is spread out so that it is not eight versions of the same player.
"""

from __future__ import annotations

import numpy as np

from app.services import league_data as data
from app.services.audience_service import links, viewers
from app.services.insight_service import SKILLS, load_profiles, main_position
from app.services.similarity_service import blended, explain, matrix, role_name
from app.services.stat_vectors import load_season
from app.services.style_model import shares_position, similarity

WEIGHTS = {"favorites": 3.0, "compared": 2.0, "viewed": 1.0}
RECENCY = 0.9  # each older view counts a little less
VARIETY = 0.35  # how much a candidate loses for resembling one already chosen
PER_SEED = 3
MIN_GAMES = 20
AUDIENCE_SHARE = 0.45  # weight of what people open against how players play; a judgement, see docs
MIN_MATCH = 0.3  # a typical pair of players has 0.1
STAR_WEIGHT = 0.25  # how much general quality counts next to filling the team's gaps
STARTER_GAMES, STARTER_MINUTES = 40, 24  # cold start shows regulars, not efficient small samples
POPULAR_SHARE = 0.35  # cold start: what people open, next to quality
PER_ROLE = 2


def _seeds(favorites: list[int], compared: list[int], viewed: list[int]) -> dict[int, float]:
    out: dict[int, float] = {}
    for ids, kind in ((favorites, "favorites"), (compared, "compared")):
        for i in ids:
            out[i] = out.get(i, 0) + WEIGHTS[kind]
    for n, i in enumerate(viewed):  # newest first
        out[i] = out.get(i, 0) + WEIGHTS["viewed"] * RECENCY**n
    return out


def suggest(db, favorites: list[int], compared: list[int], viewed: list[int], limit: int = 8, max_age: int | None = None, position: str | None = None) -> dict:
    ids, vectors = matrix(db)
    place = {p: n for n, p in enumerate(ids)}
    folk = data.people(db)
    seeds = {i: w for i, w in _seeds(favorites, compared, viewed).items() if i in place}
    known = set(favorites) | set(compared) | set(viewed)
    allowed = np.array([
        p not in known and p in folk.index and folk.at[p, "gp"] >= MIN_GAMES
        and (max_age is None or (folk.at[p, "age"] or 99) <= max_age) and (not position or position.lower() in folk.at[p, "position"].lower())
        for p in ids
    ])
    quality = np.array([(folk.at[p, "overall_score"] or 0) / 100 if p in folk.index else 0 for p in ids], dtype=float)
    if not seeds:
        return {"basis": "popular", "items": _describe(db, _starters(db, ids, allowed, quality, limit))}

    order = sorted(seeds, key=lambda i: -seeds[i])[:20]
    heaviest = seeds[order[0]]
    close = np.vstack([similarity(np.sqrt(((vectors - vectors[place[s]]) ** 2).sum(axis=1))) for s in order])  # seeds x players
    weight = np.array([np.sqrt(seeds[s] / heaviest) for s in order])
    weighted = close * weight[:, None]
    # Mostly the best single match; agreement with several seeds helps a little.
    top = np.sort(weighted, axis=0)[::-1]
    content = 0.8 * top[0] + 0.2 * top[: min(3, len(order))].mean(axis=0)
    # Where the audience of these players goes on to look, learned from everyone's views.
    together = np.zeros(len(ids))
    source: dict[int, int] = {}
    strongest = np.zeros(len(ids))
    learned = links(db, order)
    for s, w in zip(order, weight):
        for other, value in learned.get(s, {}).items():
            n = place.get(other)
            if n is not None:
                together[n] += w * value
                if w * value > strongest[n]:
                    strongest[n], source[n] = w * value, s
    if together.max() > 0:
        together /= np.sort(together)[-min(10, len(together)):].mean()  # about 1 for the best ten
        together = np.minimum(together, 1.5)
    share = AUDIENCE_SHARE if learned else 0.0
    allowed &= (close.max(axis=0) >= MIN_MATCH) | (together > 0.3)
    # Put style on the same scale as the audience signal (about 1 for the best ten) before mixing.
    # Raw similarities of a rare player top out near 0.35, so without this the mix was in effect
    # three quarters audience and popular players crowded out the ones who play alike.
    best = np.sort(np.where(allowed, content, 0))[-min(10, len(content)):].mean()
    style = np.minimum(content / best, 1.5) if best > 0 else content
    score = np.where(allowed, (0.9 - share) * style + share * together + 0.10 * quality, -1.0)

    chosen, per_seed = [], {}
    while len(chosen) < limit:
        penalty = np.max([similarity(np.sqrt(((vectors - vectors[c]) ** 2).sum(axis=1))) for c in chosen], axis=0) if chosen else 0
        value = np.where(score > 0, score - VARIETY * penalty, -1e9)
        value[chosen] = -1e9
        for seed, n in per_seed.items():
            if n >= PER_SEED and len(order) > 1:
                value[weighted.argmax(axis=0) == order.index(seed)] -= 0.5
        n = int(value.argmax())
        if value[n] <= -1e8:
            break
        chosen.append(n)
        best = order[int(weighted[:, n].argmax())]
        per_seed[best] = per_seed.get(best, 0) + 1
    items = []
    for n in chosen:
        seed = order[int(weighted[:, n].argmax())]
        alike = close[order.index(seed), n] >= MIN_MATCH
        if not alike and n in source:  # chosen for what people open, not for how he plays
            items.append({"player_id": ids[n], "because_of": None, "similarity": None, "shared": [], "also_viewed_with": source[n], "archetype": blended(db).at[ids[n], "archetype"]})
            continue
        shared = [t for t in explain(db, seed, ids[n], "seasons")["alike"] if t["high"]][:3]
        items.append({
            "player_id": ids[n], "because_of": seed, "similarity": float(close[order.index(seed), n]), "shared": [t["label"].lower().removeprefix("shots: ") for t in shared],
            "also_viewed_with": source.get(n) if together[n] > 0.3 else None, "archetype": blended(db).at[ids[n], "archetype"],
        })
    return {"basis": "interests", "items": _describe(db, items)}


def _describe(db, items: list[dict]) -> list[dict]:
    """Each player's own strengths and a short role name, instead of the label of his group."""
    season = load_season(db)
    for item in items:
        pid = item["player_id"]
        item["traits"] = season.traits(pid) if season and pid in season.index else []
        item["role"] = role_name(item.get("archetype"))
    return items


def _starters(db, ids, allowed, quality, limit) -> list[dict]:
    """Nothing known about the person yet: regular starters, by quality and by what people open,
    at most two of each role so the list is not one kind of player."""
    frame, folk = blended(db), data.people(db)
    seen = viewers(db, 30)
    popular = np.array([seen.get(p, 0.0) for p in ids], dtype=float)
    popular = popular / popular.max() if popular.max() > 0 else popular
    regular = np.array([p in folk.index and folk.at[p, "gp"] >= STARTER_GAMES and (folk.at[p, "mpg"] or 0) >= STARTER_MINUTES for p in ids])
    score = np.where(allowed & regular, (1 - POPULAR_SHARE) * quality + POPULAR_SHARE * popular, -1.0)
    out, per_role = [], {}
    for n in np.argsort(-score, kind="stable"):
        if score[n] < 0:
            break
        kind = frame.at[ids[n], "archetype"] if ids[n] in frame.index else None
        if per_role.get(kind, 0) >= PER_ROLE:
            continue
        per_role[kind] = per_role.get(kind, 0) + 1
        out.append({"player_id": ids[n], "because_of": None, "similarity": None, "shared": [], "also_viewed_with": None, "archetype": kind})
        if len(out) == limit:
            break
    return out


def team_needs(db, team_id: int, without: set[int] | None = None) -> dict[str, float]:
    """Minutes-weighted skills of a squad against the average squad, in standard deviations of teams.
    without: players left out of this team's squad (one who is leaving)."""
    folk = data.people(db)
    profiles = load_profiles(db)
    squads: dict[int, list[dict]] = {}
    for p, row in folk.iterrows():
        if p in profiles and row.team == row.team and not (without and p in without and int(row.team) == team_id):
            squads.setdefault(int(row.team), []).append(profiles[p])
    means = {t: {k: float(np.average([p["z"][k] for p in squad], weights=[p["mins"] for p in squad])) for k in SKILLS} for t, squad in squads.items()}
    if team_id not in means:
        return {}
    return {k: (means[team_id][k] - np.mean([m[k] for m in means.values()])) / (np.std([m[k] for m in means.values()]) or 1) for k in SKILLS}


def team_targets(db, team_id: int, limit: int = 8, max_age: int | None = None, position: str | None = None) -> dict | None:
    """Players elsewhere who are strong where this team is weak."""
    needs = team_needs(db, team_id)
    if not needs:
        return None
    folk, profiles = data.people(db), load_profiles(db)
    # Scoring is left out: every star scores, and it would put the same names on every list.
    gaps = {k: max(0.0, -v) for k, v in needs.items() if k != "scoring"}
    total = sum(gaps.values()) or 1
    scored = []
    for p, profile in profiles.items():
        if p not in folk.index or folk.at[p, "team"] == team_id or profile["games"] < 30 or profile["mpg"] < 15:
            continue
        if max_age is not None and (folk.at[p, "age"] or 99) > max_age:
            continue
        if position and position.lower() not in folk.at[p, "position"].lower():
            continue
        fills = sum(g * profile["z"][k] for k, g in gaps.items()) / total
        reasons = sorted((k for k in gaps if gaps[k] > 0.3 and profile["z"][k] > 0.5), key=lambda k: -gaps[k] * profile["z"][k])[:3]
        if reasons:
            scored.append((fills + STAR_WEIGHT * profile["score"] / 100, p, reasons))
    scored.sort(key=lambda s: -s[0])
    picked, positions = [], {}
    for _, p, reasons in scored:
        kind = main_position(profiles[p])
        if not position and positions.get(kind, 0) >= max(2, limit // 2):
            continue
        positions[kind] = positions.get(kind, 0) + 1
        picked.append({"player_id": p, "score": profiles[p]["score"], "reasons": [SKILLS[k] for k in reasons]})
        if len(picked) == limit:
            break
    ranked = sorted(needs.items(), key=lambda kv: kv[1])
    return {"needs": [{"label": SKILLS[k], "z": float(v)} for k, v in ranked], "targets": picked}


# ------------------------------------------------------------------ replacing a player
# "Who could the Lakers sign to play next to Luka Dončić and do what LeBron James does, now that he is leaving?"
# Three things, each measured, then weighed (a judgement, written down in docs part 27):
#   like      plays like the player who leaves: the learned similarity (style_model), over his seasons
#   level     is as good: the overall score (insight_service), so a player who only looks alike does not win
#   fit       fits next to the partners: covers their weaker skills without needing the same ball (player_fit's rule)
REPLACE_WEIGHTS = {"like": 0.45, "level": 0.35, "fit": 0.20}
REPLACE_GAMES, REPLACE_MINUTES = 30, 20  # and a candidate shares a listed position with the player who leaves (style_model.shares_position)


def _fit_next_to(partner: dict, p: dict) -> float:
    """player_fit's rule without the candidate's own quality (counted apart, as level)."""
    needs = partner["z"]
    fills = sum(max(0, -needs[k]) * p["z"][k] for k in SKILLS if k != "scoring") / 3
    overlap = 14 * max(0, (partner["usg_pct"] or 0.2) + (p["usg_pct"] or 0.2) - 0.50)
    same = 0.9 if main_position(partner) == main_position(p) else 0
    spacing = 0.35 * p["z"]["spacing"] if needs["spacing"] < 0 else 0
    return fills + spacing - overlap - same


def _z(values: np.ndarray) -> np.ndarray:
    return (values - values.mean()) / (values.std() or 1)


def _ranked(db, team_id: int | None, leaving_id: int, partner_ids: list[int], max_age: int | None = None) -> dict | None:
    """Every candidate to take over `leaving_id`'s role, with the three measures and the weighed total."""
    profiles, folk = load_profiles(db), data.people(db)
    ids, vectors = matrix(db)
    place = {p: n for n, p in enumerate(ids)}
    gone = profiles.get(leaving_id)
    if gone is None or leaving_id not in place:
        return None
    team_id = team_id or gone["nba_team_id"]
    partners = [profiles[p] for p in partner_ids if p in profiles and p != leaving_id]
    likeness = similarity(np.sqrt(((vectors - vectors[place[leaving_id]]) ** 2).sum(axis=1)))
    pool = [p for p in profiles.values()
            if p["player_id"] in place and p["player_id"] in folk.index and p["player_id"] != leaving_id and p["player_id"] not in partner_ids
            and folk.at[p["player_id"], "team"] != team_id and p["games"] >= REPLACE_GAMES and p["mpg"] >= REPLACE_MINUTES
            and shares_position(folk.at[leaving_id, "position"] if leaving_id in folk.index else None, folk.at[p["player_id"], "position"])
            and (max_age is None or (folk.at[p["player_id"], "age"] or 99) <= max_age)]
    if not pool:
        return None
    like = np.array([likeness[place[p["player_id"]]] for p in pool])
    level = np.array([min(p["score"], gone["score"]) for p in pool], dtype=float)  # better than him is no extra credit
    fit = np.array([np.mean([_fit_next_to(q, p) for q in partners]) for p in pool]) if partners else np.zeros(len(pool))
    total = REPLACE_WEIGHTS["like"] * _z(like) + REPLACE_WEIGHTS["level"] * _z(level) + (REPLACE_WEIGHTS["fit"] * _z(fit) if partners else 0)
    return {"team_id": team_id, "gone": gone, "partners": partners, "pool": pool, "like": like, "level": level, "fit": fit, "total": total,
            "profiles": profiles, "folk": folk}


def replacement(db, team_id: int | None, leaving_id: int, partner_ids: list[int], limit: int = 6, max_age: int | None = None) -> dict | None:
    """Players elsewhere who could take over the role of `leaving_id`, next to `partner_ids`, on `team_id`."""
    r = _ranked(db, team_id, leaving_id, partner_ids, max_age)
    if r is None:
        return None
    team_id, gone, partners, pool, like, fit, total = r["team_id"], r["gone"], r["partners"], r["pool"], r["like"], r["fit"], r["total"]
    order = np.argsort(-total)[:limit]
    before, after = team_needs(db, team_id), team_needs(db, team_id, {leaving_id})
    lost = sorted((k for k in SKILLS if before.get(k, 0) - after.get(k, 0) > 0.15), key=lambda k: after[k] - before[k])[:3] if before else []
    picked = []
    for n in order:
        p = pool[n]
        shared = [t["label"].lower().removeprefix("shots: ") for t in explain(db, leaving_id, p["player_id"], "seasons")["alike"] if t["high"]][:3]
        covers = sorted({SKILLS[k] for q in partners for k in SKILLS if k != "scoring" and q["z"][k] < -0.25 and p["z"][k] > 0.5})[:3]
        picked.append({"player_id": p["player_id"], "like": float(like[n]), "score": int(p["score"]), "fit": float(fit[n]), "fit_rank": int((fit > fit[n]).sum()) + 1, "shared": shared, "covers": covers,
                       "usage": float((p["usg_pct"] or 0) * 100)})
    own_fit = float(np.mean([_fit_next_to(q, gone) for q in partners])) if partners else None
    return {"team_id": team_id, "leaving": {"player_id": leaving_id, "score": int(gone["score"]), "fit": own_fit}, "partners": [q["player_id"] for q in partners],
            "lost": [SKILLS[k] for k in lost], "candidates": picked, "pool": len(pool),
            "fit_rank": None if own_fit is None else int((fit > own_fit).sum()) + 1}  # where he himself would stand among the candidates


def replacement_for(db, leaving_id: int, partner_ids: list[int] | None = None, limit: int = 6) -> dict | None:
    """The replacement list as the player and team pages show it: next to his team's two best other players (by
    overall score, 20+ minutes a game) unless partners are given, with each candidate's projected points next
    season (projection_service, an 80% range) beside the ranking, which itself stays on the seasons played."""
    from app.services.projection_service import projections

    profiles = load_profiles(db)
    gone = profiles.get(leaving_id)
    if gone is None:
        return None
    if partner_ids is None:
        mates = [p for p in profiles.values() if p["nba_team_id"] == gone["nba_team_id"] and p["player_id"] != leaving_id and p["mpg"] >= 20]
        partner_ids = [p["player_id"] for p in sorted(mates, key=lambda p: -p["score"])[:2]]
    result = replacement(db, None, leaving_id, partner_ids, limit)
    if result is None:
        return None
    ahead = projections("next")
    for c in [result["leaving"], *result["candidates"]]:
        row = ahead["players"].get(str(c["player_id"]))
        c["next_points"] = row.get("points") if row else None
    return result | {"weights": REPLACE_WEIGHTS, "next_season": ahead["next"]}


def replacement_case(db, team_id: int | None, leaving_id: int, partner_ids: list[int], candidate_id: int) -> dict | None:
    """Why one player stands where he does among the candidates to take over `leaving_id`'s role ("why is Murray the
    ideal replacement for Booker?"): the same three measures as replacement(), his place on each, and where the two
    players are alike and apart. A player outside the candidates gets the rule that left him out."""
    r = _ranked(db, team_id, leaving_id, partner_ids)
    if r is None:
        return None
    pool, like, level, fit, total, folk = r["pool"], r["like"], r["level"], r["fit"], r["total"], r["folk"]
    ids = [p["player_id"] for p in pool]
    out = {"team_id": r["team_id"], "leaving": {"player_id": leaving_id, "score": int(r["gone"]["score"])}, "pool": len(pool),
           "partners": [q["player_id"] for q in r["partners"]], "weights": {k: v for k, v in REPLACE_WEIGHTS.items() if k != "fit" or r["partners"]}}
    if candidate_id not in ids:
        p = r["profiles"].get(candidate_id)
        if candidate_id == leaving_id:
            reason = "he is the player who leaves"
        elif candidate_id in out["partners"]:
            reason = "he is one of the players the replacement plays next to"
        elif p is None or candidate_id not in folk.index:
            reason = "he has no full profile in the current season"
        elif folk.at[candidate_id, "team"] == r["team_id"]:
            reason = "he already plays for the same team, and the candidates come from other teams"
        elif not shares_position(folk.at[leaving_id, "position"] if leaving_id in folk.index else None, folk.at[candidate_id, "position"]):
            reason = f"the candidates share a position with him, and {folk.at[candidate_id, 'position'].lower()} and {str(folk.at[leaving_id, 'position']).lower()} do not"
        else:
            reason = f"the candidates played {REPLACE_GAMES}+ games at {REPLACE_MINUTES}+ minutes a game, and he played {p['games']} at {p['mpg']:.1f}"
        return out | {"candidate": {"player_id": candidate_id}, "in_pool": False, "reason": reason}
    n = ids.index(candidate_id)
    order = list(np.argsort(-total))
    z = {"like": _z(like)[n], "level": _z(level)[n], **({"fit": _z(fit)[n]} if r["partners"] else {})}
    p = pool[n]
    ex = explain(db, leaving_id, candidate_id, "seasons")
    top = pool[order[0]]
    return out | {
        "in_pool": True,
        "candidate": {"player_id": candidate_id, "rank": order.index(n) + 1, "like": float(like[n]), "like_rank": int((like > like[n]).sum()) + 1,
                      "score": int(p["score"]), "score_rank": int(sum(q["score"] > p["score"] for q in pool)) + 1,
                      "fit_rank": int((fit > fit[n]).sum()) + 1 if r["partners"] else None, "z": {k: float(v) for k, v in z.items()}},
        "top": None if order[0] == n else {"player_id": top["player_id"], "like": float(like[order[0]]), "score": int(top["score"])},
        "next": None if order.index(n) + 1 >= len(order) else {"player_id": pool[order[order.index(n) + 1]]["player_id"]},
        "alike": ex["alike"], "apart": ex["apart"], "typical_like": float(np.median(like)),
    }
