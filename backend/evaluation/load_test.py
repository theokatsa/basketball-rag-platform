"""C1 of the scaling experiment: many scouts using the site at once. Writes results/load_test.md and .json.

    ..\\.venv\\Scripts\\python.exe -m evaluation.load_test --base http://localhost:8003 --pid <server pid>

Run it against a server started without a language model (GEMINI_API_KEY and OPENROUTER_API_KEY set empty in its
environment: .env does not override them), so chat questions are read by the rules and answered from the database,
and no credit is spent. It measures the platform (API, calculations, database), not a model provider.

Each virtual scout opens pages one after another, as a person does, with a pause between pages (think time,
1 s on average, random). A page is the requests the browser makes for it, sent together:
  home 15%       season summary, team summaries
  top 15%        player directory, season totals
  player 35%     the player, his seasons, game logs, shots, similar players, also viewed
  team 10%       the team's seasons and similar teams
  game 10%       one game and its play-by-play
  chat 15%       one question to /ask (rules, not logged), from the comparison and dev question kinds
The players, teams, games and questions are drawn at random (seed), the same for every level.

For each number of scouts at once (1, 5, 10, 25, 50, 100) the scouts run for a fixed time after a warm-up; the
report gives pages and requests per second, page and request times (median, 95th percentile), errors, and the
server process's CPU and memory (psutil, sampled every second). Client and server run on the same laptop, so the
client's own work is part of the load; that is said with the results.
"""

import argparse
import asyncio
import json
import random
import statistics
import sys
import time
from collections import defaultdict
from pathlib import Path

import httpx
import psutil

sys.stdout.reconfigure(encoding="utf-8")
OUT = Path(__file__).parent / "results"
QUESTIONS = [
    "Who led the league in points per game?", "How many rebounds per game did Domantas Sabonis average?",
    "Who had the most assists in a single game?", "Which team won the most games?", "Top three players in blocks per game",
    "How many points did Jalen Brunson score since the all-star break?", "Who hit the most buzzer-beaters?",
    "Jayson Tatum points per game at home", "Best three point shooters on the Celtics, at least 100 attempts",
    "Which team scored the most points per game?", "LeBron James points per game each season", "Who had the most double-doubles?",
]
MIX = [("home", .15), ("top", .15), ("player", .35), ("team", .10), ("game", .10), ("chat", .15)]


def percentile(values, q):
    if not values:
        return None
    values = sorted(values)
    return values[min(len(values) - 1, int(round(q / 100 * (len(values) - 1))))]


class Scout:
    def __init__(self, client, rng, catalog, record):
        self.client, self.rng, self.catalog, self.record = client, rng, catalog, record

    def requests_for(self, page):
        c, r = self.catalog, self.rng
        if page == "home":
            return [("GET", "/season-summary", None), ("GET", "/team-summaries", None)]
        if page == "top":
            return [("GET", "/players/directory", None), ("GET", "/players/totals", None)]
        if page == "player":
            p = r.choice(c["players"])
            return [("GET", f"/players/{p}", None), ("GET", f"/players/{p}/season-stats", None), ("GET", f"/players/{p}/game-logs", None),
                    ("GET", f"/players/{p}/shots", None), ("GET", f"/players/{p}/similar", None), ("GET", f"/players/{p}/also-viewed", None)]
        if page == "team":
            t = r.choice(c["teams"])
            return [("GET", f"/teams/{t}/seasons", None), ("GET", f"/insights/teams/{t}/similar", None)]
        if page == "game":
            g = r.choice(c["games"])
            return [("GET", f"/games/{g}", None), ("GET", f"/games/{g}/play-by-play", None)]
        return [("POST", "/ask", {"question": r.choice(QUESTIONS), "reader": "rules", "log": False})]

    async def one(self, page, method, path, body):
        start = time.perf_counter()
        try:
            resp = await (self.client.post(path, json=body) if method == "POST" else self.client.get(path))
            ok = resp.status_code < 500
            status = resp.status_code
            cached = resp.headers.get("x-cache") == "hit"
        except httpx.HTTPError as error:
            ok, status, cached = False, type(error).__name__, False
        ms = (time.perf_counter() - start) * 1000
        self.record("request", page, path.split("/")[1] if page != "player" else "players/{id}/" + (path.split("/")[3] if path.count("/") > 2 else ""), ms, ok, status, cached)
        return ok

    async def run(self, until, think):
        while time.perf_counter() < until:
            page = self.rng.choices([m for m, _ in MIX], [w for _, w in MIX])[0]
            start = time.perf_counter()
            oks = await asyncio.gather(*(self.one(page, m, p, b) for m, p, b in self.requests_for(page)))
            self.record("page", page, page, (time.perf_counter() - start) * 1000, all(oks), None, False)
            await asyncio.sleep(self.rng.expovariate(1 / think))


