import dataclasses

import pytest

from dynasty import projections as pj
from dynasty.client import DataError
from dynasty.scoring import score
from tests.conftest import FakeClient, load


def _pollard(state):
    return next(p for p in state.players.values() if p.name == "Tony Pollard")


def test_projection_scored_with_league_rules(state, full_client):
    pid = _pollard(state).id
    row = next(r for r in load("proj_14.json") if r["player_id"] == pid)
    proj = pj.weekly_projections(state, [14], full_client)
    assert proj[14][pid] == pytest.approx(score(row["stats"], state.scoring))
    assert proj[14][pid] > 5


def test_bye_or_missing_player_is_zero(state, full_client):
    routes = dict(full_client.routes)
    pid = _pollard(state).id
    routes[pj.PROJ_URL.format(season=2026, week=14)] = [r for r in load("proj_14.json") if r["player_id"] != pid]
    proj = pj.weekly_projections(state, [14], FakeClient(routes))
    assert proj[14][pid] == 0.0


def test_out_player_is_zero_near_term_only(state, full_client):
    p = _pollard(state)
    state.players[p.id] = dataclasses.replace(p, injury="Out")
    proj = pj.weekly_projections(state, [14, 16], full_client)
    assert proj[14][p.id] == 0.0  # current week 13 + 1
    assert proj[16][p.id] > 0


def test_every_rostered_player_has_a_value(state, full_client):
    proj = pj.weekly_projections(state, [13], full_client)
    rostered = {p for t in state.teams.values() for p in t.players}
    assert rostered <= set(proj[13])


def test_residual_sd_positive(state, full_client):
    sd = pj.fit_residual_sd(state, [12], full_client)
    assert set(sd) >= {"QB", "RB", "WR", "TE", "K"}
    assert all(v > 0 for v in sd.values())


def test_shape_change_raises(state):
    client = FakeClient({pj.PROJ_URL.format(season=2026, week=14): {"oops": 1}})
    with pytest.raises(DataError, match="projections"):
        pj.weekly_projections(state, [14], client)


def test_empty_projections_raise(state, full_client):
    routes = dict(full_client.routes)
    routes[pj.PROJ_URL.format(season=2026, week=14)] = []
    with pytest.raises(pj.NoProjections, match="14"):
        pj.weekly_projections(state, [14], FakeClient(routes))


def test_last_season_ppg_uses_prior_season_after_rollover(state):
    import dataclasses
    from dynasty.projections import SEASON_STATS_URL, last_season_ppg
    from tests.conftest import FakeClient

    rolled = dataclasses.replace(state, season=2027, last_scored_week=0)
    row = {"player_id": "x", "stats": {"gp": 2, "rush_yd": 200}}
    client = FakeClient({SEASON_STATS_URL.format(season=2026): [row]})
    assert last_season_ppg(rolled, client) == {"x": 10.0}
