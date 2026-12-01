"""Single plays and game flow from a made-up play-by-play (plays.game_rows), checked by hand."""

import unittest

from app.services import plays

AWAY, HOME = 1, 2
GAME = {"game_id": "0022400999", "teams": [{"nba_team_id": AWAY}, {"nba_team_id": HOME}],
        "players": [{"player_id": 10, "nba_team_id": AWAY, "full_name": "Away Guard"}, {"player_id": 20, "nba_team_id": HOME, "full_name": "Home Center"},
                    {"player_id": 11, "nba_team_id": AWAY, "full_name": "Away Wing"}]}


def event(n, period, seconds, kind, team=None, player=None, score=(0, 0), **more):
    names = {10: "Away Guard", 20: "Home Center", 11: "Away Wing"}
    return {"n": n, "period": period, "clock": "", "seconds": float(seconds), "kind": kind, "subtype": more.pop("subtype", None), "team": team, "side": None,
            "player_id": player, "nba_player_id": None, "name": names.get(player), "score": list(score), "text": more.pop("text", ""), **more}


def shot(n, period, seconds, team, player, made, value, score, **more):
    return event(n, period, seconds, "shot", team, player, score, made=made, value=value, distance=more.pop("distance", 10), x=0, y=0, **more)


# Home leads 2-0, away goes ahead 3-2, home beats the first-quarter buzzer 4-3, away leads 5-4 late,
# home goes ahead for good 6-5 with an and-one (7-5), away misses the last shot.
EVENTS = [
    event(1, 1, 720, "period", text="Start of 1st Period (7:30 PM EST)"),
    shot(2, 1, 690, HOME, 20, True, 2, (0, 2)),
    shot(3, 1, 660, AWAY, 10, True, 3, (3, 2), distance=25),
    shot(4, 1, 0.5, HOME, 20, True, 2, (3, 4)),
    shot(5, 4, 20, AWAY, 11, True, 2, (5, 4)),
    shot(6, 4, 5, HOME, 20, True, 2, (5, 6)),
    event(7, 4, 5, "foul", AWAY, 10, (5, 6), subtype="Shooting", personal=True),
    event(8, 4, 5, "free_throw", HOME, 20, (5, 7), subtype="Free Throw 1 of 1", made=True),
    shot(9, 4, 1, AWAY, 10, False, 3, (5, 7), distance=27),
    event(10, 4, 0, "foul", AWAY, 11, (5, 7), subtype="Technical", text="Wing T.FOUL"),
]


class Game(unittest.TestCase):
    def setUp(self):
        self.rows, self.flow = plays.game_rows({"game_id": "0022400999", "events": EVENTS}, GAME, "regular", "2025-01-10")
        self.by_n = {r["n"]: r for r in self.rows}

    def test_first_basket_and_go_ahead(self):
        self.assertTrue(self.by_n[2]["first_fg"])
        self.assertTrue(self.by_n[3]["go_ahead"] and self.by_n[4]["go_ahead"])
        self.assertEqual((self.by_n[3]["own_before"], self.by_n[3]["opp_before"], self.by_n[3]["own_after"]), (0, 2, 3))

    def test_buzzer_beater_is_the_last_shot_of_its_period(self):
        self.assertTrue(self.by_n[4]["buzzer"])
        self.assertFalse(self.by_n[9]["buzzer"])  # missed

    def test_lead_for_good_and_and_one(self):
        self.assertTrue(self.by_n[6]["for_good"])
        self.assertFalse(self.by_n[4]["for_good"])  # the lead was lost again
        self.assertTrue(self.by_n[6]["and_one"])
        self.assertTrue(self.by_n[9]["team_last_shot"] and self.by_n[9]["game_last_shot"])

    def test_technical_fouls_are_kept(self):
        technical = [r for r in self.rows if r["event"] == "technical"]
        self.assertEqual([(r["player_id"], r["team"]) for r in technical], [(11, AWAY)])

    def test_flow(self):
        home = next(f for f in self.flow if f["team"] == HOME)
        away = next(f for f in self.flow if f["team"] == AWAY)
        self.assertEqual((home["points"], home["opp_points"], home["won"]), (7, 5, True))
        self.assertEqual(home["lead_changes"], 4)  # 2-0 home, 3-2 away, 4-3 home, 5-4 away, 6-5 home
        self.assertEqual(home["times_tied"], 0)
        self.assertEqual((home["largest_lead"], away["largest_lead"]), (2, 1))
        self.assertEqual((home["longest_run"], away["longest_run"]), (3, 3))  # 2 + the and-one free throw; the away three
        self.assertEqual(home["start"], 19 * 60 + 30)


class Overtime(unittest.TestCase):
    def test_the_tying_shot_that_ended_regulation_forced_overtime(self):
        events = [shot(1, 4, 30, HOME, 20, True, 2, (0, 2)), shot(2, 4, 0, AWAY, 10, True, 2, (2, 2)), shot(3, 5, 10, HOME, 20, True, 2, (2, 4))]
        rows, flow = plays.game_rows({"game_id": "0022400998", "events": events}, GAME, "regular", "2025-01-11")
        tying = next(r for r in rows if r["n"] == 2)
        self.assertTrue(tying["forced_ot"] and tying["buzzer"] and tying["tying"])
        self.assertEqual(flow[0]["periods"], 5)
        self.assertEqual(flow[0]["times_tied"], 1)


if __name__ == "__main__":
    unittest.main()
