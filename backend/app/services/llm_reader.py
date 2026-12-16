"""A language model reads the question into a StatQuery (stat_query.py); it never writes a number.

The model gets the contract, the list of statistics and ten examples written for this prompt (none
from a test set), and must answer with JSON that fits the schema (structured output). A result that
does not validate is retried once with the error, then given up: the rule reader answers instead.

READER_MODEL chooses the model (default: OPENROUTER_MODEL). With READER_CACHE set to a file, answers
are kept there by model, prompt version and question, so an evaluation can be repeated exactly.

Two prompts. With one season (an evaluation pins one, see scope.chat_seasons) the model gets RULES,
the examples and the schema exactly as they were when the test sets were labelled ("reader-1").
With several seasons it also names the season and the kind of games of the question ("reader-2",
2026-11-27), and since 2026-11-28 questions across seasons and about rosters ("reader-3"): span, seasons
and roster in stat_query.py. Since 2026-11-29 ("reader-4") also the part of the game (quarters, halves,
overtime, clutch time: part in stat_query.py), judgements the numbers can inform (topic opinion, no longer
declined as "not a statistic"), and advice for a team ("who should the Lakers sign": topic other, answered
by the team-needs model). Since 2026-11-30 ("reader-5") also who could take over a leaving player's role next to others
("who could the Lakers sign to replace LeBron James next to Luka Dončić": topic other, answered by
recommend_service.replacement). Since 2026-11-30 ("reader-6") follow-ups that point into the last answer ("which players
scored those 53 points?"): the message carries that answer in short (chat_service.answer_before), and the field dates
names the day of the game it pointed at. Since 2026-12-01 ("reader-7") single plays and the flow of games are no longer
declined as not recorded: they are topic "other", answered from the play-by-play index (play_facts.py), as are the
stretches of the season, situations and streaks the fields cannot hold (rag_service.rules_first sends the clear cases
to the word-matching reader before the model is asked). The single-season prompt ("reader-1") is unchanged by all of this.
"""

from __future__ import annotations

import json
import logging
import os
import time
from dataclasses import dataclass, field
from pathlib import Path

import httpx
from pydantic import ValidationError

from app.core.config import LLM_EXTRA, LLM_HEADERS, LLM_TIMEOUT_SECONDS, ON_OPENROUTER, OPENROUTER_API_KEY, OPENROUTER_BASE_URL, OPENROUTER_MODEL
from app.core.scope import chat_seasons, scope
from app.services.metrics import PLAYER_METRICS, TEAM_METRICS
from app.services.stat_query import SEASON_FIELDS, StatQuery, json_schema

log = logging.getLogger(__name__)
PROMPT_VERSION = "reader-1"  # one season; MULTI_VERSION with several (version())
MULTI_VERSION = "reader-8"
READER_MODEL = os.getenv("READER_MODEL", "").strip() or OPENROUTER_MODEL
CACHE = os.getenv("READER_CACHE", "").strip()

