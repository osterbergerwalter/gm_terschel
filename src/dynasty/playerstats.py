"""Season-to-date player stats, positional ranks, size percentiles, games-played history."""

from __future__ import annotations

from dataclasses import dataclass

from dynasty.client import Client
from dynasty.league import LeagueState
from dynasty.projections import PAST_MAX_AGE, PROJ_URL, STATS_URL, _rows
from dynasty.scoring import score


@dataclass(frozen=True)
class SeasonStats:
    gp: int
    ppg: float | None
    snap_share: float | None
    carries_pg: float | None
    targets_pg: float | None
    weekly: list[tuple[int, float | None, float | None]]


def _per_game(total: float, gp: int) -> float | None:
    return total / gp if gp else None


def season_stats(state: LeagueState, client: Client, weeks: list[int]) -> dict[str, SeasonStats]:
    rostered = {p for t in state.teams.values() for p in t.players}
    acc = {pid: {"gp": 0, "pts": 0.0, "snp": 0.0, "tm": 0.0, "car": 0.0, "tgt": 0.0, "weekly": []} for pid in rostered}
    for week in weeks:
        stats = {r["player_id"]: r["stats"] or {} for r in _rows(client, STATS_URL.format(season=state.season, week=week), PAST_MAX_AGE)}
        proj = {r["player_id"]: score(r["stats"] or {}, state.scoring)
                for r in _rows(client, PROJ_URL.format(season=state.season, week=week), PAST_MAX_AGE)}
        for pid in rostered:
            a = acc[pid]
            st = stats.get(pid, {})
            played = st.get("gp", 0) >= 1
            pts = score(st, state.scoring) if played else None
            if played:
                a["gp"] += 1
                a["pts"] += pts
                a["snp"] += st.get("off_snp", 0)
                a["tm"] += st.get("tm_off_snp", 0)
                a["car"] += st.get("rush_att", 0)
                a["tgt"] += st.get("rec_tgt", 0)
            a["weekly"].append((week, pts, proj.get(pid)))
    return {
        pid: SeasonStats(
            gp=a["gp"],
            ppg=_per_game(a["pts"], a["gp"]),
            snap_share=a["snp"] / a["tm"] if a["gp"] and a["tm"] else None,
            carries_pg=_per_game(a["car"], a["gp"]),
            targets_pg=_per_game(a["tgt"], a["gp"]),
            weekly=a["weekly"],
        )
        for pid, a in acc.items()
    }


def position_ranks(values: dict[str, float | None], state: LeagueState) -> dict[str, int]:
    """1 = best within position; players with None are left out."""
    by_pos: dict[str, list[tuple[float, str]]] = {}
    for pid, v in values.items():
        if v is None or pid not in state.players:
            continue
        by_pos.setdefault(state.players[pid].pos, []).append((v, pid))
    ranks = {}
    for items in by_pos.values():
        for i, (_, pid) in enumerate(sorted(items, key=lambda x: -x[0]), 1):
            ranks[pid] = i
    return ranks
