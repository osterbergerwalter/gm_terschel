from dynasty.categories import player_labels


def labels(**kw):
    base = dict(pos="WR", age=25.0, depth=1, trend_pct=0.0, weekly=[], prod_rank=None,
                value_rank=None, games=None, years_exp=3, season=2026, past_top=None, starts=None)
    return player_labels(**(base | kw))


def test_quiet_player_has_no_labels():
    assert labels() == []


def test_rising_and_falling_only_for_relevant_players():
    assert "rising" in labels(trend_pct=0.15, value_rank=36) and "rising" not in labels(trend_pct=0.14, value_rank=36)
    assert "falling" in labels(trend_pct=-0.15, value_rank=1) and "falling" not in labels(trend_pct=-0.14, value_rank=1)
    assert "rising" not in labels(trend_pct=0.5, value_rank=37)
    assert "falling" not in labels(trend_pct=-0.5, value_rank=None)


def test_aging_past_position_peak():
    assert "aging" in labels(pos="RB", age=27.0)
    assert "aging" not in labels(pos="RB", age=26.0)
    assert "aging" not in labels(pos="QB", age=33.0)
    assert "aging" not in labels(age=None)


def test_breakout_needs_six_games_and_a_real_jump():
    early = [(w, 8.0) for w in range(1, 7)]
    hot = early + [(7, 14.0), (8, 13.0), (9, 15.0)]
    assert "breakout" in labels(weekly=[(w, p, None) for w, p in hot])
    assert "breakout" in labels(weekly=[(w, p, None) for w, p in hot], value_rank=13)
    assert "breakout" not in labels(weekly=[(w, p, None) for w, p in hot], value_rank=12)  # already established
    # 50% up but under 6 points more per game
    small = [(w, 6.0) for w in range(1, 7)] + [(7, 11.0), (8, 11.0), (9, 11.0)]
    assert "breakout" not in labels(weekly=[(w, p, None) for w, p in small])
    # missed weeks don't count as games
    few = [(1, 5.0), (2, None), (3, 5.0), (4, 12.0), (5, 12.0), (6, 12.0)]
    assert "breakout" not in labels(weekly=[(w, p, None) for w, p in few])


def test_buy_low_and_sell_high():
    assert "buy_low" in labels(prod_rank=10, value_rank=22)
    assert "buy_low" not in labels(prod_rank=10, value_rank=21)
    assert "buy_low" not in labels(prod_rank=40, value_rank=60)  # not producing enough to matter
    assert "sell_high" in labels(prod_rank=22, value_rank=10)
    assert "sell_high" not in labels(prod_rank=22, value_rank=10, age=22.0)  # young: value is about later
    assert "sell_high" not in labels(prod_rank=None, value_rank=10)


def test_injury_risk_counts_seasons_in_the_nfl():
    assert "injury_risk" in labels(games={2023: 10, 2024: 17, 2025: 12})
    assert "injury_risk" not in labels(games={2023: 10, 2024: 17, 2025: 13})
    # 2023 was before he entered the league
    assert "injury_risk" not in labels(games={2023: 0, 2024: 9, 2025: 17}, years_exp=2)
    # one season with 10+ missed games is enough...
    assert "injury_risk" in labels(pos="RB", games={2023: 16, 2024: 4, 2025: 17}, years_exp=9)
    assert "injury_risk" not in labels(pos="RB", games={2023: 16, 2024: 8, 2025: 17}, years_exp=9)
    # ...unless it was his rookie year (often a healthy backup who didn't play)
    assert "injury_risk" not in labels(games={2025: 3}, years_exp=1)
    assert "injury_risk" in labels(games={2024: 17, 2025: 3}, years_exp=2)
    # only QB/RB/WR/TE: kickers miss games by being cut
    assert "injury_risk" not in labels(pos="K", games={2023: 17, 2024: 0, 2025: 0}, years_exp=9)


def test_handcuff_is_a_backup_rb():
    assert "handcuff" in labels(pos="RB", depth=2)
    assert "handcuff" not in labels(pos="RB", depth=1)
    assert "handcuff" not in labels(pos="WR", depth=2)


def test_stud_is_top_six_by_value_and_production():
    assert labels(prod_rank=6, value_rank=6)[0] == "stud"
    assert "stud" not in labels(prod_rank=7, value_rank=1)
    assert "stud" not in labels(prod_rank=1, value_rank=7)
    assert "stud" not in labels(prod_rank=None, value_rank=1)
    assert "stud" not in labels(pos="DB", prod_rank=1, value_rank=1)