async def level(base, scouts, seconds, warmup, think, catalog, process, seed):
    events = []
    measuring = {"on": False}

    def record(kind, page, name, ms, ok, status, cached):
        if measuring["on"]:
            events.append({"kind": kind, "page": page, "name": name, "ms": ms, "ok": ok, "status": status, "cached": cached})

    limits = httpx.Limits(max_connections=scouts + 10, max_keepalive_connections=scouts + 10)
    async with httpx.AsyncClient(base_url=base, timeout=60, limits=limits) as client:
        start = time.perf_counter()
        until = start + warmup + seconds
        tasks = [asyncio.create_task(Scout(client, random.Random(seed * 1000 + i), catalog, record).run(until, think)) for i in range(scouts)]
        await asyncio.sleep(warmup)
        measuring["on"] = True
        samples, cpu_start = [], process.cpu_times()
        t0 = time.perf_counter()
        while time.perf_counter() < until:
            await asyncio.sleep(1)
            samples.append(process.memory_info().rss / 2**20)
        elapsed = time.perf_counter() - t0
        cpu = process.cpu_times()
        cpu_share = ((cpu.user - cpu_start.user) + (cpu.system - cpu_start.system)) / elapsed  # cores busy on average
        measuring["on"] = False
        await asyncio.gather(*tasks)
    pages = [e for e in events if e["kind"] == "page"]
    reqs = [e for e in events if e["kind"] == "request"]
    by_page = defaultdict(list)
    for e in pages:
        by_page[e["page"]].append(e["ms"])
    return {
        "scouts": scouts, "seconds": round(elapsed, 1), "pages": len(pages), "requests": len(reqs),
        "pages_per_s": round(len(pages) / elapsed, 2), "requests_per_s": round(len(reqs) / elapsed, 2),
        "page_p50_ms": round(percentile([e["ms"] for e in pages], 50) or 0), "page_p95_ms": round(percentile([e["ms"] for e in pages], 95) or 0),
        "request_p50_ms": round(percentile([e["ms"] for e in reqs], 50) or 0), "request_p95_ms": round(percentile([e["ms"] for e in reqs], 95) or 0),
        "cache_hits": round(sum(e["cached"] for e in reqs) / max(1, len(reqs)), 3),
        "errors": sum(not e["ok"] for e in reqs), "error_share": round(sum(not e["ok"] for e in reqs) / max(1, len(reqs)), 4),
        "server_cpu_cores": round(cpu_share, 2), "server_mb_max": round(max(samples) if samples else 0),
        "by_page": {p: {"n": len(v), "p50_ms": round(percentile(v, 50)), "p95_ms": round(percentile(v, 95))} for p, v in sorted(by_page.items())},
        "statuses": dict(sorted(((str(k), v) for k, v in __import__("collections").Counter(e["status"] for e in reqs if not e["ok"]).items()))),
    }


