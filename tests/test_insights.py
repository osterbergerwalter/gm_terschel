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


from dynasty.insights import CalloutContext, callouts  # noqa: E402


def ctx(**kw):
    base = dict(
        incoming=["in1"], outgoing=["out1"], my_starters_after=["in1", "s2"],
        my_starter_byes={"s2": [16]}, player_team={"in1": "CIN", "out1": "NO", "s2": "DET"},
        player_pos={"in1": "RB", "out1": "RB", "s2": "WR"}, player_name={"in1": "Inco", "out1": "Outgo", "s2": "Star"},
        sos={"in1": 20}, byes={"CIN": [10]}, remaining_weeks=[13, 14, 15, 16, 17],
        games_missed={}, injury={}, value={"in1": 5000.0, "out1": 4000.0}, trend={"in1": 0.0, "out1": 0.0},
        partner_weak_positions=[],
    )
    base.update(kw)
    return CalloutContext(**base)


def kinds(c):
    return {x.kind for x in callouts(c)}


def test_quiet_trade_has_no_callouts():
    assert kinds(ctx()) == set()


def test_schedule():
    assert "schedule" in kinds(ctx(sos={"in1": 4}))
    assert "schedule" not in kinds(ctx(sos={"in1": 20}))


def test_byes_only_when_ahead():
    assert "byes" in kinds(ctx(byes={"CIN": [16]}))
    assert "byes" not in kinds(ctx(byes={"CIN": [9]}, my_starter_byes={"s2": [9]}))


def test_overlap_when_incoming_benched():
    assert "overlap" in kinds(ctx(my_starters_after=["s2"]))


def test_injury_history():
    c = callouts(ctx(games_missed={"in1": {2025: 5, 2024: 0}}))
    assert any(x.kind == "injury" and "Inco" in x.text for x in c)
    assert "injury" in kinds(ctx(injury={"out1": "Questionable"}))


def test_market_buy_low():
    c = callouts(ctx(trend={"in1": -0.06, "out1": 0.0}))
    assert any(x.kind == "market" and "buying low" in x.text for x in c)


def test_partner_needs():
    c = callouts(ctx(partner_weak_positions=["QB"]))
    assert any(x.kind == "needs" and "QB" in x.text for x in c)


def test_lopsided_but_useless_for_me_is_pass():
    # They'd overpay, but it barely moves my title odds: don't suggest sweetening it, just pass
    r = recommend(fairness(1929, 2671), "winnow", 0.009, 742, -3, [("Your WR", 800.0)])
    assert r.verdict == "pass" and r.fix is None
    assert "title odds" in r.reason


def test_overpay_and_useless_is_pass_not_counter():
    r = recommend(fairness(6000, 5000), "winnow", 0.002, -1000, 0, [("Their WR", 900.0)])
    assert r.verdict == "pass" and r.fix is None


def test_longterm_lopsided_but_old_is_pass():
    r = recommend(fairness(3000, 5000), "longterm", None, 2000, 5.0, [("Your 2029 2nd", 1500.0)])
    assert r.verdict == "pass"


def test_playoff_callout_fires():
    out = callouts(ctx(playoff_sos={"in1": 3}, playoff_weeks=[15, 16, 17]))
    texts = [c.text for c in out if c.kind == "schedule"]
    assert any("playoff" in t and "15–17" in t and "3 of 32" in t for t in texts)


def test_playoff_callout_quiet_when_easy():
    out = callouts(ctx(playoff_sos={"in1": 25}, playoff_weeks=[15, 16, 17]))
    assert not any("playoff" in c.text for c in out)


def test_abe_line_stable_and_per_verdict():
    from dynasty.insights import ABE_LINES, abe_line

    a = abe_line("propose", ["1", "2028-1-5"])
    assert a == abe_line("propose", ["2028-1-5", "1"])  # order doesn't matter
    assert a in ABE_LINES["propose"]
    assert abe_line("pass", ["1"]) in ABE_LINES["pass"]
    assert set(ABE_LINES) >= {"propose", "counter", "lopsided", "pass", "picks"}


def test_abe_line_many_picks():
    from dynasty.insights import ABE_LINES, abe_line

    assert abe_line("counter", ["x"], picks_given=3) in ABE_LINES["picks"]
    assert abe_line("counter", ["x"], picks_given=2) in ABE_LINES["counter"]


def test_share_lines_are_neutral():
    from dynasty.insights import ABE_LINES, share_line

    assert share_line(True, ["a"]) in ABE_LINES["share_fair"]
    assert share_line(False, ["a"]) in ABE_LINES["share_uneven"]
    assert not any(" you" in s.lower() for s in ABE_LINES["share_fair"] + ABE_LINES["share_uneven"])


def test_benefit_reason_mentions_discount():
    from dynasty.insights import _benefit

    good, why = _benefit("longterm", None, 300, 0, None, picks_discounted=True)
    assert good and why.endswith("(picks counted 10% less per year until they're drafted)")
    assert "picks counted" not in _benefit("longterm", None, 300, 0, None)[1]