RULES = """You read questions about NBA statistics and turn each into a JSON query for a database. You never answer the question and never write a statistic yourself: the database calculates everything.

The database holds the 2024-25 NBA regular season only: every player's and team's box score in every game (minutes, points, field goals, three-pointers, free throws, offensive and defensive rebounds, assists, steals, blocks, turnovers, fouls, plus-minus, the opponent and the date); each player's team, position, height, weight, age and years in the league; season advanced statistics (usage, offensive, defensive and net rating, assist, rebound and turnover rates, PIE, how opponents shoot when he guards them).

Set answerable to false, with a reason, when the database cannot answer:
- other_season_or_career: any other season, careers, all-time or franchise records, "ever", "in history", "last season", current or live games, comparing seasons.
- playoffs: playoffs, the Finals, conference finals, the play-in, the NBA Cup final.
- awards_or_draft: MVP and other awards, All-Star or All-NBA, the draft, contracts, salaries, trades.
- not_a_statistic: opinions, character, health and injuries, predictions, anything you would have to watch a game or ask someone to know.
- not_recorded: statistics that are not kept: fast-break points, second-chance points, points in the paint, points off turnovers, lead changes, times tied, largest lead, team rebounds, and-ones, PER, box plus-minus, win shares, betting lines, fantasy points, moments inside a game, a player's points by quarter.
- other: anything else outside these data.
A question that names no season, or says "this season", means 2024-25. A year alone names the season that ends in it: "2025" is 2024-25, "2024" is 2023-24.

topic:
- season: averages, totals and rates over the season or over some of its games.
- single_game: single games ranked, or a player's or team's best game ("most points in a game", "season high").
- game_count: games that meet conditions, counted ("how many 30-point games", "most games with 10 assists").
- other: the database can answer, but not with these fields: shot zones and shot types (corner threes, dunks, mid-range), who guards whom and one-on-one matchups, duos, pairs and lineups, team scoring by quarter, streaks, standings, seeds and head-to-head series, similar players, what a team needs, a player's strengths or style in words.

Fields:
- entity: "player" or "team".
- players, teams: who the question asks about by name, written in full ("LeBron James", "Boston Celtics"). Empty for questions about the whole league.
- on_teams: only players of these teams. opponents: only games against these teams.
- positions (Guard, Forward, Center), rookies (in their first season), conference (East or West): who counts.
- home (true at home, false on the road), won (true in wins, false in losses), months (1-12), last_games: which games count. Leave null or empty when the question does not say.
- conditions: filters, each {stat, basis, op, value}. basis per_game is a season average, total a season total, in_game the value in one game (for single_game and game_count). Games played: stat games, basis total. Heights in inches (6'8" is 80, 7 feet is 84). Percentages as numbers: 40 for 40%. Add a minimum only when the question states one; the database applies the usual qualifying minimums itself.
- measure: the number to rank, report, compare or average: {stat, basis, plus, divide_by, multiply}. basis per_game, total or per_36 (rates ignore it). plus: statistics added to stat ("points, rebounds and assists combined"). divide_by: a ratio of season totals ("blocks per foul": stat blocks, divide_by fouls). multiply: 1, or 100 to show a share as a percentage. null only when counting without ranking.
- For counting statistics, "per game", "average", "a game", "leader", "top scorer" mean per_game; "total", "in all", or "most X this season" without "per game" mean total.
- operation: rank (best or worst, as many as limit), value (for the named players or teams), compare (named ones side by side), count (how many), average or sum (over everyone who meets the conditions), list (everyone who meets the conditions).
- order: highest or lowest. "Fewest", "worst shooting" are lowest. For defensive rating, points allowed and turnovers, "best" is lowest.
- limit: 1 for "who has the most", else the number asked for, else 5.
- restated: the question as one plain sentence, as you understood it, with names in full.

Statistics for players: {players}
Statistics for teams: {teams}
Answer with the JSON object only."""


