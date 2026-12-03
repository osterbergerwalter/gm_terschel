import pytest

from dynasty.league import Pick
from dynasty.values import pick_name, pick_value, roster_value


def test_player_ids_map(values):
    assert values["9221"] == 11006  # Jahmyr Gibbs


def test_pick_name():
    assert pick_name(Pick(2028, 1, 5)) == "2028 1st"
    assert pick_name(Pick(2029, 3, 5)) == "2029 3rd"


def test_pick_early_mid_late(state, values):
    worst = Pick(2027, 1, 6)   # 1-11 team
    best = Pick(2027, 1, 8)    # 10-2 team
    assert pick_value(worst, values, state) == (values["2027 1st (Early)"], None)
    assert pick_value(best, values, state) == (values["2027 1st (Late)"], None)


def test_later_year_generic(state, values):
    assert pick_value(Pick(2028, 1, 5), values, state) == (values["2028 1st"], None)


def test_missing_pick_warns(state, values):
    v, warning = pick_value(Pick(2030, 1, 5), values, state)
    assert v == 0.0 and "2030 1st" in warning


def test_roster_value_counts_players_and_picks(state, values):
    team = state.teams[5]
    players_only = sum(values.get(p, 0.0) for p in team.players)
    assert roster_value(5, state, values) > players_only > 0
