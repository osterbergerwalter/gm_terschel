import pytest

from dynasty.playerstats import position_ranks, season_stats
from dynasty.scoring import score
from tests.conftest import load


def _id(state, name):
    return next(p.id for p in state.players.values() if p.name == name)


def test_pollard_week12(state, full_client):
    pid = _id(state, "Tony Pollard")
    st = season_stats(state, full_client, [12])[pid]
    row = next(r for r in load("stats_12.json") if r["player_id"] == pid)
    assert st.gp == 1
    assert st.snap_share == pytest.approx(67 / 70)
    assert st.carries_pg == 20 and st.targets_pg == 5
    assert st.ppg == pytest.approx(score(row["stats"], state.scoring))
    assert st.weekly[0][0] == 12 and st.weekly[0][2] is not None


def test_full_season_gp(state, full_client):
    st = season_stats(state, full_client, list(range(1, 13)))
    assert 10 <= max(s.gp for s in st.values()) <= 12


def test_player_without_games(state, full_client):
    st = season_stats(state, full_client, [12])
    no_games = [s for s in st.values() if s.gp == 0]
    assert no_games, "fixture should include someone who didn't play week 12"
    s = no_games[0]
    assert s.ppg is None and s.snap_share is None and s.carries_pg is None


def test_position_ranks(state):
    rbs = [p.id for p in state.players.values() if p.pos == "RB"][:3]
    qb = next(p.id for p in state.players.values() if p.pos == "QB")
    ranks = position_ranks({rbs[0]: 5.0, rbs[1]: 9.0, rbs[2]: None, qb: 1.0}, state)
    assert ranks[rbs[1]] == 1 and ranks[rbs[0]] == 2
    assert rbs[2] not in ranks
    assert ranks[qb] == 1