# Several seasons: the database, the reasons to decline and the season rules change; the rest is RULES.
_DATABASE_ONE = "The database holds the 2024-25 NBA regular season only:"
_DATABASE_MANY = "The database holds the NBA seasons {seasons}, each with its regular season, play-in tournament and playoffs kept apart:"
_DECLINE_ONE = """- other_season_or_career: any other season, careers, all-time or franchise records, "ever", "in history", "last season", current or live games, comparing seasons.
- playoffs: playoffs, the Finals, conference finals, the play-in, the NBA Cup final."""
_DECLINE_MANY = """- other_season_or_career: seasons not listed above, careers that reach before them, all-time or franchise records, "ever", "in history", current or live games, comparing the regular season with the playoffs in one question. Questions across the seasons listed (each season, added up, a change from one to another, teammates and teams) ARE answerable: see span and roster below.
- playoffs: only the NBA Cup final. The playoffs, the Finals and the play-in of the seasons above ARE in the database: answer them with season_type."""
_SEASON_ONE = """A question that names no season, or says "this season", means 2024-25. A year alone names the season that ends in it: "2025" is 2024-25, "2024" is 2023-24."""
_SEASON_MANY = """season and season_type: the season and the kind of games the question is about.
- season: the season the question names, or null when it names none; null and "this season" both mean {season}. "Last season" means {previous}. A year alone names the season that ends in it: "2025" is 2024-25, "2024" is 2023-24, and "the 2024 playoffs" are the playoffs of 2023-24.
- season_type: "playoffs" for the playoffs, the Finals, conference finals, a playoff series or round; "playin" for the play-in tournament; "regular" for the regular season. A question that names no kind of games means "{kind}".
- Everything else (averages, totals, games, minimums) is counted within that season and kind of games only.

span and seasons: questions across seasons.
- "one": one season, the season field. seasons empty.
- "each": the same question in every season of seasons, side by side: "each season", "every season", "season by season", "year by year", "over the years", "how has his scoring changed", "the leader of every season".
- "all": the seasons added up: "over the last three seasons", "since 2023", "in total across these seasons", "combined", "in the last two seasons". Averages are over all those games.
- "change": from seasons[0] to seasons[1]: "did he improve", "from last season to this season", "compared with last season", "most improved", "biggest drop". order highest is the biggest rise, lowest the biggest drop.
- seasons: oldest first; empty means every season held. "The last two seasons" are {previous} and {season}.
- A career, "all-time", "ever" or "in history" reaches before {oldest}: decline it (other_season_or_career) unless the question limits itself to these seasons.

topic "roster", with the field roster (null for every other topic): who played with whom and for which teams, over the seasons held (seasons narrows them).
- teammates: the teammates of the one player named ("who were X's teammates in 2023-24"); with two or more players, whether they were teammates, when and where ("did X and Y play together", "were X and Y teammates").
- former_teammates: the player's teammates of earlier seasons who are not his teammates now; with on_teams, the ones who play for those teams now ("which of X's old teammates are on the Lakers").
- teams: the teams the players named played for, season by season ("which teams has X played for", "was X traded", "where did X play last season").
- changed_teams: players who played for more than one team in a season (trades, moves during the season); on_teams limits it to those teams.
- played_for: players who played for every team in on_teams ("who has played for both the Lakers and the Mavericks").

part: the part of the game the numbers come from; "game" for the whole game, as in most questions.
- q1, q2, q3, q4: one quarter ("in the fourth quarter", "4th quarters", "in the third", "fourth-quarter scoring", "closing quarters" is q4). first_half, second_half: a half ("after halftime" is second_half). overtime: overtime periods.
- clutch: "in the clutch", "clutch time", "crunch time", "close and late", "when the game is on the line", "clutch scorer": the last 5 minutes of the fourth quarter or overtime with the score within 5 points. last_2_minutes: "the last two minutes", "the final two minutes of close games".
- any_quarter: single quarters ranked or counted, teams only ("most points in a quarter", "how many 40-point quarters"), with topic single_game or game_count.
- Players' numbers by part are season totals and averages (topic season), not single games and not games at home, in wins or in some months, with one exception: in the games of a day named in dates (one game), a player's quarter, half or overtime IS counted, from the play-by-play. Teams' quarters, halves and overtime are kept game by game. Quarters, halves, overtime and clutch time ARE recorded, free throws included: never decline them as not_recorded.
- A part keeps counting statistics, shooting percentages, plus-minus and minutes; not ratings, usage or scores.

topic "opinion": a judgement the numbers can inform. Do not decline it: the system answers with the numbers behind a view and says what numbers cannot show.
- Who is better ("Jokic or Embiid?"), the best or most underrated at something, who deserves an award ("who should win MVP", "Rookie of the Year favourite"), how good a player or team is, strengths and weaknesses, a team's problems, whether a team can contend, who should start or take the last shot.
- Name the players and teams. measure: the one statistic that settles it when there is one ("best rebounder": rebounds), else null. operation: compare for two or more named, value for one, rank otherwise (limit 5).
- Still decline what numbers cannot inform: injuries and health, character and private life, news, rumours and what someone said, betting.

dates: only the games on these days, as YYYY-MM-DD ("on Christmas Day 2024" is ["2024-12-25"]); empty when the question names no day. A day decides the season it falls in.

Follow-ups: the message may give earlier questions and the answer to the last one. Resolve references using both, keeping the scope and set from the question the user is referring to.
- A reference to a set ("those games", "of those", "among them", "the same players") means the intersection with that set. Carry forward every filter that defined it, then add the new conditions; do not replace the earlier filters with the new one or turn a question about a subset into a season total.
- For example, after "How many 30-point games did LeBron James have?", "In how many of those games did he have a double-double?" is still topic game_count for LeBron. Keep points >= 30 (basis in_game) and add double_doubles >= 1 (basis in_game); operation value. The answer is the number of games meeting both conditions, not his season total of double-doubles.
- Apply the same rule to any game set and any added stat or outcome ("of those games, how many had 10 assists?", "how many were wins?"). Keep the preceding season, season type, player/team, opponent, and other game filters unless the follow-up explicitly changes them. Put each per-game criterion in conditions with basis in_game.
- When a question points into one game or one quarter ("those 53 points", "that game", "in that quarter", "the second one", "him", "his team", "who else"), take the players, teams, opponents, days and part from the answer, written in full, and name them in restated.
- Who did something in one game or one quarter the answer named ("which players scored those points?", "who led them in that game?"): entity player, topic single_game, on_teams the team, opponents the other team, dates that day, part that quarter or half ("game" for the whole game), measure the statistic, operation rank, limit 10.
- The other side of that game ("and the Hornets?", "and for the other team?"): the same day and part, on_teams the other team, opponents the team of the answer.
- A question that does not point back is read on its own."""

