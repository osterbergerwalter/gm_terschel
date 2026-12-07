"""Monte Carlo of the rest of the regular season and the playoff bracket."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from dynasty.league import LeagueState
from dynasty.lineup import optimal_lineup
from dynasty.playoffs import Lottery, nonplayoff_slot_odds, order_nonplayoff, order_playoff, seed_playoffs

N_PLAYOFF_WEEKS = 3
DEFAULT_SD = 6.0


class SeasonOver(Exception):
    """No simulatable weeks remain (season finished or playoffs under way)."""


@dataclass(frozen=True)
class Odds:
    playoffs: float
    title: float
    proj_ppw: float
    draft_slots: tuple[float, ...] = ()  # P(next rookie draft slot 1..n), linear draft


def in_season(state: LeagueState) -> bool:
    """True while the regular season or the first playoff week is still ahead."""
    return state.current_week <= state.playoff_start and state.last_scored_week < state.playoff_start


def remaining_weeks(state: LeagueState) -> list[int]:
    reg = sorted(w for w in state.schedule if w > state.last_scored_week)
    return reg + list(range(state.playoff_start, state.playoff_start + N_PLAYOFF_WEEKS))


def _starters(state: LeagueState, rid: int, week_proj: dict[str, float]) -> list[str]:
    team = state.teams[rid]
    cands = [
        (pid, state.players[pid].pos, week_proj.get(pid, 0.0))
        for pid in team.players
        if pid not in team.taxi and pid in state.players
    ]
    return [pid for pid in optimal_lineup(cands, state.slots) if pid is not None]


def simulate(state: LeagueState, proj: dict[int, dict[str, float]], sd: dict[str, float],
             n: int = 10_000, seed: int = 2026, nonplayoff_rule: str = "record",
             lottery: Lottery | None = None) -> dict[int, Odds]:
    """Odds per roster_id.

    Random draws are keyed by (seed, week, player id) over the union of players in
    `proj`, so running a traded copy of the league with the same `proj` reuses the
    exact same draws for every player (common random numbers).

    v1 handles the regular season and a not-yet-started bracket; once the playoffs
    are under way it raises SeasonOver.
    """
    if not in_season(state):
        raise SeasonOver(f"week {state.current_week}: playoffs under way or season over")
    weeks = remaining_weeks(state)
    reg_weeks = [w for w in weeks if w < state.playoff_start]
    po_weeks = [w for w in weeks if w >= state.playoff_start]
    missing = [w for w in weeks if w not in proj]
    if missing:
        raise SeasonOver(f"no projections for weeks {missing}")

    rids = sorted(state.teams)
    col = {rid: i for i, rid in enumerate(rids)}
    universe = sorted({pid for w in weeks for pid in proj[w]})
    idx = {pid: i for i, pid in enumerate(universe)}
    pos_sd = np.array(
        [sd.get(state.players[p].pos, DEFAULT_SD) if p in state.players else DEFAULT_SD for p in universe],
        dtype=np.float32,
    )

    scores: dict[int, np.ndarray] = {}  # week -> (n, teams)
    proj_total = np.zeros(len(rids))
    for w in weeks:
        mean = np.array([proj[w].get(p, 0.0) for p in universe], dtype=np.float32)
        z = np.random.default_rng([seed, w]).standard_normal((n, len(universe)), dtype=np.float32)
        pts = np.maximum(0.0, mean + np.where(mean > 0, pos_sd, 0.0) * z)
        week_scores = np.zeros((n, len(rids)), dtype=np.float32)
        for rid in rids:
            starters = [idx[p] for p in _starters(state, rid, proj[w]) if p in idx]
            week_scores[:, col[rid]] = pts[:, starters].sum(axis=1)
            proj_total[col[rid]] += mean[starters].sum()
        scores[w] = week_scores

    wins = np.tile(np.array([state.teams[r].wins for r in rids], dtype=np.float64), (n, 1))
    pf = np.tile(np.array([state.teams[r].pf for r in rids], dtype=np.float64), (n, 1))
    for w in reg_weeks:
        s = scores[w]
        pf += s
        for a, b in state.schedule[w]:
            ia, ib = col[a], col[b]
            wins[:, ia] += (s[:, ia] > s[:, ib]) + 0.5 * (s[:, ia] == s[:, ib])
            wins[:, ib] += (s[:, ib] > s[:, ia]) + 0.5 * (s[:, ia] == s[:, ib])

    division = {r: state.teams[r].division for r in rids}
    made = np.zeros(len(rids))
    titles = np.zeros(len(rids))
    slots = np.zeros((len(rids), len(rids)))  # [team col, slot - 1]
    w1, w2, w3 = (scores[w] for w in po_weeks)
    for i in range(n):
        seeds = seed_playoffs(dict(zip(rids, wins[i])), dict(zip(rids, pf[i])), division)
        c = [col[r] for r in seeds]
        made[c] += 1

        def play(hi, lo, s):  # hi = better seed, wins ties
            return hi if s[i, hi] >= s[i, lo] else lo

        r1a = play(c[3], c[4], w1)
        r1b = play(c[2], c[5], w1)
        f1 = play(c[0], r1a, w2)
        f2 = play(c[1], r1b, w2)
        top, other = (f1, f2) if c.index(f1) < c.index(f2) else (f2, f1)
        champ = play(top, other, w3)
        titles[champ] += 1

        # Draft slots: non-playoff teams first, then playoff teams by the round they went out in. The bracket
        # above is a 6-team one, so other playoff sizes get no slots (picks fall back to standings tiers).
        if state.playoff_teams != 6:
            continue
        out_round = {rids[x]: 1 for x in (c[3], c[4], c[2], c[5]) if x not in (r1a, r1b)}
        out_round |= {rids[x]: 2 for x in (c[0], r1a, c[1], r1b) if x not in (f1, f2)}
        out_round[rids[other if champ == top else top]] = 3
        rest = [r for r in rids if r not in seeds]
        worst_first = order_nonplayoff(rest, dict(zip(rids, wins[i])), dict(zip(rids, pf[i])), nonplayoff_rule)
        for r, row in nonplayoff_slot_odds(worst_first, lottery).items():
            slots[col[r], :len(row)] += row
        for k, r in enumerate(order_playoff(seeds, out_round, rids[champ])):
            slots[col[r], len(rest) + k] += 1

    return {
        r: Odds(playoffs=made[col[r]] / n, title=titles[col[r]] / n, proj_ppw=proj_total[col[r]] / len(weeks),
                draft_slots=tuple(float(x) for x in slots[col[r]] / n) if state.playoff_teams == 6 else ())
        for r in rids
    }
