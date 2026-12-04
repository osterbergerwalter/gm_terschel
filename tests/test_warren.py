import pytest

from dynasty import warren
from dynasty.league import SLEEPER
from dynasty import projections as pj
from dynasty.warren import TRENDING_URL, darts, fa_labels, free_agents, handcuffs, kickers, suggested_drop, young_wrs


def _fa(ws):
    return free_agents(ws.client.get_json(f"{SLEEPER}/players/nfl"), ws.state)


def _stat_rows(ws, weeks):
    return {w: ws.client.get_json(pj.STATS_URL.format(season=ws.state.season, week=w)) for w in weeks}


def _proj_rows(ws):
    return {w: ws.client.get_json(pj.PROJ_URL.format(season=ws.state.season, week=w)) for w in warren.upcoming_weeks(ws)}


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


def test_young_wrs(warren_ws):
    rows = young_wrs(warren_ws, _fa(warren_ws), _stat_rows(warren_ws, [10, 11, 12]))
    assert [r["id"] for r in rows] == ["90004"]
    assert rows[0]["targets_pg"] == pytest.approx(6.0) and rows[0]["snap_share"] == pytest.approx(45 / 65)
    assert "6.0 targets a game" in rows[0]["reason"]


def test_darts_trending_first(warren_ws):
    rows = darts(warren_ws, _fa(warren_ws), {"90006": 1200, "90001": 300}, exclude={"90004"})
    assert rows[0]["id"] == "90006" and rows[0]["trending_adds"] == 1200
    assert "added in 1,200 leagues today" in rows[0]["reason"]
    assert "90004" not in {r["id"] for r in rows}
    assert len(rows) <= 15


def test_darts_without_trending(warren_ws):
    assert any(r["id"] == "90006" for r in darts(warren_ws, _fa(warren_ws), None))


def test_kickers_beat_mine(warren_ws):
    rows = kickers(warren_ws, _fa(warren_ws), _proj_rows(warren_ws))
    k = next(r for r in rows if r["id"] == "90007")
    assert k["basis"] == "playoffs" and k["vs_mine"] > 0
    assert "over Brandon McManus" in k["reason"] and len(rows) <= 5


def test_drop_when_full(warren_ws):
    spots, drop = suggested_drop(warren_ws)
    assert spots == 0 and drop["name"] == "Zachariah Branch" and "Lowest value on your bench" in drop["reason"]


def test_open_spot_means_no_drop(warren_ws):
    _, drop = suggested_drop(warren_ws)
    warren_ws.state.teams[5].players.remove(drop["id"])
    assert suggested_drop(warren_ws) == (1, None)


def test_warren_payload_cached(warren_ws):
    w = warren_ws.warren()
    assert set(w) == {"handcuffs", "young_wrs", "darts", "kickers", "drop", "open_spots", "quip", "notes"}
    assert warren_ws.warren() is w and w["quip"]
    shown = [r["id"] for r in w["handcuffs"]["yours"] + w["handcuffs"]["league"] + w["young_wrs"] + w["darts"]]
    assert len(shown) == len(set(shown))  # each player in one section
    assert {"90001", "90004", "90006", "90007"} <= set(shown) | {r["id"] for r in w["kickers"]}


def test_trending_down_is_a_note(warren_ws):
    del warren_ws.client.routes[TRENDING_URL]
    w = warren_ws.warren()
    assert w["darts"] and "trending" in " ".join(w["notes"])


def test_offseason_warren(warren_ws):
    warren_ws.last_ppg = {k: v for k, v in warren_ws.ros_ppg.items() if v}  # stand-in for last season
    warren_ws.proj = None
    for wk in warren.upcoming_weeks(warren_ws):  # no projections published for the weeks ahead
        warren_ws.client.routes[pj.PROJ_URL.format(season=warren_ws.state.season, week=wk)] = []
    w = warren_ws.warren()
    assert w["kickers"] == [] and any("kicker projections" in n for n in w["notes"])
    yours = w["handcuffs"]["yours"]
    assert yours and all(r["odds"] is None and "title odds" not in r["reason"] for r in yours)


@pytest.mark.parametrize("n,want", [(1, "1st"), (2, "2nd"), (3, "3rd"), (11, "11th"), (12, "12th"), (13, "13th"),
                                    (21, "21st"), (62, "62nd"), (83, "83rd"), (87, "87th")])
def test_ordinal(n, want):
    assert warren._ordinal(n) == want


def test_value_change_is_against_a_month_ago():
    assert warren._month_change(173, -664) == "down 79% this month"  # was 837
    assert warren._month_change(234, 80) == "up 52% this month"      # was 154
    assert warren._month_change(29, 29) == "new to the market this month"
    assert warren._month_change(500, 0) == ""


def test_note_when_none_of_your_backs_has_a_free_agent_cuff(warren_ws, monkeypatch):
    monkeypatch.setattr(warren, "handcuffs", lambda ws, fa: {"yours": [], "league": [{"id": "x", "takeover_ppg": 1}]})
    assert any("your" in n and "backup" in n for n in warren.build(warren_ws)["notes"])


def test_young_wr_window_skips_his_bye(warren_ws):
    rows = _stat_rows(warren_ws, [9, 10, 11, 12])
    rows[11] = [r for r in rows[11] if r.get("team") != "NYG"]  # NYG bye in week 11
    rows[9] = list(rows[9]) + [{"player_id": "90004", "week": 9, "team": "NYG", "player": {"position": "WR"},
                                "stats": {"gp": 1.0, "off_snp": 45.0, "tm_off_snp": 65.0, "rec_tgt": 6.0}}]
    r = next(r for r in young_wrs(warren_ws, _fa(warren_ws), rows) if r["id"] == "90004")
    assert r["targets_pg"] == pytest.approx(6.0) and r["snap_share"] == pytest.approx(45 / 65)


def test_kickers_in_the_playoffs_without_season_projections(warren_ws):
    rows = _proj_rows(warren_ws)
    warren_ws.proj = None  # playoffs under way: the season simulation isn't loaded
    ks = kickers(warren_ws, _fa(warren_ws), rows)
    assert any(r["id"] == "90007" and r["vs_mine"] > 0 for r in ks)
