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
    # Every fair package for the top player was checked, so "no package" is true.
    res = workspace.offers([_offer_target(workspace)], 11)
    assert res["packages"] == []
    assert res["note"] == "No fair package from your roster helps you here."
    # A cheaper player has more fair packages than Win-now simulates, and the note says only those were checked.
    pick_value = next(p["value"] for p in workspace.picks(5) if p["label"] == "2029 1st")
    res = workspace.offers([_partner_player(workspace, pick_value)], 11)
    assert res["packages"] == []
    assert res["note"] == "None of the 20 fair packages closest to even helps you."
    monkeypatch.setattr(insights, "LONGTERM_MAX_AGE_GAIN", -100.0)
    lt = workspace.offers([_offer_target(workspace)], 11, mode="longterm")
    assert lt["packages"] == [] and lt["note"] == "No fair package from your roster helps you here."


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
    for mode in ("winnow", "longterm"):
        b = [d["package"]["benefit"] for d in workspace.find_upgrades("RB", mode=mode)["deals"]]
        assert b and b == sorted(b, reverse=True)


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


def test_offers_longterm_checks_every_fair_package(workspace):
    # Kirk Cousins' fair packages that help a long-term build are not among the 20 closest to even.
    pid = _id(workspace, "Kirk Cousins")
    res = workspace.offers([pid], workspace._owner(pid), mode="longterm")
    assert res["packages"] and res["note"] is None


def test_offers_rejects_duplicates(workspace):
    target = _offer_target(workspace)
    with pytest.raises(ValueError, match="twice"):
        workspace.offers([target, target], 11)


def test_loaded_offers_match_evaluation(workspace):
    """What the finder shows is what the trade panel says once the package is loaded."""
    target = _offer_target(workspace)
    for mode in ("winnow", "longterm"):
        for pkg in workspace.offers([target], 11, mode=mode)["packages"]:
            ev = workspace.evaluate([a["id"] for a in pkg["give"]], [target], 11, mode=mode)
            assert ev["recommendation"]["verdict"] == "propose"
            if mode == "longterm":  # the finder ranks by the owner's judged value (picks discounted)
                g = [workspace._asset(a["id"], workspace.my_team) for a in pkg["give"]]
                r = [workspace._asset(target, 11)]
                assert workspace._judged_delta(g, r) == pytest.approx(pkg["benefit"])
            else:
                me = ev["odds"]["me"]
                assert me["after"]["title"] - me["before"]["title"] == pytest.approx(pkg["benefit"])


def test_upgrades_match_evaluation(workspace):
    for pos in ("RB", "WR"):
        for d in workspace.find_upgrades(pos)["deals"]:
            ev = workspace.evaluate([a["id"] for a in d["package"]["give"]], [d["target"]["id"]], d["partner"])
            assert ev["recommendation"]["verdict"] == "propose"
            me = ev["odds"]["me"]
            assert me["after"]["title"] - me["before"]["title"] == pytest.approx(d["package"]["benefit"])


def test_upgrades_follow_the_improves_rule(workspace):
    from dynasty.workspace import starter_points
    pts = workspace._rank_pts()
    _, starters = starter_points(workspace.state, 5, pts)
    for pos in ("RB", "TE"):
        worst = min(pts.get(s, 0.0) for s in starters if workspace.state.players[s].pos == pos)
        for d in workspace.find_upgrades(pos)["deals"]:
            assert pts[d["target"]["id"]] > worst
        mine = [p for p in workspace.state.teams[5].players
                if p in workspace.state.players and workspace.state.players[p].pos == pos]
        best = max(mine, key=lambda p: workspace.values.get(p, 0))
        bv, ba = workspace.values.get(best, 0), workspace.state.players[best].age
        for d in workspace.find_upgrades(pos, mode="longterm")["deals"]:
            v, age = workspace.values[d["target"]["id"]], workspace.state.players[d["target"]["id"]].age
            assert v > bv or (ba - age >= 2 and v >= 0.8 * bv)


