import time

import pytest

from dynasty.league import load_league_state
from dynasty.workspace import Workspace
from tests.conftest import LEAGUE_ID


def _id(ws, name):
    return next(p.id for p in ws.state.players.values() if p.name == name)


def test_board_has_all_rostered_players(workspace):
    rows = workspace.board()
    rostered = {p for t in workspace.state.teams.values() for p in t.players if p in workspace.state.players}
    assert {r["id"] for r in rows} == rostered
    r = next(r for r in rows if r["name"] == "Tony Pollard")
    assert r["mine"] and r["team_id"] == 5 and r["pos"] == "RB"
    assert {"age", "ppg", "ros_ppg", "value", "trend_pct", "dart", "team_name", "nfl_team"} <= set(r)


def test_board_modes_sort_differently(workspace):
    lt = workspace.board("longterm")
    assert lt[0]["value"] >= lt[-1]["value"]


def test_profile_pollard(workspace):
    p = workspace.profile(_id(workspace, "Tony Pollard"))
    assert p["season"]["ppg"] > 0 and 0 < p["season"]["snap_share"] <= 1
    assert p["physical"]["height_pct"] is not None
    assert p["injury"]["games"][2025] == 17
    assert p["schedule"]["sos_rank"] is not None
    assert p["career"]["draft_year"] == 2019 and "trend_pct" in p["career"]
    assert len(p["season"]["weekly"]) == workspace.state.last_scored_week


def test_profile_unknown_raises(workspace):
    with pytest.raises(KeyError):
        workspace.profile("nope")


def test_picks(workspace):
    labels = [p["label"] for p in workspace.picks(5)]
    assert "2029 1st" in labels and "2028 1st" not in labels
    assert all(p["id"].count("-") == 2 for p in workspace.picks(5))


def _partner_player(ws, value_near):
    cands = [(abs(ws.values.get(pid, 0) - value_near), pid) for pid in ws.state.teams[11].players if pid in ws.values]
    return min(cands)[1]


def test_evaluate_fair_trade(workspace):
    pick_value = next(p["value"] for p in workspace.picks(5) if p["label"] == "2029 1st")
    target = _partner_player(workspace, pick_value)
    t0 = time.time()
    res = workspace.evaluate(give=["2029-1-5"], get=[target], partner=11, mode="winnow")
    assert time.time() - t0 < 3
    assert res["fairness"]["fair"] in (True, False)
    assert res["recommendation"]["verdict"] in {"propose", "counter", "lopsided", "pass"}
    assert set(res["odds"]) == {"me", "partner"}
    assert 0 <= res["odds"]["me"]["after"]["title"] <= 1
    assert isinstance(res["callouts"], list)


def test_evaluate_rejects_wrong_owner(workspace):
    with pytest.raises(ValueError, match="one other team"):
        workspace.evaluate(give=[], get=[workspace.state.teams[3].players[0]], partner=11, mode="winnow")
    with pytest.raises(ValueError):
        workspace.evaluate(give=["2028-1-5"], get=[], partner=11, mode="winnow")


def test_offseason_nulls(ws_client, monkeypatch):
    import dynasty.workspace as wsmod

    def offseason(league_id, client):
        s = load_league_state(league_id, client)
        s.current_week = 18
        return s

    monkeypatch.setattr(wsmod, "load_league_state", offseason)
    from dynasty.projections import SEASON_STATS_URL
    from tests.conftest import load
    ws_client.routes[SEASON_STATS_URL.format(season=2026)] = load("stats_12.json")
    ws = Workspace.load(LEAGUE_ID, 5, ws_client)
    row = ws.board()[0]
    assert row["ros_ppg"] is None
    prof = ws.profile(row["id"])
    assert prof["schedule"]["sos_rank"] is None
    res = ws.evaluate(give=["2029-1-5"], get=[], partner=11, mode="winnow")
    assert res["odds"] is None and res["recommendation"]["verdict"]