# Several seasons: a quarter, clutch time and judgements are answerable (reader-4); the single-season prompt keeps its lines.
_NOT_RECORDED_ONE = "betting lines, fantasy points, moments inside a game, a player's points by quarter."
_NOT_RECORDED_MANY = "betting lines, fantasy points."
_NOT_STATISTIC_ONE = "- not_a_statistic: opinions, character, health and injuries, predictions, anything you would have to watch a game or ask someone to know."
_NOT_STATISTIC_MANY = "- not_a_statistic: health and injuries, character and private life, news, rumours, what someone said, betting tips, anything only watching a game or asking someone could tell. Judgements and predictions the numbers can inform are topic opinion, not declined."
_AWARDS_ONE = "- awards_or_draft: MVP and other awards, All-Star or All-NBA, the draft, contracts, salaries, trades."
_AWARDS_MANY = "- awards_or_draft: who won an award or was selected (MVP, All-Star, All-NBA), the draft, contracts, salaries and the salary cap. Who deserves an award is topic opinion; who a team should sign or trade for is topic other; who was traded is topic roster."
_OTHER_ONE = "team scoring by quarter, streaks, standings, seeds and head-to-head series, similar players, what a team needs, a player's strengths or style in words."
_OTHER_MANY = ("streaks, standings, seeds and head-to-head series, similar players, what a team needs and who it should sign, trade for or go after (\"who should the Lakers sign?\", \"what do the Knicks need?\"; teams named, players empty), who could replace a player or take over his role, also next to other players (\"who could replace LeBron next to Luka?\"; the team in teams, the player who leaves and the players who stay in players, and restated saying which is which), the ideal teammate for a player, a player's style in words."
               " Also single plays and the flow of games, which the play-by-play holds (buzzer-beaters, game-winners, go-ahead and tying shots, the last shot, the longest shots, and-ones, technical and flagrant fouls, ejections, comebacks, blown leads, lead changes, runs), one game's story (the score by quarter, the leaders), the champion and playoff series, stretches of the season the fields cannot hold (between two days, before or after the All-Star break or the trade deadline, back-to-backs, rest), situations in games (when trailing at halftime), the opponents' strength (against teams over .500), a teammate in or out (\"without LeBron\") and player streaks (games in a row): write restated with every name, day and season in full.")


def version() -> str:
    seasons, _ = chat_seasons()
    return PROMPT_VERSION if len(seasons) == 1 else MULTI_VERSION


def _multi() -> bool:
    return len(chat_seasons()[0]) > 1


def _catalog(metrics) -> str:
    return "; ".join(f"{m.key} ({m.label})" for m in metrics)


def _example(**fields) -> str:
    """One example answer; the single-season reader never sees the season fields."""
    query = StatQuery.model_validate(fields)
    return query.model_dump_json() if "season" in fields else query.model_dump_json(exclude=SEASON_FIELDS)


def _with_seasons(answer: str) -> str:
    """A single-season example as the multi-season reader sees it: every field, and no season named (null)."""
    return StatQuery.model_validate_json(answer).model_dump_json()


def _m(stat, basis="per_game", **more) -> dict:
    return {"stat": stat, "basis": basis, "plus": more.get("plus", []), "divide_by": more.get("divide_by"), "multiply": more.get("multiply", 1)}


