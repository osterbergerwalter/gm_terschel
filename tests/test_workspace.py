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
    assert row["playoff_ppg"] is None and prof["schedule"]["playoff_opponents"] == []
    assert prof["season"]["playoff_ppg"] is None
    res = ws.evaluate(give=["2029-1-5"], get=[], partner=11, mode="winnow")
    assert res["odds"] is None and res["recommendation"]["verdict"]


def test_board_has_playoff_ppg(workspace):
    r = next(r for r in workspace.board() if r["name"] == "Tony Pollard")
    assert r["playoff_ppg"] is not None and r["playoff_ppg"] > 0


def test_profile_playoff_opponents(workspace):
    p = workspace.profile(_id(workspace, "Tony Pollard"))
    ps = workspace.state.playoff_start
    opps = p["schedule"]["playoff_opponents"]
    assert [o["week"] for o in opps] == [ps, ps + 1, ps + 2]
    assert all(o["opp"] is None or isinstance(o["opp"], str) for o in opps)
    assert p["season"]["playoff_ppg"] is not None


def test_profile_usage_pct(workspace):
    p = workspace.profile(_id(workspace, "Tony Pollard"))
    u = p["season"]["usage_pct"]
    assert set(u) == {"snap_share", "carries_pg", "targets_pg"}
    assert 0 <= u["carries_pg"] <= 100


def test_profile_equal_value(workspace):
    pid = _id(workspace, "Tony Pollard")
    me = workspace.values[pid]
    eq = workspace.profile(pid)["equal_value"]
    assert len(eq["same_pos"]) == 5 and len(eq["other_pos"]) == 5
    assert all(r["pos"] == "RB" for r in eq["same_pos"])
    assert all(r["pos"] != "RB" for r in eq["other_pos"])
    assert pid not in {r["id"] for r in eq["same_pos"] + eq["other_pos"]}
    gaps = [abs(r["value"] - me) for r in eq["same_pos"]]
    assert gaps == sorted(gaps) and all(r["value"] > 0 for r in eq["same_pos"])
    assert {"id", "name", "pos", "team_id", "team_name", "mine", "value"} <= set(eq["same_pos"][0])


def test_profile_no_nfl_team_has_no_playoff_opponents(workspace):
    pid = _id(workspace, "Tony Pollard")
    import dataclasses
    workspace.state.players[pid] = dataclasses.replace(workspace.state.players[pid], team=None)
    assert workspace.profile(pid)["schedule"]["playoff_opponents"] == []


def test_league_map_quadrants(workspace):
    m = workspace.league_map()
    teams = m["teams"]
    assert len(teams) == 12 and m["in_season"]
    assert {t["quadrant"] for t in teams} <= {"contender", "allin", "rebuild", "middle"}
    assert sum(t["mine"] for t in teams) == 1
    vals = sorted(t["value"] for t in teams)
    med = (vals[5] + vals[6]) / 2
    for t in teams:
        high_v = t["value"] >= med
        assert (t["quadrant"] in ("contender", "rebuild")) == high_v
    assert all(0 <= t["y"] <= 1 for t in teams)


def test_league_map_offseason(ws_client, monkeypatch):
    import dynasty.workspace as wsmod
    from dynasty.projections import SEASON_STATS_URL
    from tests.conftest import load

    def offseason(league_id, client):
        s = load_league_state(league_id, client)
        s.current_week = 18
        return s

    monkeypatch.setattr(wsmod, "load_league_state", offseason)
    ws_client.routes[SEASON_STATS_URL.format(season=2026)] = load("stats_12.json")
    m = Workspace.load(LEAGUE_ID, 5, ws_client).league_map()
    assert not m["in_season"] and "points per game" in m["y_label"]
    assert all(t["y"] >= 0 for t in m["teams"])


def test_evaluate_has_quip(workspace):
    target = workspace.state.teams[11].players[0]
    r = workspace.evaluate(give=["2029-1-5"], get=[target], partner=11, mode="winnow")
    assert isinstance(r["recommendation"]["quip"], str) and r["recommendation"]["quip"]
    assert isinstance(r["share_quip"], str) and r["share_quip"]


# ---------- trade finder: offers ----------

def _my_asset_ids(ws):
    from dynasty.workspace import pick_id
    return set(ws.state.teams[5].players) | {pick_id(p) for p in ws.state.picks[5]}


def _offer_target(ws):
    """The partner's most valuable player: in the fixture league, fair packages for him help in both modes."""
    return max(ws.state.teams[11].players, key=lambda p: ws.values.get(p, 0))


