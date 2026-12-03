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


def test_value_settings_fixture_league_matches_default(state):
    from dynasty.values import FANTASYCALC_URL, fantasycalc_url, value_settings

    vs = value_settings(state)
    assert (vs.dynasty, vs.num_qbs, vs.num_teams, vs.ppr) == (True, 2, 12, 1.0)
    assert fantasycalc_url(vs) == FANTASYCALC_URL


def test_value_settings_one_qb_half_ppr_redraft(state):
    import dataclasses

    from dynasty.values import describe, fantasycalc_url, value_settings

    s = dataclasses.replace(state, slots=["QB", "RB", "RB", "WR", "WR", "TE", "FLEX"],
                            scoring=state.scoring | {"rec": 0.5}, league_type=0, n_teams=10)
    vs = value_settings(s)
    assert fantasycalc_url(vs).endswith("isDynasty=false&numQbs=1&numTeams=10&ppr=0.5")
    assert describe(vs) == "redraft, 1 QB, 10 teams, half PPR"


def test_value_settings_rounding_keeper_and_two_qb(state):
    import dataclasses

    from dynasty.values import value_settings

    s = dataclasses.replace(state, slots=["QB", "QB", "RB", "WR"], scoring=state.scoring | {"rec": 0.3}, league_type=1)
    vs = value_settings(s)
    assert vs.dynasty and vs.num_qbs == 2 and vs.ppr == 0.5
    assert value_settings(dataclasses.replace(s, scoring=s.scoring | {"rec": 0.0})).ppr == 0.0
