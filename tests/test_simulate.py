import time

import pytest

from dynasty.projections import weekly_projections
from dynasty.simulate import SeasonOver, simulate

SD = {"QB": 7.0, "RB": 7.0, "WR": 7.5, "TE": 5.5, "K": 4.0}
WEEKS = [13, 14, 15, 16, 17]


@pytest.fixture
def proj(state, full_client):
    return weekly_projections(state, WEEKS, full_client)


def test_title_odds_sum_to_one(state, proj):
    odds = simulate(state, proj, SD, n=2000)
    assert sum(o.title for o in odds.values()) == pytest.approx(1.0)
    assert sum(o.playoffs for o in odds.values()) == pytest.approx(6.0)


def test_deterministic_when_sd_zero(state, proj):
    odds = simulate(state, proj, {k: 0.0 for k in SD}, n=200)
    assert max(o.title for o in odds.values()) == 1.0
    assert all(o.playoffs in (0.0, 1.0) for o in odds.values())


def test_eliminated_teams_zero(state, proj):
    odds = simulate(state, proj, SD, n=2000)
    for rid in (6, 7, 12):  # can't reach a playoff spot or their division title
        assert odds[rid].playoffs == 0.0


def test_same_seed_same_result(state, proj):
    assert simulate(state, proj, SD, n=500, seed=7) == simulate(state, proj, SD, n=500, seed=7)


def test_real_fixture_sane(state, proj):
    t0 = time.time()
    odds = simulate(state, proj, SD)
    assert time.time() - t0 < 5
    assert odds[8].playoffs > 0.95
    assert odds[5].proj_ppw > 100


def test_season_over_raises(state, proj):
    state.current_week = 18
    with pytest.raises(SeasonOver):
        simulate(state, proj, SD)


def test_draft_slot_odds_sum_to_one_and_respect_playoffs(state, proj):
    odds = simulate(state, proj, SD, n=500)
    n, k = state.n_teams, state.playoff_teams
    for o in odds.values():
        assert len(o.draft_slots) == n and abs(sum(o.draft_slots) - 1) < 1e-9
        if o.playoffs == 0:
            assert sum(o.draft_slots[n - k:]) == 0
        if o.playoffs == 1:
            assert sum(o.draft_slots[:n - k]) == 0


def test_champion_odds_match_last_slot(state, proj):
    odds = simulate(state, proj, SD, n=500)
    for o in odds.values():
        assert o.draft_slots[-1] == pytest.approx(o.title)


def test_nonplayoff_rule_changes_order(state, proj):
    a = simulate(state, proj, {k: 0.0 for k in SD}, n=50)
    b = simulate(state, proj, {k: 0.0 for k in SD}, n=50, nonplayoff_rule="points")
    assert {r: o.draft_slots for r, o in a.items()} != {r: o.draft_slots for r, o in b.items()}


def test_no_draft_slots_unless_six_team_bracket(state, proj):
    from dataclasses import replace

    odds = simulate(replace(state, playoff_teams=4), proj, SD, n=50)
    assert all(o.draft_slots == () for o in odds.values())


def test_lottery_spreads_nonplayoff_slots(state, proj):
    from dynasty.playoffs import Lottery

    odds = simulate(state, proj, SD, n=200, lottery=Lottery((1,) * 6))
    for o in odds.values():
        if o.playoffs == 0:
            assert o.draft_slots[:6] == pytest.approx((1 / 6,) * 6)