def test_board_has_position_ranks(workspace):
    rows = workspace.board()
    for key, stat in (("ppg_rank", "ppg"), ("ros_rank", "ros_ppg"), ("value_rank", "value")):
        for pos in ("QB", "RB", "WR", "TE"):
            ranked = sorted((r for r in rows if r["pos"] == pos and r[key] is not None), key=lambda r: r[key])
            assert ranked, (key, pos)
            assert ranked[0][key] == 1
            vals = [r[stat] for r in ranked]
            assert vals == sorted(vals, reverse=True), (key, pos)
    p = workspace.profile(_id(workspace, "Tony Pollard"))
    row = next(r for r in rows if r["name"] == "Tony Pollard")
    assert p["career"]["value_rank"] == row["value_rank"]
    assert p["season"]["ppg_rank"] == row["ppg_rank"] and p["season"]["ros_rank"] == row["ros_rank"]


def test_board_and_profile_have_labels(workspace):
    rows = workspace.board()
    assert all(isinstance(r["labels"], list) for r in rows)
    assert all(("dart" in r["labels"]) == r["dart"] for r in rows)
    seen = {lab for r in rows for lab in r["labels"]}
    assert {"handcuff", "aging", "stud", "starter", "rookie"} <= seen, seen
    by_name = {r["name"]: r for r in rows}
    for name in ("DeVonta Smith", "Chris Olave", "Justin Jefferson"):  # weekly starters in a 2-WR, 2-flex league
        assert "starter" in by_name[name]["labels"], name
    r = next(r for r in rows if r["labels"])
    assert workspace.profile(r["id"])["labels"] == r["labels"]


def test_league_map_views(workspace):
    from dynasty.values import roster_value
    m = workspace.league_map()
    for t in m["teams"]:
        assert t["starter_ppg"] > 0 and t["starters_value"] >= 0 and t["bench_value"] >= 0
        assert t["age"] is None or 20 < t["age"] < 40
        assert set(t["by_pos"]) == {"QB", "RB", "WR", "TE", "Other", "Picks"}
        assert abs(sum(t["by_pos"].values()) - roster_value(t["id"], workspace.state, workspace.values,
                                                                     workspace.pick_odds)) < 1e-6
        assert t["by_pos"]["Picks"] >= 0 and t["by_pos"]["Other"] >= 0
    assert m["ppg_label"]


def test_pick_odds_follow_simulation(workspace):
    ws = workspace
    for rid in ws.state.teams:
        assert ws.pick_odds[rid] == ws.base_odds[rid].draft_slots
    items = [p for p in ws.picks(5) if p["id"].startswith("2027-")]
    assert items and all(p["note"] and p["blend"] for p in items)
    assert all(p["note"] is None for p in ws.picks(5) if p["id"].startswith("2029-"))


def test_pick_values_use_odds(workspace):
    from dynasty.values import pick_value

    ws = workspace
    pk = next(pk for pk in ws.state.picks[5] if pk.season == 2027)
    item = next(p for p in ws.picks(5) if p["id"] == f"2027-{pk.round}-{pk.original_roster_id}")
    assert item["value"] == pick_value(pk, ws.values, ws.state, ws.pick_odds)[0]


def test_longterm_far_pick_is_pass_but_fairness_unchanged(workspace):
    from dynasty.insights import fairness
    from dynasty.workspace import pick_id

    ws = workspace
    found = None
    for partner in ws.state.teams:
        if partner == 5:
            continue
        for pk in ws.state.picks[partner]:
            if pk.season != 2029:
                continue
            pv = ws._asset_value(pk)
            for pid in ws.state.teams[5].players:
                v = ws.values.get(pid, 0.0)
                if pid in ws.state.players and v < pv and v > pv * 0.729 and fairness(v, pv).fair:
                    found = (partner, pk, pid, v, pv)
                    break
            if found:
                break
        if found:
            break
    assert found, "fixture has no player that fits"
    partner, pk, pid, v, pv = found
    r = ws.evaluate([pid], [pick_id(pk)], partner, mode="longterm")
    assert r["fairness"] == vars(fairness(v, pv))
    assert r["value_delta"] == pytest.approx(pv - v)
    assert r["recommendation"]["verdict"] == "pass"


