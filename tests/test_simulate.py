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