EXAMPLES = [
    ("Who averaged the most rebounds among guards?", _example(restated="Which guard averaged the most rebounds per game?", positions=["Guard"], measure=_m("rebounds"), operation="rank", limit=1)),
    ("How many 40-point games did Luka Doncic have at home?", _example(restated="How many home games did Luka Dončić score at least 40 points in?", topic="game_count", players=["Luka Doncic"], home=True,
                                                                         conditions=[{"stat": "points", "basis": "in_game", "op": ">=", "value": 40}], operation="value")),
    ("How many of LeBron James's 30-point games were also double-doubles?", _example(restated="How many of LeBron James's games with at least 30 points also had a double-double?", topic="game_count", players=["LeBron James"],
                                                                                     conditions=[{"stat": "points", "basis": "in_game", "op": ">=", "value": 30},
                                                                                                 {"stat": "double_doubles", "basis": "in_game", "op": ">=", "value": 1}],
                                                                                     operation="value")),
    ("How many games did LeBron James have with at least 30 points and a double-double?", _example(restated="How many games did LeBron James have with at least 30 points and a double-double?", topic="game_count",
                                                                                                players=["LeBron James"], conditions=[{"stat": "points", "basis": "in_game", "op": ">=", "value": 30},
                                                                                                                                        {"stat": "double_doubles", "basis": "in_game", "op": ">=", "value": 1}], operation="value")),
    ("best three point shooters with at least 300 attempts", _example(restated="Who had the best three-point percentage with at least 300 attempts?",
                                                                      conditions=[{"stat": "tpa", "basis": "total", "op": ">=", "value": 300}], measure=_m("three_pct"), operation="rank", limit=5)),
    ("Which team allowed the fewest points per game?", _example(restated="Which team allowed the fewest points per game?", entity="team", measure=_m("opp_points"), operation="rank", order="lowest", limit=1)),
    ("What was Nikola Jokic's career high in assists?", _example(answerable=False, reason="other_season_or_career", restated="Nikola Jokić's career high in assists.", players=["Nikola Jokic"], topic="single_game", measure=_m("assists"), operation="value")),
    ("Who guards Stephen Curry best?", _example(restated="Which defender held Stephen Curry best in their matchups?", topic="other", players=["Stephen Curry"], operation="rank", limit=1)),
    ("Average age of the players who scored 25 a game", _example(restated="The average age of players who averaged at least 25 points per game.",
                                                                 conditions=[{"stat": "points", "basis": "per_game", "op": ">=", "value": 25}], measure=_m("age"), operation="average")),
    ("Most points in a game by a rookie", _example(restated="The most points a rookie scored in one game.", topic="single_game", rookies=True, measure=_m("points"), operation="rank", limit=1)),
    ("Celtics record on the road", _example(restated="The Boston Celtics' win-loss record in away games.", entity="team", teams=["Boston Celtics"], home=False, measure=_m("wins"), operation="value")),
    ("Is Ja Morant a good leader?", _example(answerable=False, reason="not_a_statistic", restated="Whether Ja Morant is a good leader.", players=["Ja Morant"], operation="value")),
]