def catalog_of(base, seed):
    rng = random.Random(seed)
    with httpx.Client(base_url=base, timeout=120) as c:
        players = [p["player_id"] for p in c.get("/players/directory").json() if p.get("games_played") and p["games_played"] >= 20]
        teams = [t["team_id"] for t in c.get("/team-summaries").json()]
        games = [g["game_id"] for g in c.get("/games").json()]
    return {"players": rng.sample(players, min(120, len(players))), "teams": teams, "games": rng.sample(games, min(120, len(games)))}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--base", default="http://localhost:8003")
    parser.add_argument("--pid", type=int, required=True, help="the server's process id, for its CPU and memory")
    parser.add_argument("--levels", default="1,5,10,25,50,100")
    parser.add_argument("--seconds", type=int, default=60)
    parser.add_argument("--warmup", type=int, default=10)
    parser.add_argument("--think", type=float, default=1.0)
    parser.add_argument("--seed", type=int, default=20261217)
    parser.add_argument("--name", default="load_test")
    args = parser.parse_args()
    process = psutil.Process(args.pid)
    catalog = catalog_of(args.base, args.seed)
    print(f"Catalog: {len(catalog['players'])} players, {len(catalog['teams'])} teams, {len(catalog['games'])} games", flush=True)
    levels = [int(x) for x in args.levels.split(",")]
    results = []
    for n, scouts in enumerate(levels, 1):
        print(f"[{n}/{len(levels)}] {scouts} scouts at once: {args.warmup + args.seconds} s ...", flush=True)
        row = asyncio.run(level(args.base, scouts, args.seconds, args.warmup, args.think, catalog, process, args.seed))
        results.append(row)
        print(f"      {row['pages_per_s']} pages/s, {row['requests_per_s']} requests/s, page p50 {row['page_p50_ms']} ms p95 {row['page_p95_ms']} ms, "
              f"errors {row['errors']}, server CPU {row['server_cpu_cores']} cores, {row['server_mb_max']} MB", flush=True)

    lines = [f"# Load test: scouts at once (evaluation/load_test.py, {time.strftime('%Y-%m-%d %H:%M')})", "",
             f"One server process (uvicorn, one worker) without a language model; Supabase free plan over the network; client on the same laptop "
             f"({psutil.cpu_count(logical=False)} cores / {psutil.cpu_count()} threads, {round(psutil.virtual_memory().total / 2**30, 1)} GB RAM). "
             f"Think time {args.think} s on average; {args.seconds} s measured per level after {args.warmup} s warm-up.", "",
             "| Scouts at once | Pages/s | Requests/s | Page p50 ms | Page p95 ms | Request p50 ms | Request p95 ms | Errors | Cache hits | Server CPU (cores) | Server MB |",
             "|---|---|---|---|---|---|---|---|---|---|---|"]
    lines += [f"| {r['scouts']} | {r['pages_per_s']} | {r['requests_per_s']} | {r['page_p50_ms']} | {r['page_p95_ms']} | {r['request_p50_ms']} | {r['request_p95_ms']} | "
              f"{r['errors']} ({r['error_share']:.1%}) | {r['cache_hits']:.0%} | {r['server_cpu_cores']} | {r['server_mb_max']} |" for r in results]
    lines += ["", "Page times by kind of page (p50 / p95 ms):", "", "| Scouts | " + " | ".join(p for p, _ in MIX) + " |", "|---|" + "---|" * len(MIX)]
    lines += [f"| {r['scouts']} | " + " | ".join(f"{r['by_page'][p]['p50_ms']} / {r['by_page'][p]['p95_ms']}" if p in r["by_page"] else "-" for p, _ in MIX) + " |" for r in results]
    lines += ["", "Failed requests by status: " + "; ".join(f"{r['scouts']} scouts: {r['statuses']}" for r in results if r["statuses"]) if any(r["statuses"] for r in results) else ""]
    report = "\n".join(lines) + "\n"
    print("\n" + report)
    (OUT / f"{args.name}.md").write_text(report, encoding="utf-8")
    (OUT / f"{args.name}.json").write_text(json.dumps({"settings": vars(args), "levels": results}, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
