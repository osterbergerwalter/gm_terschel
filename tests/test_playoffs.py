from dynasty.playoffs import draft_slots, order_nonplayoff, order_playoff, seed_playoffs, tier_of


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


def test_order_nonplayoff_record_then_points():
    wins = {1: 3, 2: 3, 3: 5}
    pf = {1: 900, 2: 850, 3: 800}
    assert order_nonplayoff([1, 2, 3], wins, pf) == [2, 1, 3]
    assert order_nonplayoff([1, 2, 3], wins, pf, "points") == [3, 2, 1]
    assert order_nonplayoff([1, 2, 3], wins, pf, "bogus") == [2, 1, 3]


def test_order_nonplayoff_full_tie_is_deterministic():
    assert order_nonplayoff([5, 4], {4: 3, 5: 3}, {4: 800, 5: 800}) == [4, 5]


def test_order_playoff_champion_last_same_round_by_seed():
    seeds = [10, 20, 30, 40, 50, 60]           # seed 1 … 6
    out = {40: 1, 50: 1, 10: 2, 30: 2, 20: 3}  # 60 won it all
    assert order_playoff(seeds, out, champion=60) == [50, 40, 30, 10, 20, 60]


def test_draft_slots_and_tiers():
    assert draft_slots([7, 8], [9]) == {7: 1, 8: 2, 9: 3}
    assert [tier_of(s, 12) for s in (1, 4, 5, 8, 9, 12)] == ["Early", "Early", "Mid", "Mid", "Late", "Late"]
    assert [tier_of(s, 10) for s in (4, 5, 7, 8)] == ["Early", "Mid", "Mid", "Late"]
