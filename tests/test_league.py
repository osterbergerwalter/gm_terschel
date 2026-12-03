from dynasty.league import Pick


def test_slots_exclude_bench(state):
    assert state.slots == ["QB", "RB", "RB", "WR", "WR", "TE", "FLEX", "FLEX", "SUPER_FLEX", "K"]


def test_basic_fields(state):
    assert state.season == 2026
    assert state.current_week == 13
    assert state.last_scored_week == 12
    assert state.playoff_start == 15
    assert state.scoring["bonus_rec_te"] == 0.5
    assert len(state.teams) == 12


def test_team5_record(state):
    t = state.teams[5]
    assert t.name == "Team 5"
    assert t.owner == "manager5"
    assert (t.wins, t.losses) == (9, 3)
    assert abs(t.pf - 1863.5) < 0.1
    assert t.division == 4
    assert len(t.players) == 27


def test_team5_picks(state):
    picks = set(state.picks[5])
    assert {p for p in picks if p.season == 2027} == {Pick(2027, 3, 5), Pick(2027, 3, 7)}
    assert {p for p in picks if p.season == 2029} == {Pick(2029, r, 5) for r in (1, 2, 3, 4)}
    assert all(p.season > 2026 for p in picks)


def test_every_pick_owned_once(state):
    all_picks = [p for ps in state.picks.values() for p in ps]
    assert len(all_picks) == len(set(all_picks)) == 12 * 4 * 3


def test_schedule_week14(state):
    assert set(state.schedule) == {13, 14}
    assert (5, 8) in state.schedule[14] or (8, 5) in state.schedule[14]
    assert len(state.schedule[14]) == 6


def test_players_loaded(state):
    p = next(p for p in state.players.values() if p.name == "Tony Pollard")
    assert p.pos == "RB"
    assert p.id in state.teams[5].players


def test_unscored_finished_week_stays_in_schedule(fake_client):
    from dynasty.league import SLEEPER, load_league_state
    from tests.conftest import LEAGUE_ID

    fake_client.routes[f"{SLEEPER}/state/nfl"] = {**fake_client.routes[f"{SLEEPER}/state/nfl"], "week": 14}
    s = load_league_state(LEAGUE_ID, fake_client)
    assert set(s.schedule) == {13, 14}  # week 13 not scored yet, so it must still be simulated


def test_player_physical_fields(state):
    p = next(p for p in state.players.values() if p.name == "Tony Pollard")
    assert (p.height, p.weight, p.years_exp) == (72, 209, 7)
    assert p.birth_date == "1997-04-30"
