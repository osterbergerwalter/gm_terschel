import pytest

from dynasty import warren
from dynasty.league import SLEEPER
from dynasty.warren import fa_labels, free_agents, handcuffs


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


def test_handcuffs_yours_first(warren_ws):
    h = handcuffs(warren_ws, _fa(warren_ws))
    assert [r["id"] for r in h["yours"]] == ["90001"]
    r = h["yours"][0]
    assert r["starter_name"] == "Tony Pollard" and r["takeover_ppg"] > 0
    assert 0 <= r["odds"]["without"] <= r["odds"]["with"] <= 1
    assert "Tony Pollard" in r["reason"] and "If he takes over" in r["reason"]
    assert [r["id"] for r in h["league"]] == ["90002"]
    assert h["league"][0]["odds"] is None and h["league"][0]["starter_rank"] <= 36


def test_league_handcuff_needs_top36_starter(warren_ws, monkeypatch):
    monkeypatch.setattr(warren, "rb_ranks", lambda ws: {})  # nobody ranked
    assert handcuffs(warren_ws, _fa(warren_ws))["league"] == []
