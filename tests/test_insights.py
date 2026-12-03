import pytest

from dynasty.insights import fairness, recommend


def test_fair_within_10pct():
    f = fairness(5300, 5120)
    assert f.fair and f.diff == pytest.approx((5120 - 5300) / 5300)


def test_empty_side():
    f = fairness(0, 1000)
    assert not f.fair and f.diff == 1.0
    assert not fairness(0, 0).fair or fairness(0, 0).diff == 0.0


def test_propose_winnow():
    r = recommend(fairness(5300, 5120), "winnow", title_delta=0.021, value_delta=-180, age_delta=-5, balancing_assets=[])
    assert r.verdict == "propose" and "title" in r.reason


def test_counter_names_smallest_fix():
    # I give 6000, get 5000 → overpay 16.7%; adding from their side closes it
    assets = [("Their 2029 3rd", 300.0), ("Their WR", 900.0), ("Their RB", 2000.0)]
    r = recommend(fairness(6000, 5000), "winnow", 0.02, -1000, 0, assets)
    assert r.verdict == "counter" and "Their WR" in r.fix


def test_lopsided_for_them():
    assets = [("Your 2029 2nd", 1500.0), ("Your 2029 4th", 200.0)]
    r = recommend(fairness(4000, 6000), "winnow", 0.03, 2000, 0, assets)
    assert r.verdict == "lopsided" and "Your 2029 2nd" in r.fix


def test_pass_when_fair_but_bad():
    r = recommend(fairness(5000, 5100), "winnow", -0.005, 100, 0, [])
    assert r.verdict == "pass"


def test_longterm_mode_uses_value_and_age():
    good = recommend(fairness(5000, 5300), "longterm", None, 300, -1.5, [])
    old = recommend(fairness(5000, 5300), "longterm", None, 300, 4.0, [])
    assert good.verdict == "propose" and old.verdict == "pass"


def test_winnow_offseason_falls_back():
    r = recommend(fairness(5000, 5100), "winnow", None, 100, 0, [], ppg_delta=2.0)
    assert r.verdict == "propose" and "last season" in r.reason
