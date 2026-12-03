"""Player labels beyond "dart throw". Each label has one rule; the page shows the same rule as its definition."""
from __future__ import annotations

from statistics import mean

# Ages when a position usually scores the most.
AGE_CURVES = {"QB": (26, 33), "RB": (23, 26), "WR": (24, 28), "TE": (25, 29), "K": (25, 38)}

STUD = 6               # stud: top 6 at his position by both value and production
STUD_POSITIONS = {"QB", "RB", "WR", "TE"}
POTENTIAL = 12         # potential stud: young and valued in the position's top 12, not producing like a stud yet
YOUNG_YEARS = 1        # "young" = not past the first year of the position's peak (RB: under 24)
RELEVANT = 36          # rising / falling, buy low / sell high: only players in the position's top 36
TREND = 0.15           # rising / falling: 30-day value change of at least 15%
BREAKOUT_GAMES = 6     # games played before a breakout can count
BREAKOUT_RATIO = 1.50  # last 3 games at least 50% above his earlier average...
BREAKOUT_PTS = 6.0     # ...and at least 6 points per game higher...
ESTABLISHED = 12       # ...and not already a top-12 value at his position
OUTPERFORM_TOP = 24    # outperforming: top 24 at his position in points per game (underperforming:
OUTPERFORM_GAP = 6     # top 24 by projection), at least 6 spots better than the other rank,
OUTPERFORM_GAMES = 6   # over at least 6 games
BACKUP_STARTS = 8      # backup QB: fewer than 8 starts in each of his last 2 seasons (no past seasons: QB2+ now)
MARKET_GAP = 12        # buy low / sell high: production and value ranks at least 12 spots apart
MISSED_GAMES = 5       # injury risk: missed 5+ games...
MISSED_SEASONS = 2     # ...in at least 2 recent seasons,
MAJOR_MISS = 10        # or 10+ games in one season that wasn't his rookie year
SEASON_GAMES = 17

GameLog = list[tuple[int, float | None, float | None]]


def player_labels(*, pos: str, age: float | None, depth: int | None, trend_pct: float, weekly: GameLog,
                  prod_rank: int | None, value_rank: int | None, games: dict[int, int] | None,
                  years_exp: int | None, season: int, past_top: list[int] | None = None,
                  starters: int | None = None, ppg_rank: int | None = None, ros_rank: int | None = None,
                  starts: dict[int, int] | None = None) -> list[str]:
    """Labels in a fixed order. prod_rank is the position rank by production (ROS projection in season);
    past_top lists past seasons he finished top 6 at his position in points per game; starters is how
    many players at his position the league starts (every team's best lineup). ppg_rank and ros_rank are
    the position ranks by points per game so far and by rest-of-season projection (None out of season).
    starts maps past seasons to games he started, for seasons whose data reports starts."""
    first = season - (years_exp or 0)  # his rookie season
    career_starts = sorted((yr, gs) for yr, gs in (starts or {}).items() if yr >= first)
    # Starts decide when the data has them; Sleeper's QB depth chart is often wrong (Lamar Jackson as QB2),
    # so it's only the fallback, e.g. for rookies with no past season.
    if career_starts:
        backup_qb = pos == "QB" and max(gs for _, gs in career_starts[-2:]) < BACKUP_STARTS
    else:
        backup_qb = pos == "QB" and bool(depth and depth >= 2)
    out = []
    peak = AGE_CURVES.get(pos)
    young = peak is not None and age is not None and age < peak[0] + YOUNG_YEARS
    stud = pos in STUD_POSITIONS and bool(prod_rank and value_rank and prod_rank <= STUD and value_rank <= STUD)
    if stud:
        out.append("stud")
    elif pos in STUD_POSITIONS:
        if prod_rank and starters and prod_rank <= starters:
            out.append("starter")
        if young and value_rank and value_rank <= POTENTIAL and not (prod_rank and prod_rank <= STUD):
            out.append("potential_stud")
        if past_top:
            out.append("previous_stud")
    if value_rank and value_rank <= RELEVANT:
        if trend_pct >= TREND:
            out.append("rising")
        if trend_pct <= -TREND:
            out.append("falling")
    if peak and age is not None and age > peak[1] + 0.999:  # past the last peak year
        out.append("aging")
    played = [pts for _, pts, _ in weekly if pts is not None]
    if len(played) >= BREAKOUT_GAMES:
        before, last = mean(played[:-3]), mean(played[-3:])
        established = value_rank is not None and value_rank <= ESTABLISHED
        if last >= before * BREAKOUT_RATIO and last - before >= BREAKOUT_PTS and not established:
            out.append("breakout")
    if prod_rank and value_rank:
        if prod_rank <= RELEVANT and value_rank - prod_rank >= MARKET_GAP:
            out.append("buy_low")
        if value_rank <= RELEVANT and prod_rank - value_rank >= MARKET_GAP and not young:
            out.append("sell_high")
    if pos in STUD_POSITIONS and ppg_rank and ros_rank and len(played) >= OUTPERFORM_GAMES:
        if ppg_rank <= OUTPERFORM_TOP and ros_rank - ppg_rank >= OUTPERFORM_GAP:
            out.append("outperforming")
        if ros_rank <= OUTPERFORM_TOP and ppg_rank - ros_rank >= OUTPERFORM_GAP:
            out.append("underperforming")
    # kickers miss games by being cut, and backup QBs by sitting: neither is an injury signal
    if games and pos in STUD_POSITIONS and not backup_qb:
        missed = {yr: SEASON_GAMES - gp for yr, gp in games.items() if yr >= first}
        rough = sum(1 for m in missed.values() if m >= MISSED_GAMES)
        # rookies often sit as healthy backups, so a lost rookie year alone isn't an injury signal
        major = any(m >= MAJOR_MISS for yr, m in missed.items() if yr > first)
        if rough >= MISSED_SEASONS or major:
            out.append("injury_risk")
    if pos == "RB" and depth == 2:
        out.append("handcuff")
    if backup_qb:
        out.append("backup_qb")
    if years_exp == 0:
        out.append("rookie")
    return out