def test_potential_stud_is_young_valued_elite_not_producing_yet():
    assert "potential_stud" in labels(pos="RB", age=23.5, value_rank=5, prod_rank=17)
    assert "potential_stud" in labels(pos="RB", age=22.0, value_rank=12, prod_rank=None)
    assert "potential_stud" not in labels(pos="RB", age=24.0, value_rank=5, prod_rank=17)  # past first peak year
    assert "potential_stud" not in labels(pos="RB", age=22.0, value_rank=13, prod_rank=40)
    assert "potential_stud" not in labels(pos="RB", age=22.0, value_rank=3, prod_rank=4)  # already a stud
    # a young player is never "sell high" at the same time
    assert "sell_high" not in labels(pos="RB", age=23.5, value_rank=5, prod_rank=17)
    assert "sell_high" in labels(pos="RB", age=24.0, value_rank=5, prod_rank=17)


def test_previous_stud_needs_a_past_top_finish_and_not_a_stud_now():
    assert "previous_stud" in labels(past_top=[2024])
    assert "previous_stud" not in labels(past_top=[])
    assert "previous_stud" not in labels(past_top=[2024], prod_rank=2, value_rank=3)


def test_starter_is_within_how_many_the_league_starts_at_his_position():
    assert "starter" in labels(prod_rank=34, starters=34)
    assert "starter" not in labels(prod_rank=35, starters=34)
    assert "starter" in labels(prod_rank=21, value_rank=60, starters=34)  # value doesn't matter: it's about now
    assert "starter" not in labels(prod_rank=3, value_rank=3, starters=34)  # a stud instead
    assert "starter" not in labels(prod_rank=5, starters=None)  # league starts none at his position
    assert "starter" not in labels(pos="K", prod_rank=2, starters=12)


def test_outperforming_beats_his_projection_rank():
    played = [(w, 15.0, None) for w in range(1, 7)]
    assert "outperforming" in labels(pos="QB", ppg_rank=3, ros_rank=12, weekly=played)
    assert "outperforming" in labels(ppg_rank=24, ros_rank=30, weekly=played)
    assert "outperforming" not in labels(ppg_rank=25, ros_rank=40, weekly=played)  # not producing enough to matter
    assert "outperforming" not in labels(ppg_rank=3, ros_rank=8, weekly=played)  # gap under 6
    assert "outperforming" not in labels(ppg_rank=3, ros_rank=None, weekly=played)  # out of season
    assert "outperforming" not in labels(ppg_rank=3, ros_rank=12, weekly=played[:5])  # too few games
    assert "outperforming" not in labels(pos="K", ppg_rank=1, ros_rank=20, weekly=played)


def test_rookie_is_first_nfl_season():
    assert "rookie" in labels(years_exp=0)
    assert "rookie" not in labels(years_exp=1)
    assert "rookie" not in labels(years_exp=None)


def test_underperforming_trails_his_projection_rank():
    played = [(w, 10.0, None) for w in range(1, 7)]
    assert "underperforming" in labels(ppg_rank=20, ros_rank=5, weekly=played)
    assert "underperforming" in labels(ppg_rank=30, ros_rank=24, weekly=played)
    assert "underperforming" not in labels(ppg_rank=40, ros_rank=25, weekly=played)  # not projected to matter
    assert "underperforming" not in labels(ppg_rank=10, ros_rank=5, weekly=played)  # gap under 6
    assert "underperforming" not in labels(ppg_rank=20, ros_rank=None, weekly=played)  # out of season
    assert "underperforming" not in labels(ppg_rank=20, ros_rank=5, weekly=played[:5])  # too few games
    assert "underperforming" not in labels(pos="K", ppg_rank=20, ros_rank=1, weekly=played)
    assert "outperforming" not in labels(ppg_rank=20, ros_rank=5, weekly=played)


def test_backup_qb_by_depth_chart_or_few_recent_starts():
    assert "backup_qb" in labels(pos="QB", depth=2)
    assert "backup_qb" in labels(pos="QB", depth=1, starts={2024: 5, 2025: 1})
    assert "backup_qb" not in labels(pos="QB", depth=1, starts={2024: 5, 2025: 8})
    assert "backup_qb" not in labels(pos="QB", depth=1, starts={2023: 17, 2024: 0, 2025: 10})  # IR year, then started
    assert "backup_qb" not in labels(pos="QB", depth=1, starts={})  # no start data: trust the depth chart
    # Sleeper's depth chart is unreliable for QBs (it has listed Lamar Jackson as QB2): starts win when known
    assert "backup_qb" not in labels(pos="QB", depth=2, starts={2024: 17, 2025: 13})
    assert "backup_qb" not in labels(pos="RB", depth=2)


def test_backup_qbs_are_not_injury_risks():
    bench_years = {2023: 4, 2024: 8, 2025: 6}
    assert "injury_risk" in labels(pos="QB", depth=1, games=bench_years, years_exp=8)
    out = labels(pos="QB", depth=1, games=bench_years, years_exp=8, starts={2023: 3, 2024: 5, 2025: 1})
    assert "backup_qb" in out and "injury_risk" not in out
