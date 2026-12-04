"""Warren: free agents worth a roster spot (handcuffs, young WRs getting play, dart throws, kickers)."""

from __future__ import annotations

import copy
from typing import TYPE_CHECKING

from dynasty.categories import RELEVANT, player_labels
from dynasty.league import SLEEPER, LeagueState, Player, _player
from dynasty.playerstats import position_ranks
from dynasty.simulate import SeasonOver, simulate

if TYPE_CHECKING:
    from dynasty.workspace import Workspace

TRENDING_URL = f"{SLEEPER}/players/nfl/trending/add?lookback_hours=24&limit=50"
POSITIONS = {"QB", "RB", "WR", "TE", "K"}
GONE_STATUSES = {"Inactive", "Retired"}
LEAGUE_CUFFS = 10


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


def rb_ranks(ws: Workspace) -> dict[str, int]:
    """Rostered RBs ranked by points per game (rest-of-season projection in season, last season's otherwise)."""
    pts = ws._rank_pts()
    return position_ranks({pid: pts.get(pid) for pid, p in ws.state.players.items() if p.pos == "RB"}, ws.state)


def handcuff_odds(ws: Workspace, starter: str, cuff: Player) -> tuple[float, float] | None:
    """The owner's title odds if `starter` misses the rest of the season: without, then with `cuff` taking his
    projections. Both runs hold the same rosters and draws, so only the handcuff's points differ."""
    from dynasty.workspace import FINDER_SIMS

    if not ws.proj:
        return None
    after = copy.deepcopy(ws.state)
    after.players[cuff.id] = cuff
    after.teams[ws.my_team].players.append(cuff.id)
    without = {w: {**p, starter: 0.0, cuff.id: 0.0} for w, p in ws.proj.items()}
    with_ = {w: {**p, starter: 0.0, cuff.id: p.get(starter, 0.0)} for w, p in ws.proj.items()}
    try:
        a = simulate(after, without, ws.sd, n=FINDER_SIMS)[ws.my_team].title
        b = simulate(after, with_, ws.sd, n=FINDER_SIMS)[ws.my_team].title
    except SeasonOver:
        return None
    return a, b


def handcuffs(ws: Workspace, fa: dict[str, Player]) -> dict[str, list[dict]]:
    """Free-agent RB2s behind a rostered RB1: behind the owner's backs first, then other teams' top-36 backs."""
    from dynasty.workspace import starter_points

    players, ranks, pts = ws.state.players, rb_ranks(ws), ws._rank_pts()
    starters = {}  # NFL team -> rostered depth-1 RB
    for pid, p in players.items():
        if p.pos == "RB" and p.depth == 1 and p.team and ws._owner(pid) is not None:
            starters.setdefault(p.team, pid)
    lineup = set(starter_points(ws.state, ws.my_team, pts)[1])
    mine = ws.state.teams[ws.my_team]
    yours, league = [], []
    for cuff in fa.values():
        if cuff.pos != "RB" or cuff.depth != 2 or cuff.team not in starters:
            continue
        sid = starters[cuff.team]
        owner = ws._owner(sid)
        is_mine = owner == ws.my_team and sid not in mine.taxi
        rank = ranks.get(sid)
        if not is_mine and not (rank and rank <= RELEVANT):
            continue
        ppg = pts.get(sid)
        odds = handcuff_odds(ws, sid, cuff) if is_mine and sid in lineup else None
        sname = players[sid].name
        who = "yours" if is_mine else ws.state.teams[owner].name
        reason = f"Backs up {sname} ({who}" + (f", RB{rank})." if rank else ").")
        if ppg:
            reason += f" If he takes over: ~{ppg:.1f} pts a week"
            reason += (f"; if {sname} misses the rest of the season your title odds go "
                       f"{odds[0]:.0%} \u2192 {odds[1]:.0%}." if odds else ".")
        row = {"id": cuff.id, "name": cuff.name, "pos": cuff.pos, "nfl_team": cuff.team, "age": cuff.age,
               "starter_id": sid, "starter_name": sname, "starter_owner": who, "starter_rank": rank,
               "takeover_ppg": ppg, "odds": {"without": odds[0], "with": odds[1]} if odds else None,
               "labels": fa_labels(ws, cuff), "reason": reason}
        (yours if is_mine else league).append(row)
    key = lambda r: -(r["takeover_ppg"] if r["takeover_ppg"] is not None else -1)
    return {"yours": sorted(yours, key=key), "league": sorted(league, key=key)[:LEAGUE_CUFFS]}
