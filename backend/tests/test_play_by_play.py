"""Reading NBA.com's play-by-play (app/services/play_by_play.py) with small made-up games, written the way
NBA.com writes them: no network and no database. Each test is a rule the real games taught (2026-11-29)."""

import unittest

from app.services import play_by_play as pbp

COLUMNS = ["actionNumber", "clock", "period", "teamId", "teamTricode", "personId", "playerNameI", "actionType", "subType",
           "shotResult", "shotValue", "shotDistance", "xLegacy", "yLegacy", "scoreHome", "scoreAway", "location", "description"]
AWAY, HOME = 10, 20
PLAYERS = [  # (site id, NBA id, name, team)
    (1, 101, "Tyrese Haliburton", HOME), (2, 102, "Myles Turner", HOME), (3, 103, "Jalen Green", HOME), (4, 104, "Jeff Green", HOME),
    (5, 105, "Jimmy Butler III", AWAY), (6, 106, "Bam Adebayo", AWAY), (7, 107, "Aaron Holiday", AWAY),
]
GAME = {
    "game_id": "0000000001",
    "teams": [{"nba_team_id": AWAY, "abbreviation": "MIA"}, {"nba_team_id": HOME, "abbreviation": "IND"}],
    "players": [{"player_id": i, "nba_player_id": n, "full_name": name, "nba_team_id": t} for i, n, name, t in PLAYERS],
}


def row(n, kind, person=0, text="", sub="", value=0, home="", away="", side="h", clock="PT11M00.00S", period=1, name=""):
    team = HOME if side == "h" else AWAY
    return [n, clock, period, team, "", person, name, kind, sub, "", value, 0, 0, 0, home, away, side, text]


def parse(*rows):
    out = pbp.parse({"columns": COLUMNS, "data": list(rows)}, {**GAME, "players": [dict(p, **dict.fromkeys(pbp.CHECKED, 0)) for p in GAME["players"]]})
    return out["events"], out["totals"]


class Reading(unittest.TestCase):
    def test_assist_is_found_in_the_text_and_credited(self):
        events, totals = parse(row(1, "Made Shot", 102, "Turner 2' Cutting Dunk Shot (2 PTS) (Haliburton 1 AST)", value=2, home="2", away="0", name="M. Turner"))
        self.assertEqual(events[0]["assist"]["player_id"], 1)
        self.assertEqual((totals[2]["points"], totals[2]["fgm"], totals[1]["ast"]), (2, 1, 1))

    def test_missed_free_throw_starts_with_miss(self):
        events, totals = parse(row(1, "Free Throw", 102, "MISS Turner Free Throw 1 of 2", "Free Throw 1 of 2", name="M. Turner"),
                               row(2, "Free Throw", 102, "Turner Free Throw 2 of 2 (1 PTS)", "Free Throw 2 of 2", home="1", away="0", name="M. Turner"))
        self.assertEqual([e["made"] for e in events], [False, True])
        self.assertEqual((totals[2]["ftm"], totals[2]["fta"], totals[2]["points"]), (1, 2, 1))
        self.assertEqual(events[1]["score"], [0, 1])  # [away, home]

    def test_rebound_is_offensive_after_own_miss_and_defensive_after_the_other_teams(self):
        events, totals = parse(row(1, "Missed Shot", 102, "MISS Turner 3' Layup", value=2, name="M. Turner"),
                               row(2, "Rebound", 102, "Turner REBOUND (Off:1 Def:0)", name="M. Turner"),
                               row(3, "Missed Shot", 102, "MISS Turner 3' Layup", value=2, name="M. Turner"),
                               row(4, "Rebound", 106, "Adebayo REBOUND (Off:0 Def:1)", side="v", name="B. Adebayo"))
        self.assertEqual([events[1]["offensive"], events[3]["offensive"]], [True, False])
        self.assertEqual((totals[2]["oreb"], totals[6]["dreb"]), (1, 1))

    def test_team_rebound_counts_for_no_player(self):
        events, totals = parse(row(1, "Rebound", HOME, "PACERS Rebound"))
        self.assertTrue(events[0]["team_rebound"])
        self.assertEqual(totals, {})

    def test_steal_and_block_rows_have_no_type(self):
        events, totals = parse(row(1, "", 106, "Adebayo STEAL (1 STL)", side="v"), row(2, "", 105, "Butler BLOCK (1 BLK)", side="v"))
        self.assertEqual([e["kind"] for e in events], ["steal", "block"])
        self.assertEqual((totals[6]["stl"], totals[5]["blk"]), (1, 1))

    def test_personal_fouls_count_offensive_fouls_but_not_technicals_or_flopping(self):
        _, totals = parse(row(1, "Foul", 102, "Turner OFF.Foul (P1) (S.Mehta)", "Offensive"),
                          row(2, "Foul", 102, "Turner S.FOUL (P2.T3) (B.Forte)", "Shooting"),
                          row(3, "Foul", 102, "Turner T.FOUL (P1.PN) (S.Mehta)", "Technical"),
                          row(4, "Foul", 102, "Turner Flopping Foul (P3.PN) (S.Mehta)", "Flopping"))
        self.assertEqual(totals[2]["pf"], 2)

    def test_double_personal_foul_counts_for_both_players(self):
        events, totals = parse(row(1, "Foul", 107, "Foul : Double Personal - Holiday (1 PF), Turner (2 PF) (D.Richardson)", "Double Personal", side="v"))
        self.assertEqual(events[0]["also"]["player_id"], 2)
        self.assertEqual((totals[7]["pf"], totals[2]["pf"]), (1, 1))

    def test_names_with_a_suffix_and_shared_surnames(self):
        events, _ = parse(row(1, "Substitution", 106, "SUB: Butler FOR Adebayo", side="v"),
                          row(2, "Substitution", 101, "SUB: Ja. Green FOR Haliburton"),
                          row(3, "Substitution", 102, "SUB: Je. Green FOR Turner"))
        self.assertEqual([e["sub_in"]["player_id"] for e in events], [5, 3, 4])

    def test_clock_as_the_scoreboard_shows_it(self):
        self.assertEqual([pbp._shown(pbp._seconds(c)) for c in ("PT10M29.00S", "PT00M24.50S", "PT00M05.00S", "PT12M00.00S")], ["10:29", "24.5", "0:05", "12:00"])

    def test_check_lists_the_numbers_that_differ(self):
        totals = {1: dict.fromkeys(pbp.BOX_FIELDS, 0) | {"points": 10}}
        found = pbp.check(totals, [{"player_id": 1, "full_name": "A", **dict.fromkeys(pbp.CHECKED, 0), "points": 12}])
        self.assertEqual((found["agree"], found["numbers"]), (len(pbp.CHECKED) - 1, len(pbp.CHECKED)))
        self.assertEqual(found["differences"][0]["field"], "points")


if __name__ == "__main__":
    unittest.main()