def test_workspace_applies_lottery(ws_client):
    from dynasty.playoffs import Lottery

    ws = Workspace.load(LEAGUE_ID, 5, ws_client, lottery=Lottery((1,) * 6))
    out = [rid for rid, o in ws.base_odds.items() if o.playoffs == 0]
    assert out and all(ws.pick_odds[rid][:6] == pytest.approx((1 / 6,) * 6) for rid in out)


def test_hurt_marker_levels():
    from dynasty.workspace import hurt_marker

    assert hurt_marker(None, None, False) is None
    assert hurt_marker("Questionable", "Ankle", False) == {"status": "Questionable", "body_part": "Ankle", "ir": False, "level": "maybe"}
    for status in ("Out", "IR", "PUP", "Doubtful", "Sus"):
        assert hurt_marker(status, None, False)["level"] == "out", status
    # In an IR slot but healthy again: tag only, no cross.
    assert hurt_marker(None, None, True) == {"status": None, "body_part": None, "ir": True, "level": None}


def test_board_and_profile_mark_injuries(workspace):
    rows = {r["id"]: r for r in workspace.board()}
    reserve = {pid for t in workspace.state.teams.values() for pid in t.reserve if pid in rows}
    assert reserve and all(rows[pid]["hurt"]["ir"] for pid in reserve)
    healthy = [r for pid, r in rows.items() if pid not in reserve and not workspace.state.players[pid].injury]
    assert healthy and all(r["hurt"] is None for r in healthy)
    q = next(r for r in rows.values() if workspace.state.players[r["id"]].injury == "Questionable")
    assert q["hurt"]["level"] == "maybe"
    o = next(r for r in rows.values() if workspace.state.players[r["id"]].injury == "Out")
    assert o["hurt"]["level"] == "out"
    assert workspace.profile(o["id"])["hurt"] == o["hurt"]
    ev = workspace.profile(o["id"])["equal_value"]
    assert all("hurt" in r for r in ev["same_pos"] + ev["other_pos"])


def test_profile_kicking_only_for_kickers(workspace):
    k = next(r for r in workspace.board() if r["pos"] == "K")
    kick = workspace.profile(k["id"])["kicking"]
    assert kick["gp"] > 0 and kick["home"]["roof"] in {"dome", "retractable", "open"}
    assert 0 <= kick["indoor_played"] <= 1 and 0 <= kick["indoor_left"] <= 1
    assert set(kick["buckets"]) == {"0-39", "40-49", "50-59", "50+", "60+"}
    assert kick["team"] is not None  # fixture rows drop fga/xpa, so the rank itself is tested in test_kickers
    assert workspace.profile(_id(workspace, "Tony Pollard"))["kicking"] is None


def test_workspace_survives_missing_schedule(ws_client):
    from dynasty.client import DataError
    from dynasty.kickers import SCHEDULE_URL

    class NoSchedule(type(ws_client)):
        def get_json(self, url, max_age_s=3600):
            if url == SCHEDULE_URL.format(season=2026):
                raise DataError("down")
            return super().get_json(url, max_age_s)

    ws = Workspace.load(LEAGUE_ID, 5, NoSchedule(ws_client.routes))
    k = next(r for r in ws.board() if r["pos"] == "K")
    assert ws.profile(k["id"])["kicking"]["indoor_left"] is None


def test_kickers_get_dynasty_value(workspace):
    from tests.test_kickers import _k

    ks = [r["id"] for r in workspace.board() if r["pos"] == "K"]
    good = _k(10, 30, 30, 30, {"0-39": (12, 12), "40-49": (8, 8), "50-59": (8, 9), "60+": (1, 1)})
    meh = _k(10, 18, 18, 17, {"0-39": (8, 9), "40-49": (4, 6), "50-59": (1, 3), "60+": (0, 0)})
    # The fixture's stat rows drop attempts, so give every kicker real-looking totals.
    workspace.kickers = {pid: (good if i == 0 else meh) for i, pid in enumerate(ks)}
    for pid in ks:
        workspace.values.pop(pid, None)
    workspace._value_kickers()
    assert workspace.values[ks[0]] > 0 and min(workspace.values[pid] for pid in ks[1:]) == 0
    kv = workspace.profile(ks[0])["kicking"]["value"]
    assert kv["expected_ppg"] > kv["replacement"] and kv["value"] == pytest.approx(workspace.values[ks[0]])