def _season_examples() -> list[tuple[str, str]]:
    """Examples of the season fields, with the seasons the site holds (several seasons only)."""
    seasons = chat_seasons()[0]
    now, here = scope().season, scope().kind
    before = seasons[seasons.index(now) + 1] if now in seasons and seasons.index(now) + 1 < len(seasons) else now
    oldest = seasons[-1]
    ending = str(int(oldest[:4]) + 1)
    day_a, day_b = f"{int(before[:4]) + 1}-01-12", f"{int(before[:4]) + 1}-03-03"  # days of the season before
    return [
        (f"Who scored the most points in the {ending} playoffs?", _example(restated=f"Who averaged the most points per game in the {oldest} playoffs?", measure=_m("points"), operation="rank", limit=1, season=oldest, season_type="playoffs")),
        ("Jalen Brunson's assists last season", _example(restated=f"Jalen Brunson's assists per game in the {before} regular season.", players=["Jalen Brunson"], measure=_m("assists"), operation="value", season=before, season_type="regular")),
        ("Most rebounds in a game this season", _example(restated=f"The most rebounds in one game in {now}.", topic="single_game", measure=_m("rebounds"), operation="rank", limit=1, season=now, season_type=here)),
        ("How has Devin Booker's scoring changed over the years?", _example(restated=f"Devin Booker's points per game in each season from {oldest} to {now}.", players=["Devin Booker"], measure=_m("points"), operation="value",
                                                                            season=None, season_type="regular", span="each", seasons=sorted(seasons))),
        ("most total points over the last two seasons", _example(restated=f"Who scored the most points in total in {before} and {now} together?", measure=_m("points", "total"), operation="rank", limit=1,
                                                                 season=None, season_type="regular", span="all", seasons=sorted({before, now}))),
        ("biggest jump in assists from last season", _example(restated=f"Which players' assists per game rose the most from {before} to {now}?", measure=_m("assists"), operation="rank", limit=5,
                                                              season=None, season_type="regular", span="change", seasons=sorted({before, now}))),
        ("Did Paul George and Kawhi Leonard ever play together?", _example(restated=f"Were Paul George and Kawhi Leonard teammates in any season from {oldest} to {now}?", topic="roster", roster="teammates",
                                                                           players=["Paul George", "Kawhi Leonard"], operation="value", season=None, season_type="regular")),
        (f"Who changed teams during the {oldest} season?", _example(restated=f"Which players played for more than one team during the {oldest} regular season?", topic="roster", roster="changed_teams", operation="list",
                                                                    season=oldest, season_type="regular", seasons=[oldest])),
        ("Which of Trae Young's former teammates are on the Knicks?", _example(restated="Which players who were Trae Young's teammates in earlier seasons play for the New York Knicks now?", topic="roster", roster="former_teammates",
                                                                              players=["Trae Young"], on_teams=["New York Knicks"], operation="list", season=None, season_type="regular")),
        # reader-6: follow-ups that point into the answer before (written for this prompt; none from a test set). Two
        # different ones, so the model learns to take the names from the answer it is given rather than copy these.
        (f"who scored them?\n(Earlier questions in this conversation, oldest first: 1. The most points a team scored in a single quarter in {before}.)"
         f"\n(The answer to the last question: The Denver Nuggets scored 44 points in the third quarter against the Utah Jazz on 12 January {day_a[:4]}, the most in one quarter."
         f" Table (# | Team | Opponent | Date | Points): 1 | Denver Nuggets (third quarter) | Utah Jazz | {day_a} | 44.)",
         _example(restated=f"Which Denver Nuggets players scored the points in the third quarter against the Utah Jazz on 12 January {day_a[:4]}?", entity="player", topic="single_game",
                  on_teams=["Denver Nuggets"], opponents=["Utah Jazz"], dates=[day_a], part="q3", measure=_m("points"), operation="rank", limit=10, season=before, season_type="regular")),
        (f"and who had the most assists for the other team?\n(Earlier questions in this conversation, oldest first: 1. The biggest win in {before}.)"
         f"\n(The answer to the last question: The Phoenix Suns beat the Portland Trail Blazers by 41 points at home on 3 March {day_b[:4]}, the biggest win."
         f" Table (# | Team | Opponent | Date | Point difference): 1 | Phoenix Suns | Portland Trail Blazers | {day_b} | 41.)",
         _example(restated=f"Which Portland Trail Blazers player had the most assists against the Phoenix Suns on 3 March {day_b[:4]}?", entity="player", topic="single_game",
                  on_teams=["Portland Trail Blazers"], opponents=["Phoenix Suns"], dates=[day_b], measure=_m("assists"), operation="rank", limit=1, season=before, season_type="regular")),
        # reader-4: parts of the game, judgements, a team's needs (written for this prompt; none from a test set)
        ("Who scored the most third-quarter points this season?", _example(restated=f"Who scored the most points in total in third quarters in {now}?", measure=_m("points", "total"), operation="rank", limit=1,
                                                                            season=now, season_type=here, part="q3")),
        ("best clutch scorer", _example(restated="Which player averaged the most points per game in clutch time?", measure=_m("points"), operation="rank", limit=1, season=None, season_type="regular", part="clutch")),
        ("Which team wins second halves by the most?", _example(restated="Which team has the best point difference per game in second halves?", entity="team", measure=_m("margin"), operation="rank", limit=1,
                                                                season=None, season_type="regular", part="second_half")),
        ("Most points by a team in one quarter", _example(restated="The most points a team scored in a single quarter.", entity="team", topic="single_game", measure=_m("points"), operation="rank", limit=1,
                                                          season=None, season_type="regular", part="any_quarter")),
        ("Who is better, Jayson Tatum or Jaylen Brown?", _example(restated="Who is the better player, Jayson Tatum or Jaylen Brown?", topic="opinion", players=["Jayson Tatum", "Jaylen Brown"], operation="compare",
                                                                  season=None, season_type="regular")),
        ("Who should the Knicks trade for?", _example(restated="Which players would fill the New York Knicks' needs, as trade or signing targets?", topic="other", entity="team", teams=["New York Knicks"], operation="rank",
                                                      season=None, season_type="regular")),
        # reader-5: replacing a player (written for this prompt; none from a test set)
        ("Who could the Heat get to replace Jimmy Butler next to Bam Adebayo?", _example(restated="Which players not on the Miami Heat could take over Jimmy Butler's role next to Bam Adebayo, as signings or trades?", topic="other", entity="player",
                                                                                         teams=["Miami Heat"], players=["Jimmy Butler", "Bam Adebayo"], operation="rank", season=None, season_type="regular")),
        ("Who deserves MVP this year?", _example(restated=f"Which players have the strongest case for MVP in {now}?", topic="opinion", operation="rank", limit=5, season=now, season_type="regular")),
        ("Is Ja Morant injured?", _example(answerable=False, reason="not_a_statistic", restated="Whether Ja Morant is injured.", players=["Ja Morant"], operation="value", season=None, season_type="regular")),
    ]


