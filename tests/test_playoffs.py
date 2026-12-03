from dynasty.playoffs import seed_playoffs


def _standings(state):
    t = state.teams.values()
    return ({x.roster_id: x.wins for x in t}, {x.roster_id: x.pf for x in t}, {x.roster_id: x.division for x in t})


def test_matches_live_bracket(state):
    # Sleeper's winners_bracket on 2026-12-02: 3v5, 11v9 in round 1; 8 and 1 on byes.
    assert seed_playoffs(*_standings(state)) == [8, 1, 9, 3, 5, 11]


def test_division_winner_beats_better_wildcard():
    wins = {1: 6, 2: 9, 3: 8, 4: 7, 5: 5, 6: 4, 7: 3, 8: 2}
    pf = {k: 100.0 for k in wins}
    div = {1: 1, 2: 2, 3: 2, 4: 2, 5: 1, 6: 1, 7: 2, 8: 1}
    seeds = seed_playoffs(wins, pf, div, n_seeds=4)
    assert seeds[:2] == [2, 1]  # 6-win division-1 winner ahead of 8-win wildcard
    assert seeds[2:] == [3, 4]


def test_pf_breaks_tie():
    wins = {1: 9, 2: 9, 3: 7, 4: 7}
    pf = {1: 100.0, 2: 120.0, 3: 90.0, 4: 95.0}
    div = {1: 1, 2: 1, 3: 2, 4: 2}
    assert seed_playoffs(wins, pf, div, n_seeds=3) == [2, 4, 1]
