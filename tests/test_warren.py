import pytest

from dynasty import warren
from dynasty.league import SLEEPER
from dynasty.warren import fa_labels, free_agents


def _fa(ws):
    return free_agents(ws.client.get_json(f"{SLEEPER}/players/nfl"), ws.state)


def test_free_agent_pool(warren_ws):
    fa = _fa(warren_ws)
    assert {"90001", "90002", "90004", "90005", "90006", "90007"} <= set(fa)
    assert not {"90003", "90008"} & set(fa)
    rostered = {p for t in warren_ws.state.teams.values() for p in t.players}
    assert not rostered & set(fa)
    assert all(p.pos in {"QB", "RB", "WR", "TE", "K"} for p in fa.values())
    assert warren_ws.state.roster_size == 22
    assert "rookie" not in fa_labels(warren_ws, fa["90004"])  # years_exp 2 in test data
