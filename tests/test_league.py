import pytest

from tests.conftest import LEAGUE_ID
from dynasty.league import Pick


def test_slots_exclude_bench(state):
    assert state.slots == ["QB", "RB", "RB", "WR", "WR", "TE", "FLEX", "FLEX", "SUPER_FLEX", "K"]


def test_basic_fields(state):
    assert state.season == 2026
    assert state.current_week == 13
    assert state.last_scored_week == 12
    assert state.playoff_start == 15
    assert state.scoring["bonus_rec_te"] == 0.5
    assert len(state.teams) == 12


def test_team5_record(state):
    t = state.teams[5]
    assert t.name == "Team 5"
    assert t.owner == "manager5"
    assert (t.wins, t.losses) == (9, 3)
    assert abs(t.pf - 1863.5) < 0.1
    assert t.division == 4
    assert len(t.players) == 27


def test_team5_picks(state):
    picks = set(state.picks[5])
    assert {p for p in picks if p.season == 2027} == {Pick(2027, 3, 5), Pick(2027, 3, 7)}
    assert {p for p in picks if p.season == 2029} == {Pick(2029, r, 5) for r in (1, 2, 3, 4)}
    assert all(p.season > 2026 for p in picks)


def test_every_pick_owned_once(state):
    all_picks = [p for ps in state.picks.values() for p in ps]
    assert len(all_picks) == len(set(all_picks)) == 12 * 4 * 3


def test_schedule_week14(state):
    assert set(state.schedule) == {13, 14}
    assert (5, 8) in state.schedule[14] or (8, 5) in state.schedule[14]
    assert len(state.schedule[14]) == 6


def test_players_loaded(state):
    p = next(p for p in state.players.values() if p.name == "Tony Pollard")
    assert p.pos == "RB"
    assert p.id in state.teams[5].players


def test_unscored_finished_week_stays_in_schedule(fake_client):
    from dynasty.league import SLEEPER, load_league_state
    from tests.conftest import LEAGUE_ID

    fake_client.routes[f"{SLEEPER}/state/nfl"] = {**fake_client.routes[f"{SLEEPER}/state/nfl"], "week": 14}
    s = load_league_state(LEAGUE_ID, fake_client)
    assert set(s.schedule) == {13, 14}  # week 13 not scored yet, so it must still be simulated


def test_player_physical_fields(state):
    p = next(p for p in state.players.values() if p.name == "Tony Pollard")
    assert (p.height, p.weight, p.years_exp) == (72, 209, 7)
    assert p.birth_date == "1997-04-30"


def test_bracket_slot_odds_round_one_done(state, fake_client):
    from tests.conftest import load
    from dynasty.league import bracket_slot_odds

    odds = bracket_slot_odds(state, load("winners_bracket.json"))
    n = state.n_teams
    playoff = {8, 1, 9, 3, 5, 11}
    for rid, p in odds.items():
        assert len(p) == n and abs(sum(p) - 1) < 1e-9
        if rid not in playoff:
            assert max(p) == 1.0 and p.index(1.0) < 6
    assert odds[5][6] == 1.0 and odds[9][7] == 1.0          # round-1 losers, worse seed (5) first
    for rid in (8, 1, 3, 11):
        assert odds[rid][8:] == pytest.approx((0.25,) * 4)


def test_bracket_slot_odds_finished(state):
    from dynasty.league import bracket_slot_odds

    br = [{"r": 1, "m": 1, "t1": 3, "t2": 5, "w": 3, "l": 5}, {"r": 1, "m": 2, "t1": 9, "t2": 11, "w": 11, "l": 9},
          {"r": 2, "m": 3, "t1": 8, "t2": 3, "w": 8, "l": 3}, {"r": 2, "m": 4, "t1": 1, "t2": 11, "w": 11, "l": 1},
          {"r": 3, "m": 6, "t1": 8, "t2": 11, "w": 11, "l": 8, "p": 1}]
    odds = bracket_slot_odds(state, br)
    assert [odds[r].index(1.0) + 1 for r in (5, 9, 3, 1, 8, 11)] == [7, 8, 9, 10, 11, 12]


def test_bracket_slot_odds_empty(state):
    from dynasty.league import bracket_slot_odds

    assert bracket_slot_odds(state, []) == {}


def test_load_bracket(fake_client):
    from dynasty.league import SLEEPER, load_bracket

    fake_client.routes[f"{SLEEPER}/league/{LEAGUE_ID}/winners_bracket"] = {"oops": 1}
    assert load_bracket(LEAGUE_ID, fake_client) == []


def test_load_bracket_failure_is_empty():
    from dynasty.client import DataError
    from dynasty.league import load_bracket

    class Broken:
        def get_json(self, url, max_age_s=3600):
            raise DataError("couldn't reach Sleeper")

    assert load_bracket(LEAGUE_ID, Broken()) == []


def test_bracket_slot_odds_with_lottery(state):
    from dynasty.league import bracket_slot_odds
    from dynasty.playoffs import Lottery, lottery_odds, order_nonplayoff
    from tests.conftest import load

    lot = Lottery((10, 8, 6, 4, 2, 1), (3, 4, 5))
    odds = bracket_slot_odds(state, load("winners_bracket.json"), lottery=lot)
    t = state.teams.values()
    rest = [r for r in state.teams if r not in {8, 1, 9, 3, 5, 11}]
    worst = order_nonplayoff(rest, {x.roster_id: x.wins for x in t}, {x.roster_id: x.pf for x in t})[0]
    assert odds[worst][:6] == pytest.approx(tuple(lottery_odds(lot)[0]))
    assert odds[5][6] == 1.0  # playoff teams unaffected