def test_offers_are_fair_and_small(workspace):
    res = workspace.offers([_offer_target(workspace)], 11)
    assert 1 <= len(res["packages"]) <= 5 and res["note"] is None
    mine = _my_asset_ids(workspace)
    for pkg in res["packages"]:
        assert 1 <= len(pkg["give"]) <= 3
        assert pkg["fairness"]["fair"] is True
        assert all(a["id"] in mine and a["value"] > 0 for a in pkg["give"])
        assert pkg["why"]


def test_offers_winnow_keeps_starters(workspace):
    from dynasty.workspace import starter_points
    starters = set(starter_points(workspace.state, 5, workspace._rank_pts())[1])
    res = workspace.offers([_offer_target(workspace)], 11, mode="winnow")
    assert res["packages"]
    assert all(a["id"] not in starters for pkg in res["packages"] for a in pkg["give"])


def test_offers_ranked_by_benefit(workspace):
    for mode in ("winnow", "longterm"):
        b = [p["benefit"] for p in workspace.offers([_offer_target(workspace)], 11, mode=mode)["packages"]]
        assert b and b == sorted(b, reverse=True) and b[-1] > 0


def test_offers_none_helpful_says_so(workspace, monkeypatch):
    from dynasty import insights
    monkeypatch.setattr(insights, "WINNOW_GOOD", 1.0)
    res = workspace.offers([_offer_target(workspace)], 11)
    assert res["packages"] == []
    assert res["note"] == "No fair package from your roster helps you here."


def test_offers_nothing_fits(workspace):
    # The partner's six most valuable players are worth more than any 3 of my assets.
    ask = sorted(workspace.state.teams[11].players, key=lambda p: -workspace.values.get(p, 0))[:6]
    res = workspace.offers(ask, 11, mode="longterm")
    assert res["packages"] == []
    assert res["note"] == "No fair package from your roster."


def test_offers_zero_value_target(workspace):
    zero = [p for p in workspace.state.teams[11].players
            if p in workspace.state.players and not workspace.values.get(p)]
    if not zero:
        pytest.skip("fixture partner has no zero-value player")
    res = workspace.offers([zero[0]], 11)
    assert res["packages"] == []
    assert res["note"].startswith("Abe has no trade value for")


def test_offers_bad_input(workspace):
    target = _offer_target(workspace)
    with pytest.raises(ValueError):
        workspace.offers([target], 5)
    with pytest.raises(ValueError):
        workspace.offers([target], 999)
    with pytest.raises(ValueError):
        workspace.offers([workspace.state.teams[3].players[0]], 11)
    with pytest.raises(ValueError):
        workspace.offers([], 11)
    with pytest.raises(ValueError):
        workspace.offers([target], 11, mode="yolo")


def test_offers_fast(workspace):
    t0 = time.time()
    workspace.offers([_offer_target(workspace)], 11)
    assert time.time() - t0 < 3


def test_offers_offseason(ws_client, monkeypatch):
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
    assert ws.proj is None
    res = ws.offers([_offer_target(ws)], 11)
    if res["packages"]:
        assert all("points/game" in p["why"] for p in res["packages"])
    else:
        assert res["note"]


# ---------- trade finder: "I need a …" ----------

def test_upgrades_position_and_owner(workspace):
    res = workspace.find_upgrades("RB")
    assert res["deals"] and res["note"] is None and len(res["deals"]) <= 8
    for d in res["deals"]:
        assert d["target"]["pos"] == "RB"
        assert d["target"]["team_id"] != 5 and d["partner"] == d["target"]["team_id"]
        assert d["partner_name"] == workspace.state.teams[d["partner"]].name


def test_upgrades_packages_fair_and_mine(workspace):
    mine = _my_asset_ids(workspace)
    for mode in ("winnow", "longterm"):
        for d in workspace.find_upgrades("WR", mode=mode)["deals"]:
            assert d["package"]["fairness"]["fair"] is True
            assert all(a["id"] in mine for a in d["package"]["give"])


def test_upgrades_sorted(workspace):
    b = [d["package"]["benefit"] for d in workspace.find_upgrades("RB")["deals"]]
    assert b == sorted(b, reverse=True)


def test_upgrades_bad_input(workspace):
    with pytest.raises(ValueError):
        workspace.find_upgrades("K")
    with pytest.raises(ValueError):
        workspace.find_upgrades("RB", mode="yolo")


def test_upgrades_fast(workspace):
    t0 = time.time()
    workspace.find_upgrades("WR")
    assert time.time() - t0 < 6


def test_upgrades_none_note(workspace, monkeypatch):
    from dynasty import insights
    monkeypatch.setattr(insights, "WINNOW_GOOD", 1.0)
    res = workspace.find_upgrades("RB")
    assert res["deals"] == []
    assert res["note"] == "No fair upgrade at RB right now."
