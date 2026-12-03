import pytest

from dynasty.league import Pick
from dynasty.trade import AmbiguousName, Trade, apply_trade, find_team, parse_asset


def _id(state, name):
    return next(p.id for p in state.players.values() if p.name == name)


def test_parse_own_pick(state):
    assert parse_asset("2029 1st", 5, state) == Pick(2029, 1, 5)


def test_parse_acquired_pick(state):
    assert parse_asset("2027 3rd (7)", 5, state) == Pick(2027, 3, 7)


def test_pick_not_owned_errors(state):
    with pytest.raises(ValueError, match="2028 1st"):
        parse_asset("2028 1st", 5, state)  # traded away


def test_fuzzy_name(state):
    assert parse_asset("tony polard", 5, state) == _id(state, "Tony Pollard")


def test_last_name(state):
    assert parse_asset("Odunze", 5, state) == _id(state, "Rome Odunze")


def test_ambiguous_name(state):
    with pytest.raises(AmbiguousName) as e:
        parse_asset("Mike", 5, state)
    assert {"Mike Evans", "Mike Gesicki"} <= set(e.value.candidates)


def test_unknown_name(state):
    with pytest.raises(AmbiguousName) as e:
        parse_asset("Patrick Mahomes", 5, state)
    assert e.value.candidates == [] or "Patrick Mahomes" not in e.value.candidates


def test_find_team(state):
    assert find_team("11", state) == 11
    assert find_team("team 5", state) == 5
    assert find_team("manager5", state) == 5


def test_apply_trade_swaps(state):
    evans = _id(state, "Mike Evans")
    pick = Pick(2029, 1, 5)
    after = apply_trade(state, Trade(team_a=5, team_b=11, a_gives=[evans, pick], b_gives=[]))
    assert evans in after.teams[11].players and evans not in after.teams[5].players
    assert pick in after.picks[11] and pick not in after.picks[5]
    assert evans in state.teams[5].players and pick in state.picks[5]  # original untouched


def test_traded_taxi_player_leaves_taxi(state):
    green = _id(state, "Taylen Green")
    assert green in state.teams[5].taxi
    after = apply_trade(state, Trade(5, 11, [green], []))
    assert green not in after.teams[5].taxi and green not in after.teams[11].taxi
