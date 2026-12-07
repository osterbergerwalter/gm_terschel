import pytest

from dynasty.playoffs import (Lottery, draft_slots, lottery_odds, nonplayoff_slot_odds, order_nonplayoff, order_playoff,
                              seed_playoffs, tier_of)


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


LOTTERY = Lottery(weights=(10, 8, 6, 4, 2, 1), floors=(3, 4, 5))  # worst team first


def test_lottery_first_pick_matches_slips():
    first = [row[0] for row in lottery_odds(LOTTERY)]
    assert first == pytest.approx([10 / 31, 8 / 31, 6 / 31, 4 / 31, 2 / 31, 1 / 31])


def test_lottery_rows_and_columns_sum_to_one():
    m = lottery_odds(LOTTERY)
    assert all(sum(row) == pytest.approx(1) for row in m)
    assert all(sum(col) == pytest.approx(1) for col in zip(*m))


def test_lottery_floors_hold():
    m = lottery_odds(LOTTERY)
    assert sum(m[0][3:]) == 0 and sum(m[1][4:]) == 0 and sum(m[2][5:]) == 0
    assert m[0][2] == pytest.approx(0.407, abs=0.001)   # worst team falls to its floor 40.7% of the time
    assert m[5][5] == pytest.approx(0.610, abs=0.001)   # best non-playoff team keeps #6 61.0%


def test_lottery_without_floors_is_plain_draw():
    m = lottery_odds(Lottery(weights=(1, 1), floors=()))
    assert m == [[0.5, 0.5], [0.5, 0.5]]


def test_lottery_from_setting_validates():
    assert Lottery.from_setting({"weights": [10, 8, 6], "floors": [2]}) == Lottery((10, 8, 6), (2,))
    for bad in (None, "x", {"weights": []}, {"weights": [1, -1]}, {"weights": [1, 2], "floors": ["a"]},
                {"weights": [1, 2], "floors": [0]}):
        assert Lottery.from_setting(bad) is None


def test_nonplayoff_slot_odds_with_and_without_lottery():
    assert nonplayoff_slot_odds([7, 8], Lottery((1, 1))) == {7: [0.5, 0.5], 8: [0.5, 0.5]}
    assert nonplayoff_slot_odds([7, 8], None) == {7: [1.0, 0.0], 8: [0.0, 1.0]}
    assert nonplayoff_slot_odds([7, 8, 9], Lottery((1, 1))) == {7: [1, 0, 0], 8: [0, 1, 0], 9: [0, 0, 1]}  # size mismatch


def test_lottery_is_fast_for_big_leagues():
    import time

    t = time.perf_counter()
    m = lottery_odds(Lottery(tuple(range(14, 0, -1)), (3, 4, 5)))
    assert time.perf_counter() - t < 2 and all(sum(r) == pytest.approx(1) for r in m)
