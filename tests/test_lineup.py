from dynasty.lineup import optimal_lineup

SLOTS = ["QB", "RB", "RB", "WR", "WR", "TE", "FLEX", "FLEX", "SUPER_FLEX", "K"]
PLAYERS = [
    ("qb1", "QB", 22), ("qb2", "QB", 18),
    ("wr1", "WR", 15), ("wr2", "WR", 14), ("wr3", "WR", 12), ("wr4", "WR", 10),
    ("rb1", "RB", 16), ("rb2", "RB", 13), ("rb3", "RB", 9),
    ("te1", "TE", 8), ("k1", "K", 7),
]


def test_superflex_takes_second_qb():
    out = optimal_lineup(PLAYERS, SLOTS)
    assert out[0] == "qb1" and out[8] == "qb2"


def test_flex_prefers_best_remaining():
    out = optimal_lineup(PLAYERS, SLOTS)
    assert set(out[6:8]) == {"wr3", "wr4"}
    assert "rb3" not in out


def test_zero_projection_benched():
    players = [("wr1", "WR", 15), ("bye", "WR", 0.0), ("wr5", "WR", 5.0)]
    out = optimal_lineup(players, SLOTS)
    assert out[3:5] == ["wr1", "wr5"]
    assert out[6] == "bye"  # only left over for FLEX, never ahead of wr5


def test_empty_position_slot_is_none():
    players = [p for p in PLAYERS if p[1] != "QB"]
    out = optimal_lineup(players, SLOTS)
    assert out[0] is None
    assert out[8] is not None  # superflex falls back to best remaining skill player


def test_no_player_used_twice():
    out = [p for p in optimal_lineup(PLAYERS[:4], SLOTS) if p]
    assert len(out) == len(set(out)) == 4
