"""Warren: free agents worth a roster spot (handcuffs, young WRs getting play, dart throws, kickers)."""

from __future__ import annotations

from typing import TYPE_CHECKING

from dynasty.categories import player_labels
from dynasty.league import SLEEPER, LeagueState, Player, _player

if TYPE_CHECKING:
    from dynasty.workspace import Workspace

TRENDING_URL = f"{SLEEPER}/players/nfl/trending/add?lookback_hours=24&limit=50"
POSITIONS = {"QB", "RB", "WR", "TE", "K"}
GONE_STATUSES = {"Inactive", "Retired"}


def free_agents(raw: dict[str, dict], state: LeagueState) -> dict[str, Player]:
    """Players on an NFL team, still active, at a fantasy position, and on no league roster (taxi and IR included)."""
    taken = {p for t in state.teams.values() for p in (*t.players, *t.taxi, *t.reserve)}
    return {
        pid: _player(pid, r) for pid, r in raw.items()
        if pid not in taken and r.get("position") in POSITIONS and r.get("team")
        and r.get("active", True) is not False and r.get("status") not in GONE_STATUSES
    }


def fa_labels(ws: Workspace, p: Player) -> list[str]:
    """The board's labels for a free agent: no league ranks, so only the rules that don't need them apply."""
    return player_labels(pos=p.pos, age=p.age, depth=p.depth, trend_pct=ws._trend_pct(p.id), weekly=[],
                         prod_rank=None, value_rank=None, games=ws.history.get(p.id), years_exp=p.years_exp,
                         season=ws.state.season)
