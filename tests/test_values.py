import pytest

from dynasty.league import Pick
from dynasty.values import judged_value, pick_blend, pick_name, pick_note, pick_value, roster_value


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


def _slots(**p):
    """12 slot probabilities from {slot: prob} given as s1=…, s5=…"""
    return tuple(p.get(f"s{i}", 0.0) for i in range(1, 13))


def test_pick_value_blends_tiers(state, values):
    odds = {6: _slots(s1=0.55, s5=0.45)}
    v, warn = pick_value(Pick(2027, 1, 6), values, state, odds)
    assert warn is None
    assert v == pytest.approx(0.55 * values["2027 1st (Early)"] + 0.45 * values["2027 1st (Mid)"])


def test_traded_pick_uses_original_team_odds(state, values):
    odds = {6: _slots(s12=1.0), 8: _slots(s1=1.0)}
    pk = Pick(2027, 2, 6)  # whoever owns it now, it's team 6's pick
    assert pick_value(pk, values, state, odds)[0] == values["2027 2nd (Late)"]


def test_no_odds_for_team_falls_back_to_standings(state, values):
    assert pick_value(Pick(2027, 1, 6), values, state, {}) == (values["2027 1st (Early)"], None)


def test_missing_tier_name_falls_back_to_flat(state, values):
    vals = {k: v for k, v in values.items() if k != "2027 1st (Mid)"}
    v, warn = pick_value(Pick(2027, 1, 6), vals, state, {6: _slots(s1=0.5, s5=0.5)})
    assert v == vals["2027 1st"] and warn is None


def test_later_year_ignores_odds(state, values):
    assert pick_value(Pick(2028, 1, 6), values, state, {6: _slots(s1=1.0)}) == (values["2028 1st"], None)


def test_pick_note(state):
    spread = {6: _slots(s3=0.2, s4=0.3, s5=0.3, s6=0.2)}
    assert pick_note(Pick(2027, 1, 6), state, spread) == "likely 1.03–1.06"
    assert pick_note(Pick(2027, 2, 6), state, {6: _slots(s4=1.0)}) == "2.04"
    assert pick_note(Pick(2027, 1, 6), state, {}) == "by current standings"
    assert pick_note(Pick(2028, 1, 6), state, spread) is None


def test_pick_blend(state, values):
    early, mid = values["2027 1st (Early)"], values["2027 1st (Mid)"]
    text = pick_blend(Pick(2027, 1, 6), values, state, {6: _slots(s1=0.55, s5=0.45)})
    assert text == f"55% Early, 45% Mid → {0.55 * early + 0.45 * mid:,.0f}"
    assert pick_blend(Pick(2027, 1, 6), values, state, {}) is None


def test_judged_value_discounts_per_year(state):
    assert judged_value(1000, Pick(2028, 1, 5), state) == pytest.approx(810)
    assert judged_value(1000, Pick(2027, 1, 5), state) == pytest.approx(900)


def test_roster_value_uses_odds(state, values):
    odds = {r: _slots(s12=1.0) for r in state.teams}
    assert roster_value(6, state, values, odds) < roster_value(6, state, values)
