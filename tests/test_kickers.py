import pytest

from dynasty.kickers import (STADIUMS, indoor_share, kicker_labels, kicker_profile, kicker_stats, team_kicking, venues)


def _row(pid, team, week, **st):
    return {"player_id": pid, "team": team, "week": week, "player": {"position": "K"}, "stats": {"gp": 1, **st}}


ROWS = [
    # Week 1: 3 of 4 FGs (one 52 made, one 61 made, one 45 missed), 2 of 2 XPs.
    _row("k1", "DEN", 1, fga=4, fgm=3, fgm_30_39=1, fgm_50_59=1, fgm_60p=1, fgm_50p=2, fgmiss=1, fgmiss_40_49=1,
         xpa=2, xpm=2, fgm_lng=61),
    # Week 2: 1 of 2 FGs (missed a 55), 3 of 4 XPs.
    _row("k1", "DEN", 2, fga=2, fgm=1, fgm_20_29=1, fgmiss=1, fgmiss_50_59=1, fgmiss_50p=1, xpa=4, xpm=3, xpmiss=1,
         fgm_lng=24),
    _row("k1", "DEN", 3),  # a game with no kicks still counts as played
    _row("k1", "DEN", 4, gp=0),  # didn't play
    _row("k2", "MIN", 1, fga=1, fgm=1, fgm_40_49=1, xpa=5, xpm=5, fgm_lng=44),
    {"player_id": "wr", "team": "DEN", "week": 1, "player": {"position": "WR"}, "stats": {"gp": 1, "rec": 5}},
]


def test_kicker_stats_volume_range_accuracy():
    k = kicker_stats(ROWS)["k1"]
    assert k["gp"] == 3
    assert k["fga"] == 6 and k["fgm"] == 4
    assert k["fga_pg"] == pytest.approx(2.0)
    assert k["fg_pct"] == pytest.approx(4 / 6)
    assert k["xp_pct"] == pytest.approx(5 / 6)
    assert k["misses_pg"] == pytest.approx(3 / 3)  # 2 FG misses + 1 XP miss over 3 games
    assert k["long"] == 61
    b = {name: {"att": v["att"], "made": v["made"]} for name, v in k["buckets"].items()}
    assert k["buckets"]["50+"]["pct"] == pytest.approx(2 / 3) and k["buckets"]["40-49"]["pct"] == 0.0
    assert b["50+"] == {"att": 3, "made": 2}
    assert b["60+"] == {"att": 1, "made": 1}
    assert b["50-59"] == {"att": 2, "made": 1}
    assert b["40-49"] == {"att": 1, "made": 0}
    assert b["0-39"] == {"att": 2, "made": 2}
    assert k["long_att_pg"] == pytest.approx(1.0) and k["long_made_pg"] == pytest.approx(2 / 3)
    assert "wr" not in kicker_stats(ROWS)


def test_kicker_stats_no_attempts_gives_none_pcts():
    k = kicker_stats([_row("k3", "KC", 1)])["k3"]
    assert k["fg_pct"] is None and k["xp_pct"] is None and k["long"] is None


def test_team_kicking_share_and_ranks():
    t = team_kicking(ROWS)
    # DEN: 6 FGA and 6 XPA over its games with a kicker (weeks 1-3) -> half its scoring trips end in a kick.
    assert t["DEN"]["fga_pg"] == pytest.approx(2.0)
    assert t["DEN"]["kick_share"] == pytest.approx(0.5)
    assert t["MIN"]["kick_share"] == pytest.approx(1 / 6)
    assert t["DEN"]["kick_share_rank"] == 1 and t["MIN"]["kick_share_rank"] == 2  # 1 = most kick-heavy


def test_stadium_table_covers_every_team():
    assert len(STADIUMS) == 32
    assert STADIUMS["MIN"]["roof"] == "dome" and STADIUMS["GB"]["roof"] == "open"
    assert STADIUMS["DEN"]["altitude"]


def test_venues_and_indoor_share():
    games = [{"week": 1, "home": "MIN", "away": "GB"}, {"week": 2, "home": "GB", "away": "MIN"},
             {"week": 3, "home": "DAL", "away": "GB"}]
    v = venues(games)
    assert v["GB"] == {1: "MIN", 2: "GB", 3: "DAL"}
    assert indoor_share("GB", [1, 2, 3], v) == pytest.approx(2 / 3)  # dome + retractable count as indoors
    assert indoor_share("GB", [2], v) == 0.0
    assert indoor_share("GB", [9], v) is None


def test_kicker_profile_combines_everything():
    games = [{"week": 1, "home": "DEN", "away": "MIN"}, {"week": 5, "home": "MIN", "away": "DEN"}]
    p = kicker_profile("k1", "DEN", kicker_stats(ROWS), team_kicking(ROWS), venues(games), played=[1], remaining=[5])
    assert p["home"] == {"team": "DEN", "roof": "open", "altitude": True}
    assert p["indoor_played"] == 0.0 and p["indoor_left"] == 1.0
    assert p["team"]["kick_share"] == pytest.approx(0.5)
    assert p["fga"] == 6
    assert kicker_profile("nobody", None, {}, {}, {}, [], []) is None


def test_kicker_labels():
    k = {"gp": 6, "long_made_pg": 0.6}
    assert kicker_labels(k, "MIN") == ["big_leg", "indoor_k"]
    assert kicker_labels(k | {"gp": 3}, "GB") == []
    assert kicker_labels(k | {"long_made_pg": 0.55}, "ATL") == ["indoor_k"]
    assert kicker_labels(None, "MIN") == []  # not a kicker (or never kicked)
