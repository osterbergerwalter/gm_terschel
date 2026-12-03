"""NFL schedule, bye weeks and strength of schedule, from Sleeper projection/stat rows."""

from __future__ import annotations

from dynasty.league import LeagueState
from dynasty.scoring import score


def nfl_schedule(rows_by_week: dict[int, list[dict]]) -> dict[str, dict[int, str | None]]:
    """team -> week -> opponent; None marks a bye (team seen in the season but not that week)."""
    sched: dict[str, dict[int, str | None]] = {}
    for week, rows in rows_by_week.items():
        for r in rows:
            if r.get("team") and r.get("opponent"):
                sched.setdefault(r["team"], {})[week] = r["opponent"]
    for team in sched:
        for week in rows_by_week:
            sched[team].setdefault(week, None)
    return sched


def bye_weeks(schedule: dict[str, dict[int, str | None]]) -> dict[str, list[int]]:
    return {team: sorted(w for w, opp in weeks.items() if opp is None) for team, weeks in schedule.items()}


def points_allowed(stat_rows_by_week: dict[int, list[dict]], state: LeagueState) -> dict[tuple[str, str], float]:
    """(defense, position) -> fantasy points per game allowed to that position."""
    totals: dict[tuple[str, str], float] = {}
    games: dict[tuple[str, str], set[int]] = {}
    for week, rows in stat_rows_by_week.items():
        for r in rows:
            st = r.get("stats") or {}
            pos = (r.get("player") or {}).get("position")
            if not r.get("opponent") or not pos or st.get("gp", 0) < 1:
                continue
            key = (r["opponent"], pos)
            totals[key] = totals.get(key, 0.0) + score(st, state.scoring)
            games.setdefault(key, set()).add(week)
    return {k: totals[k] / len(games[k]) for k in totals}


def _schedule_avg(team: str, pos: str, weeks: list[int], schedule, allowed) -> float | None:
    opps = [schedule.get(team, {}).get(w) for w in weeks]
    vals = [allowed[(o, pos)] for o in opps if o and (o, pos) in allowed]
    return sum(vals) / len(vals) if vals else None


def sos_rank(team: str, pos: str, weeks: list[int], schedule, allowed) -> int | None:
    """1 = hardest: rank of this team's schedule (avg points its opponents allow to the
    position over `weeks`) among every NFL team's schedule over the same weeks."""
    mine = _schedule_avg(team, pos, weeks, schedule, allowed)
    if mine is None:
        return None
    others = (_schedule_avg(t, pos, weeks, schedule, allowed) for t in schedule if t != team)
    return 1 + sum(a < mine for a in others if a is not None)
