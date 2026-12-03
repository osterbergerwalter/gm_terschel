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


from dynasty.league import Player  # noqa: E402
from dynasty.playerstats import games_played, is_dart_throw, physical_percentiles  # noqa: E402


def test_percentiles_bounds():
    raw = load("players_min.json")
    pct = physical_percentiles(raw)
    vals = [v for hw in pct.values() for v in hw if v is not None]
    assert vals and all(0 <= v <= 100 for v in vals)
    rbs = {pid: int(r["height"]) for pid, r in raw.items() if r.get("position") == "RB" and r.get("height")}
    tallest = max(rbs, key=rbs.get)
    assert pct[tallest][0] >= 90


def test_missing_height_is_none_and_not_dart(state):
    raw = {"a": {"position": "RB", "height": "", "weight": "", "active": True},
           "b": {"position": "RB", "height": "70", "weight": "200", "active": True}}
    pct = physical_percentiles(raw)
    assert pct["a"] == (None, None)
    state.players["a"] = Player("a", "No Size", "RB", "TEN", 22.0, None)
    assert not is_dart_throw("a", state, {"a": 100.0, "b": 9000.0}, pct)


def test_games_played_history(state, full_client):
    pid = next(p.id for p in state.players.values() if p.name == "Tony Pollard")
    gp = games_played(full_client, [2023, 2024, 2025])
    assert gp[pid][2025] == 17


def test_dart_throw_rules(state):
    state.players["y"] = Player("y", "Young Big", "WR", "TEN", 23.0, None)
    state.players["o"] = Player("o", "Old Big", "WR", "TEN", 26.0, None)
    values = {"y": 500.0, "o": 500.0, "s1": 6000.0, "s2": 7000.0}
    for pid in ("s1", "s2"):
        state.players[pid] = Player(pid, pid, "WR", "TEN", 25.0, None)
    pct = {"y": (40.0, 75.0), "o": (80.0, 80.0), "s1": (50.0, 50.0), "s2": (50.0, 50.0)}
    assert is_dart_throw("y", state, values, pct)
    assert not is_dart_throw("o", state, values, pct)
    assert not is_dart_throw("s2", state, values, pct)


def test_usage_percentiles_within_position(state):
    from dynasty.playerstats import SeasonStats, usage_percentiles

    rbs = [p.id for p in state.players.values() if p.pos == "RB"][:4]
    qb = next(p.id for p in state.players.values() if p.pos == "QB")
    mk = lambda gp, car: SeasonStats(gp, 10.0, 0.5, car, 2.0, [])  # noqa: E731
    stats = {rbs[0]: mk(5, 10), rbs[1]: mk(5, 15), rbs[2]: mk(5, 20), rbs[3]: mk(2, 50), qb: mk(5, 30)}
    pct = usage_percentiles(stats, state)
    assert pct[rbs[2]]["carries_pg"] == pytest.approx(250 / 3)
    assert pct[rbs[0]]["carries_pg"] == pytest.approx(50 / 3)
    assert pct[rbs[3]] == {"snap_share": None, "carries_pg": None, "targets_pg": None}
    assert pct[qb]["carries_pg"] == 50.0  # alone at QB


def test_usage_percentiles_skip_kickers(state):
    from dynasty.playerstats import SeasonStats, usage_percentiles

    ks = [p.id for p in state.players.values() if p.pos == "K"][:2]
    stats = {k: SeasonStats(5, 8.0, None, 0.0, 0.0, []) for k in ks}
    assert all(v is None for k in ks for v in usage_percentiles(stats, state)[k].values())


def test_past_top_finishes(state):
    from dynasty.playerstats import past_top_finishes
    from dynasty.projections import SEASON_STATS_URL
    from tests.conftest import FakeClient

    rbs = [p.id for p in state.players.values() if p.pos == "RB"][:9]
    qb = next(p.id for p in state.players.values() if p.pos == "QB")
    # RB i scores (10 - i) touchdowns' worth per game; the 7th..9th miss the top 6
    rows = [{"player_id": pid, "stats": {"gp": 10, "rush_td": 10 * (10 - i)}} for i, pid in enumerate(rbs)]
    rows[0]["stats"]["gp"] = 7  # best per game, but too few games to count
    rows.append({"player_id": qb, "stats": {"gp": 12, "pass_td": 1}})
    others = [p.id for p in state.players.values() if p.pos == "WR"][:3]
    rows += [{"player_id": pid, "stats": {"gp": 17}} for pid in others]  # games only, no points
    client = FakeClient({SEASON_STATS_URL.format(season=2025): rows})
    top = past_top_finishes(client, [2025], state)
    assert {pid for pid, yrs in top.items() if 2025 in yrs} == set(rbs[1:7]) | {qb}


def test_games_started_only_for_seasons_that_report_starts(state):
    from dynasty.playerstats import games_started
    from dynasty.projections import SEASON_STATS_URL
    from tests.conftest import FakeClient

    client = FakeClient({
        SEASON_STATS_URL.format(season=2024): [{"player_id": "a", "stats": {"gp": 8, "gs": 5}},
                                               {"player_id": "b", "stats": {"gp": 2}}],
        SEASON_STATS_URL.format(season=2025): [{"player_id": "a", "stats": {"gp": 6}}],  # no starts reported
    })
    assert games_started(client, [2024, 2025]) == {2024: {"a": 5, "b": 0}}
