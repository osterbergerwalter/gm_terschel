from dynasty.scoring import score


def test_rb_line(state):
    stats = {"rec": 3, "rec_yd": 20, "rush_yd": 60, "rush_td": 1, "fum_lost": 1}
    assert score(stats, state.scoring) == 3 + 2 + 6 + 6 - 2


def test_te_premium(state):
    assert score({"rec": 4, "bonus_rec_te": 4, "rec_yd": 40}, state.scoring) == 4 + 2 + 4


def test_qb_line(state):
    assert abs(score({"pass_yd": 250, "pass_td": 2, "pass_int": 1}, state.scoring) - (10 + 8 - 2)) < 1e-9


def test_unknown_keys_ignored(state):
    assert score({"pts_ppr": 99, "adp_dd_ppr": 3}, state.scoring) == 0.0