def system_prompt() -> str:
    rules = RULES
    if _multi():
        seasons = chat_seasons()[0]
        now = scope().season if scope().season in seasons else seasons[0]
        previous = seasons[seasons.index(now) + 1] if seasons.index(now) + 1 < len(seasons) else f"the season before {now} (not in the database)"
        for one, many in ((_DATABASE_ONE, _DATABASE_MANY.replace("{seasons}", ", ".join(sorted(seasons)))), (_DECLINE_ONE, _DECLINE_MANY),
                          (_SEASON_ONE, _SEASON_MANY.replace("{season}", now).replace("{previous}", previous).replace("{kind}", scope().kind).replace("{oldest}", min(seasons))),
                          (_NOT_RECORDED_ONE, _NOT_RECORDED_MANY), (_NOT_STATISTIC_ONE, _NOT_STATISTIC_MANY), (_AWARDS_ONE, _AWARDS_MANY), (_OTHER_ONE, _OTHER_MANY)):
            if one not in rules:  # RULES was edited: the multi-season prompt would silently keep the old line
                raise RuntimeError(f"system_prompt: {one[:40]!r} is no longer in RULES")
            rules = rules.replace(one, many)
    return rules.replace("{players}", _catalog(PLAYER_METRICS)).replace("{teams}", _catalog(TEAM_METRICS))


@dataclass
class Reading:
    query: StatQuery | None
    model: str = READER_MODEL
    ms: int = 0
    prompt_tokens: int = 0
    completion_tokens: int = 0
    error: str = ""
    raw: list[str] = field(default_factory=list)


_memory: dict[str, Reading] = {}
NO_CREDIT_PAUSE = 600  # seconds: after "no credit" (HTTP 402) or "limit reached" (429) the model is not asked for a while
_paused_until = 0.0


def available() -> bool:
    """False for a while after the provider said there is no credit, or that the limit is reached (Gemini's free tier
    allows 20 requests a day per model): every question would fail the same way, slowly, and each answer would carry a
    warning that the model "could not use this question" when it was never able to."""
    return bool(OPENROUTER_API_KEY) and time.time() >= _paused_until


def refused(error: object) -> bool:
    """Whether a failed request means no credit (402) or the limit reached (429), so asking again soon is pointless."""
    return any(code in str(error) for code in ("HTTP 402", "HTTP 429", "(402)", "(429)"))


def pause() -> None:
    global _paused_until
    _paused_until = time.time() + NO_CREDIT_PAUSE


def _key(question: str, previous: str | None, history: list[str] | None = None, before: str | None = None) -> str:
    parts = [READER_MODEL, version(), question.strip(), (previous or "").strip()]
    if _multi():  # "this season" depends on the season the site shows
        parts.append(f"{scope().season} {scope().kind}")
    tail = [h.strip() for h in history] if history else []
    return json.dumps(parts + tail + ([f"answer: {before.strip()}"] if before else []), ensure_ascii=False)  # without history and answer: the key of before


def _load_cache() -> dict[str, dict]:
    if not CACHE or not Path(CACHE).exists():
        return {}
    out = {}
    for line in Path(CACHE).read_text(encoding="utf-8").splitlines():
        if line.strip():
            item = json.loads(line)
            out[item["key"]] = item
    return out


_disk = _load_cache()


