"""Which season, and which games of it, a request is about.

A scope is a season ("2025-26") and a kind of games:
  regular   the regular season, in the usual tables (player_box_scores, ...)
  playoffs  the playoffs, in postseason_<table> with season_type = 'Playoffs'
  playin    the play-in tournament, in postseason_<table> with season_type = 'PlayIn'
Play-in games never count toward the playoffs, as on NBA.com.

Every request carries one (`?season=2024-25&type=playoffs`, read by ScopeMiddleware; the current
season's regular season otherwise). Services ask `scope()` when they build SQL, and the cache keys
include it, so the same code serves every season. Code outside a request (scripts, evaluation) sets
one with `use_scope`.
"""

from __future__ import annotations

import os
import re
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from urllib.parse import parse_qs

from dotenv import load_dotenv
from fastapi.responses import JSONResponse

load_dotenv()

_SEASON = re.compile(r"\d{4}-\d{2}")

# The seasons the site offers, newest first, and the one it opens on.
SEASONS = tuple(s.strip() for s in os.getenv("SEASONS", "2025-26,2024-25,2023-24").split(",") if s.strip())
CURRENT_SEASON = os.getenv("CURRENT_SEASON", os.getenv("ACTIVE_SEASON", "2025-26")).strip()
if not SEASONS or not all(_SEASON.fullmatch(s) for s in SEASONS) or CURRENT_SEASON not in SEASONS:
    raise RuntimeError("SEASONS must look like 2025-26,2024-25 and include CURRENT_SEASON")

KINDS = {"regular": "Regular season", "playoffs": "Playoffs", "playin": "Play-in"}
_SEASON_TYPE = {"playoffs": "Playoffs", "playin": "PlayIn"}  # the NBA's name, in the season_type column
# Tables that have a postseason_<table> copy. Others (games, player_game_logs, documents, vectors)
# hold the regular season only.
POSTSEASON_TABLES = {"player_season_stats", "player_advanced_stats", "player_box_scores", "team_box_scores",
                     "team_period_scores", "player_matchups", "player_pairs", "shot_charts", "player_part_stats", "team_part_stats"}


def kind_of_game(game_id: str) -> str:
    """NBA game ids say what they are: 002... regular season, 004... playoffs, 005... play-in."""
    return {"4": "playoffs", "5": "playin"}.get(str(game_id)[2:3], "regular")


@dataclass(frozen=True)
class Scope:
    season: str
    kind: str = "regular"

    def __post_init__(self):
        if not _SEASON.fullmatch(self.season) or self.kind not in KINDS:
            raise ValueError(f"unknown scope {self.season} {self.kind}")

    @property
    def regular(self) -> bool:
        return self.kind == "regular"

    @property
    def sql(self) -> str:
        """The season as an SQL literal; safe, the pattern was checked."""
        return f"'{self.season}'"

    @property
    def label(self) -> str:
        return self.season if self.regular else f"{self.season} {KINDS[self.kind].lower()}"

    def table(self, name: str) -> str:
        """The table that holds this kind of games."""
        if self.regular:
            return name
        if name not in POSTSEASON_TABLES:
            raise LookupError(f"{name} holds the regular season only")
        return f"postseason_{name}"

    def where(self, alias: str = "") -> str:
        """The condition that keeps this season and kind, e.g. where(\"b\") -> b.season = '2025-26' ..."""
        prefix = f"{alias}." if alias else ""
        condition = f"{prefix}season = {self.sql}"
        return condition if self.regular else f"{condition} and {prefix}season_type = '{_SEASON_TYPE[self.kind]}'"

    @property
    def key(self) -> tuple[str, str]:
        return (self.season, self.kind)


_current: ContextVar[Scope] = ContextVar("scope")
_default = Scope(CURRENT_SEASON)


def scope() -> Scope:
    return _current.get(_default)


_pinned = False


def pin_season(season: str, kind: str = "regular") -> None:
    """The scope of the whole process, in every thread, when nothing else is set: for scripts whose
    results belong to one season (the frozen evaluations are about the 2024-25 regular season).
    The chat then also knows only that season, as when the database held one (see chat_seasons)."""
    global _default, _pinned
    _default, _pinned = Scope(season, kind), True


_request_pin: ContextVar[Scope | None] = ContextVar("request_pin", default=None)


def chat_seasons() -> tuple[list[str], bool]:
    """The seasons the chat may answer about, and whether it knows the playoffs and the play-in.
    Pinned (an evaluation, or one request in test mode): the one season, regular season only, so questions
    about other seasons or the playoffs are declined exactly as when the frozen test sets were labelled."""
    if _pinned:
        return [_default.season], False
    if (pinned := _request_pin.get()) is not None:
        return [pinned.season], False
    return list(SEASONS), True


@contextmanager
def pin_request(season: str):
    """One request answered as an evaluation answers it (the Scout page's test mode): that season's regular
    season only, with the single-season reader. Unlike pin_season, the rest of the process is untouched."""
    token = _request_pin.set(Scope(season))
    try:
        with use_scope(season):
            yield scope()
    finally:
        _request_pin.reset(token)


def make_scope(season: str | None = None, kind: str | None = None) -> Scope:
    """A scope from request values; ValueError when the site does not offer it."""
    season = season or CURRENT_SEASON
    if season not in SEASONS:
        raise ValueError(f"The season {season} is not on this site. Seasons: {', '.join(SEASONS)}.")
    if (kind or "regular") not in KINDS:
        raise ValueError(f"Unknown type {kind}. Types: {', '.join(KINDS)}.")
    return Scope(season, kind or "regular")


@contextmanager
def use_scope(season: str | Scope, kind: str = "regular"):
    """Run a block for another season or kind; outside requests, or for one part of an answer."""
    token = _current.set(season if isinstance(season, Scope) else Scope(season, kind))
    try:
        yield scope()
    finally:
        _current.reset(token)


class ScopeMiddleware:
    """Reads ?season= and ?type= of every request into the scope (plain ASGI, so the value reaches
    the endpoint's worker thread and its background tasks)."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, receive_scope, receive, send):
        if receive_scope["type"] != "http":
            return await self.app(receive_scope, receive, send)
        query = parse_qs(receive_scope.get("query_string", b"").decode())
        season, kind = (query.get("season") or [None])[0], (query.get("type") or [None])[0]
        if not season and not kind:
            return await self.app(receive_scope, receive, send)
        try:
            chosen = make_scope(season, kind)
        except ValueError as error:
            return await JSONResponse({"detail": str(error)}, status_code=422)(receive_scope, receive, send)
        token = _current.set(chosen)
        try:
            await self.app(receive_scope, receive, send)
        finally:
            _current.reset(token)
