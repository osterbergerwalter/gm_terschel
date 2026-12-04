"""Season-to-date player stats, positional ranks, size percentiles, games-played history."""

from __future__ import annotations

from dataclasses import dataclass

from dynasty.client import Client
from dynasty.league import LeagueState, Player
from dynasty.projections import PAST_MAX_AGE, PROJ_URL, SEASON_STATS_URL, STATS_URL, _rows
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


def season_stats(state: LeagueState, client: Client, weeks: list[int],
                 pids: set[str] | None = None) -> dict[str, SeasonStats]:
    """Per-player season totals for `pids` (default: every rostered player)."""
    rostered = pids if pids is not None else {p for t in state.teams.values() for p in t.players}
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


def _pct(values: list[int], x: int) -> float:
    below = sum(v < x for v in values)
    equal = sum(v == x for v in values)
    return 100.0 * (below + 0.5 * equal) / len(values)


USAGE_KEYS = ("snap_share", "carries_pg", "targets_pg")
USAGE_POSITIONS = {"QB", "RB", "WR", "TE"}  # kickers have no carries or targets


def usage_percentiles(stats: dict[str, SeasonStats], state: LeagueState,
                      min_gp: int = 3) -> dict[str, dict[str, float | None]]:
    """Percentile (0–100) of snap share, carries/g and targets/g within position,
    among players with at least `min_gp` games; others get None."""
    pools: dict[tuple[str, str], list[float]] = {}
    for pid, st in stats.items():
        if st.gp >= min_gp and pid in state.players and state.players[pid].pos in USAGE_POSITIONS:
            for k in USAGE_KEYS:
                if getattr(st, k) is not None:
                    pools.setdefault((state.players[pid].pos, k), []).append(getattr(st, k))
    out = {}
    for pid, st in stats.items():
        row = dict.fromkeys(USAGE_KEYS)
        if st.gp >= min_gp and pid in state.players and state.players[pid].pos in USAGE_POSITIONS:
            for k in USAGE_KEYS:
                x = getattr(st, k)
                if x is not None:
                    row[k] = _pct(pools[(state.players[pid].pos, k)], x)
        out[pid] = row
    return out


def physical_percentiles(raw_players: dict[str, dict]) -> dict[str, tuple[float | None, float | None]]:
    """(height pct, weight pct) within position among active players; None when unknown."""
    from dynasty.league import _int

    by_pos: dict[str, dict[str, list[int]]] = {}
    for r in raw_players.values():
        if not r.get("active", True) or not r.get("position"):
            continue
        d = by_pos.setdefault(r["position"], {"h": [], "w": []})
        if (h := _int(r.get("height"))) is not None:
            d["h"].append(h)
        if (w := _int(r.get("weight"))) is not None:
            d["w"].append(w)
    out = {}
    for pid, r in raw_players.items():
        d = by_pos.get(r.get("position"), {"h": [], "w": []})
        h, w = _int(r.get("height")), _int(r.get("weight"))
        out[pid] = (_pct(d["h"], h) if h is not None and d["h"] else None,
                    _pct(d["w"], w) if w is not None and d["w"] else None)
    return out


def games_played(client: Client, seasons: list[int]) -> dict[str, dict[int, int]]:
    out: dict[str, dict[int, int]] = {}
    for season in seasons:
        for r in _rows(client, SEASON_STATS_URL.format(season=season), PAST_MAX_AGE):
            out.setdefault(r["player_id"], {})[season] = int((r["stats"] or {}).get("gp", 0) or 0)
    return out


def games_started(client: Client, seasons: list[int]) -> dict[int, dict[str, int]]:
    """Season -> player -> games started, for seasons whose rows report starts at all.
    A player missing from a season that reports starts started none."""
    out: dict[int, dict[str, int]] = {}
    for season in seasons:
        rows = _rows(client, SEASON_STATS_URL.format(season=season), PAST_MAX_AGE)
        if any("gs" in (r["stats"] or {}) for r in rows):
            out[season] = {r["player_id"]: int((r["stats"] or {}).get("gs", 0) or 0) for r in rows}
    return out


def past_top_finishes(client: Client, seasons: list[int], state: LeagueState,
                      top: int = 6, min_gp: int = 8) -> dict[str, list[int]]:
    """Seasons each player finished in his position's top `top` by points per game (league scoring),
    among players with at least `min_gp` games. Positions come from today's player list."""
    out: dict[str, list[int]] = {}
    for season in seasons:
        by_pos: dict[str, list[tuple[float, str]]] = {}
        for r in _rows(client, SEASON_STATS_URL.format(season=season), PAST_MAX_AGE):
            st, p = r["stats"] or {}, state.players.get(r["player_id"])
            gp = int(st.get("gp", 0) or 0)
            pts = score(st, state.scoring) if p is not None and gp >= min_gp else 0.0
            if pts > 0:  # rows with no scoring stats can't rank anyone
                by_pos.setdefault(p.pos, []).append((pts / gp, p.id))
        for items in by_pos.values():
            for _, pid in sorted(items, reverse=True)[:top]:
                out.setdefault(pid, []).append(season)
    return out


def is_dart_throw(pid: str, state: LeagueState, values: dict[str, float],
                  pct: dict[str, tuple[float | None, float | None]], age_max: float = 24,
                  player: Player | None = None) -> bool:
    """`player` judges someone not on a roster (a free agent) against the rostered players at his position."""
    p = player or state.players.get(pid)
    if p is None or p.age is None or p.age > age_max:
        return False
    peers = sorted(values[q.id] for q in state.players.values() if q.pos == p.pos and q.id in values)
    if not peers:
        return False
    median = peers[(len(peers) - 1) // 2] if len(peers) % 2 else (peers[len(peers) // 2 - 1] + peers[len(peers) // 2]) / 2
    if values.get(pid, 0.0) > median:
        return False
    h, w = pct.get(pid, (None, None))
    return (h is not None and h >= 60) or (w is not None and w >= 60)