def _messages(question: str, previous: str | None, retry: str | None, history: list[str] | None = None, before: str | None = None) -> list[dict]:
    messages = [{"role": "system", "content": system_prompt()}]
    examples = [(q, _with_seasons(a)) for q, a in EXAMPLES] + _season_examples() if _multi() else EXAMPLES
    for asked, answer in examples:
        messages += [{"role": "user", "content": f"Question: {asked}"}, {"role": "assistant", "content": answer}]
    if history:  # a conversation: resolve "he", "and at home?" and "what about Jokic?" from the earlier questions
        earlier = "; ".join(f"{n}. {h}" for n, h in enumerate(history, 1))
        text = f"Question: {question}\n(Earlier questions in this conversation, oldest first: {earlier})"
    else:
        text = f"Question: {question}" + (f"\n(The question before it was: {previous})" if previous else "")
    if before:  # the answer to the last question, so "those points" and "that game" can be found in it (reader-6)
        text += f"\n(The answer to the last question: {before})"
    messages.append({"role": "user", "content": text})
    if retry:
        messages += [{"role": "assistant", "content": retry.split("\n", 1)[1] if "\n" in retry else "{}"},
                     {"role": "user", "content": f"That was not valid: {retry.split(chr(10), 1)[0]}. Answer again with the JSON object only."}]
    return messages


def _call(messages: list[dict]) -> tuple[str, dict]:
    response = httpx.post(
        f"{OPENROUTER_BASE_URL}/chat/completions",
        headers={"Authorization": f"Bearer {OPENROUTER_API_KEY}", **LLM_HEADERS},
        json={
            "model": READER_MODEL, "messages": messages, "temperature": 0, "max_tokens": 900,
            "response_format": {"type": "json_schema", "json_schema": {"name": "stat_query", "strict": True, "schema": json_schema(chat_seasons()[0] if _multi() else None)}},
            **({"provider": {"require_parameters": True}} if ON_OPENROUTER else {}),  # OpenRouter: only hosts that keep the schema
            **LLM_EXTRA,
        },
        timeout=LLM_TIMEOUT_SECONDS,
    )
    if response.status_code != 200:  # the provider's message (it can name the key's settings page) stays in the log
        log.warning("reader request failed: %s %s", response.status_code, response.text[:300])
        raise RuntimeError(f"HTTP {response.status_code}")
    data = response.json()
    return data["choices"][0]["message"]["content"] or "", data.get("usage") or {}


def read(question: str, previous: str | None = None, history: list[str] | None = None, before: str | None = None) -> Reading:
    """The question as a StatQuery, or a Reading with query None and the reason in error.
    before: the answer to the last question in short (chat_service.answer_before), live site only."""
    if not OPENROUTER_API_KEY:
        return Reading(None, error="no key")
    key = _key(question, previous, history, before)
    if key in _memory:
        return _memory[key]
    if key in _disk:
        item = _disk[key]
        reading = Reading(StatQuery.model_validate(item["query"]) if item["query"] else None, item["model"], item["ms"], item["prompt_tokens"], item["completion_tokens"], item["error"], item["raw"])
        _memory[key] = reading
        return reading
    started, reading, retry = time.perf_counter(), Reading(None), None
    for _ in range(2):
        try:
            content, usage = _call(_messages(question, previous, retry, history, before))
        except Exception as error:  # noqa: BLE001 - network, credit, timeout: the rule reader answers
            reading.error = f"{type(error).__name__}: {str(error)[:160]}"
            if refused(error):
                pause()
            break
        reading.raw.append(content)
        reading.prompt_tokens += int(usage.get("prompt_tokens") or 0)
        reading.completion_tokens += int(usage.get("completion_tokens") or 0)
        try:
            text = content.strip().removeprefix("```json").removeprefix("```").removesuffix("```").strip()
            reading.query, reading.error = StatQuery.model_validate(json.loads(text)), ""
            break
        except (json.JSONDecodeError, ValidationError) as error:
            reading.error = f"invalid: {str(error).splitlines()[0][:160]}"
            retry = f"{reading.error}\n{content[:2000]}"
    reading.ms = round((time.perf_counter() - started) * 1000)
    if reading.query is not None or reading.error.startswith("invalid"):  # not network, credit or rate-limit failures
        _memory[key] = reading
        if CACHE:
            item = {"key": key, "query": reading.query.model_dump() if reading.query else None, "model": reading.model, "ms": reading.ms,
                    "prompt_tokens": reading.prompt_tokens, "completion_tokens": reading.completion_tokens, "error": reading.error, "raw": reading.raw}
            with open(CACHE, "a", encoding="utf-8") as out:
                out.write(json.dumps(item, ensure_ascii=False) + "\n")
            _disk[key] = item
    return reading
