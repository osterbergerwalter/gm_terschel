"""Warren: free agents worth a roster spot (handcuffs, young WRs getting play, dart throws, kickers)."""

from __future__ import annotations

import copy
from typing import TYPE_CHECKING

from dynasty.categories import RELEVANT, player_labels
from dynasty.insights import warren_line
from dynasty.projections import PAST_MAX_AGE, PROJ_URL, SEASON_STATS_URL, STATS_URL, _rows
from dynasty.league import SLEEPER, LeagueState, Player, _player
from dynasty.playerstats import is_dart_throw, position_ranks
from dynasty.scoring import score
from dynasty.simulate import SeasonOver, remaining_weeks, simulate

if TYPE_CHECKING:
    from dynasty.workspace import Workspace

TRENDING_URL = f"{SLEEPER}/players/nfl/trending/add?lookback_hours=24&limit=50"
POSITIONS = {"QB", "RB", "WR", "TE", "K"}
GONE_STATUSES = {"Inactive", "Retired"}
LEAGUE_CUFFS = 10
# Takeover points = starter's touches a game x TAKEOVER_SHARE x the backup's points a touch, his record pulled
# toward FILL_IN_PER_TOUCH as if that were PRIOR_TOUCHES of his own. From 58 games in 2025-26 where a lead back
# sat: the busiest fill-in got ~100% of his touches (the work often splits, so 85%) at ~0.72 points a touch.
TAKEOVER_SHARE = 0.85
FILL_IN_PER_TOUCH = 0.72
PRIOR_TOUCHES = 100
HISTORY_SEASONS = 2  # past seasons of a backup's record, plus this one
YOUNG_WRS, DARTS, KICKERS = 10, 15, 5
WR_AGE_MAX = 25        # WR peak starts at 24; "young" runs one year past it, as the labels' rule does
WINDOW = 3             # recent weeks that show a new role
SNAP_SHARE_MIN = 0.50  # a real role: half the offense's snaps...
TARGETS_MIN = 4.0      # ...or 4 targets a game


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


def _touches(stats: dict) -> float:
    return stats.get("rush_att", 0) + stats.get("rec_tgt", 0)


def cuff_history(ws: Workspace, ids: set[str], stat_rows: dict[int, list[dict]]) -> dict[str, tuple[float, float]]:
    """(points in league scoring, touches) per player over this season's `stat_rows` and the last two seasons."""
    out = {pid: [0.0, 0.0] for pid in ids}
    seasons = [_rows(ws.client, SEASON_STATS_URL.format(season=ws.state.season - k), PAST_MAX_AGE)
               for k in range(1, HISTORY_SEASONS + 1)]
    for rows in [*seasons, *stat_rows.values()]:
        for r in rows:
            if r["player_id"] in out and (st := r["stats"] or {}).get("gp", 0) >= 1:
                out[r["player_id"]][0] += score(st, ws.state.scoring)
                out[r["player_id"]][1] += _touches(st)
    return {pid: (pts, t) for pid, (pts, t) in out.items()}


def takeover(ws: Workspace, cuff: str, starter: str, proj_rows: dict[int, list[dict]],
             history: dict[str, tuple[float, float]]) -> dict | None:
    """What `cuff` would score a week if `starter` went down: {"ppg", "touches", "per_touch"}, or None when the
    starter's workload is unknown. Volume is the starter's projected touches a game over the weeks ahead (last
    season's touches a game if nothing is projected)."""
    games = [t for rows in proj_rows.values() for r in rows if r["player_id"] == starter
             and (t := _touches(r["stats"] or {})) > 0]
    if not games:
        last = _rows(ws.client, SEASON_STATS_URL.format(season=ws.state.season - 1), PAST_MAX_AGE)
        st = next((r["stats"] or {} for r in last if r["player_id"] == starter), {})
        games = [_touches(st) / st["gp"]] if st.get("gp") and _touches(st) else []
    if not games:
        return None
    touches = sum(games) / len(games) * TAKEOVER_SHARE
    pts, his = history.get(cuff, (0.0, 0.0))
    per_touch = (pts + PRIOR_TOUCHES * FILL_IN_PER_TOUCH) / (his + PRIOR_TOUCHES)
    return {"ppg": touches * per_touch, "touches": touches, "per_touch": per_touch}


def handcuff_odds(ws: Workspace, starter: str, cuff: Player, scale: float) -> tuple[float, float] | None:
    """The owner's title odds if `starter` misses the rest of the season: without, then with `cuff` taking his
    projections times `scale` (takeover points / the starter's points). Both runs hold the same rosters and draws,
    so only the handcuff's points differ."""
    from dynasty.workspace import FINDER_SIMS

    if not ws.proj:
        return None
    after = copy.deepcopy(ws.state)
    after.players[cuff.id] = cuff
    after.teams[ws.my_team].players.append(cuff.id)
    without = {w: {**p, starter: 0.0, cuff.id: 0.0} for w, p in ws.proj.items()}
    with_ = {w: {**p, starter: 0.0, cuff.id: p.get(starter, 0.0) * scale} for w, p in ws.proj.items()}
    try:
        a = simulate(after, without, ws.sd, n=FINDER_SIMS)[ws.my_team].title
        b = simulate(after, with_, ws.sd, n=FINDER_SIMS)[ws.my_team].title
    except SeasonOver:
        return None
    return a, b


def handcuffs(ws: Workspace, fa: dict[str, Player], stat_rows: dict[int, list[dict]],
              proj_rows: dict[int, list[dict]]) -> dict[str, list[dict]]:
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
    cands = [c for c in fa.values() if c.pos == "RB" and c.depth == 2 and c.team in starters]
    history = cuff_history(ws, {c.id for c in cands}, stat_rows)
    for cuff in cands:
        sid = starters[cuff.team]
        owner = ws._owner(sid)
        is_mine = owner == ws.my_team and sid not in mine.taxi
        rank = ranks.get(sid)
        if not is_mine and not (rank and rank <= RELEVANT):
            continue
        t = takeover(ws, cuff.id, sid, proj_rows, history)
        ppg, starter_ppg = (t["ppg"] if t else None), pts.get(sid)
        odds = (handcuff_odds(ws, sid, cuff, ppg / starter_ppg)
                if is_mine and sid in lineup and ppg and starter_ppg else None)
        sname = players[sid].name
        who = "yours" if is_mine else ws.state.teams[owner].name
        reason = f"Backs up {sname} ({who}" + (f", RB{rank})." if rank else ").")
        if ppg:
            reason += (f" If he takes over: ~{ppg:.1f} pts a week ({t['touches']:.0f} touches at "
                       f"{t['per_touch']:.2f} a touch)")
            reason += (f"; if {sname} misses the rest of the season your title odds go "
                       f"{odds[0]:.0%} \u2192 {odds[1]:.0%}." if odds else ".")
        row = {"id": cuff.id, "name": cuff.name, "pos": cuff.pos, "nfl_team": cuff.team, "age": cuff.age,
               "starter_id": sid, "starter_name": sname, "starter_owner": who, "starter_rank": rank,
               "takeover_ppg": ppg, "odds": {"without": odds[0], "with": odds[1]} if odds else None,
               "labels": fa_labels(ws, cuff), "reason": reason}
        (yours if is_mine else league).append(row)
    key = lambda r: -(r["takeover_ppg"] if r["takeover_ppg"] is not None else -1)
    return {"yours": sorted(yours, key=key), "league": sorted(league, key=key)[:LEAGUE_CUFFS]}


def _ordinal(n: int) -> str:
    suffix = "th" if 10 <= n % 100 <= 20 else {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")
    return f"{n}{suffix}"


def _month_change(value: float, trend30: float) -> str:
    """Value change against 30 days ago (not against today's value, which overstates drops for cheap players)."""
    if not trend30:
        return ""
    before = value - trend30
    if before <= 0:
        return "new to the market this month"
    change = trend30 / before
    return f"{'up' if change > 0 else 'down'} {abs(change):.0%} this month"


def _base(ws: Workspace, p: Player) -> dict:
    return {"id": p.id, "name": p.name, "pos": p.pos, "nfl_team": p.team, "age": p.age, "labels": fa_labels(ws, p)}


def young_wrs(ws: Workspace, fa: dict[str, Player], stat_rows: dict[int, list[dict]]) -> list[dict]:
    """Free-agent WRs 25 or younger with a real role over his team's last 3 games in `stat_rows` (byes skipped;
    games he missed count 0)."""
    weeks = sorted(stat_rows)
    by_week = {w: {r["player_id"]: r["stats"] or {} for r in stat_rows[w]} for w in weeks}
    played_by_team: dict[str, list[int]] = {}
    for w in weeks:
        for t in {r.get("team") for r in stat_rows[w] if (r["stats"] or {}).get("gp", 0) >= 1}:
            if t:
                played_by_team.setdefault(t, []).append(w)

    def usage(pid: str, ws_: list[int]) -> tuple[int, float, float]:
        played = shares = tgts = 0.0
        for w in ws_:
            st = by_week[w].get(pid, {})
            if st.get("gp", 0) >= 1:
                played += 1
                shares += st.get("off_snp", 0) / st["tm_off_snp"] if st.get("tm_off_snp") else 0.0
                tgts += st.get("rec_tgt", 0)
        return int(played), shares / len(ws_), tgts / len(ws_)

    rows = []
    for p in fa.values():
        team_weeks = played_by_team.get(p.team, [])
        recent, before = team_weeks[-WINDOW:], team_weeks[:-WINDOW]
        if p.pos != "WR" or p.age is None or p.age > WR_AGE_MAX or not recent:
            continue
        gp, share, tgt = usage(p.id, recent)
        if gp < 1 or (share < SNAP_SHARE_MIN and tgt < TARGETS_MIN):
            continue
        prev = usage(p.id, before)[1] if before else None
        snaps = f"Snaps {prev:.0%} \u2192 {share:.0%}" if prev is not None else f"Snaps {share:.0%}"
        rows.append(_base(ws, p) | {
            "snap_share": share, "snap_share_before": prev, "targets_pg": tgt,
            "reason": f"{snaps} over his team's last {len(recent)} games, {tgt:.1f} targets a game"})
    rows.sort(key=lambda r: (-r["targets_pg"], -r["snap_share"]))
    return rows[:YOUNG_WRS]


def darts(ws: Workspace, fa: dict[str, Player], trending: dict[str, int] | None,
          exclude: set[str] = frozenset()) -> list[dict]:
    """Free agents passing the board's dart-throw rule; Sleeper's trending adds first."""
    rows = []
    for p in fa.values():
        if p.id in exclude or p.pos == "K" or not is_dart_throw(p.id, ws.state, ws.values, ws.pct, player=p):
            continue
        h, w = ws.pct.get(p.id, (None, None))
        adds = (trending or {}).get(p.id, 0)
        value, trend = ws.values.get(p.id, 0.0), ws._trend_pct(p.id)
        size = (f"{_ordinal(round(h))} percentile height" if (h or 0) >= (w or 0)
                else f"{_ordinal(round(w))} percentile weight")
        parts = [f"{p.age:.0f}, {size} for {'an' if p.pos == 'RB' else 'a'} {p.pos}"]
        if value:
            change = _month_change(value, ws.market.get(p.id, {}).get("trend30", 0.0))
            parts.append(f"value {value:,.0f}" + (f" ({change})" if change else ""))
        if adds:
            parts.append(f"added in {adds:,} leagues today")
        rows.append(_base(ws, p) | {"value": value, "trend_pct": trend, "height_pct": h, "weight_pct": w,
                                    "trending_adds": adds, "reason": "; ".join(parts) + "."})
    rows.sort(key=lambda r: (-r["trending_adds"], -r["value"], -max(r["height_pct"] or 0, r["weight_pct"] or 0)))
    return rows[:DARTS]


def kickers(ws: Workspace, fa: dict[str, Player], proj_rows: dict[int, list[dict]]) -> list[dict]:
    """Free-agent kickers by projected points a week over `proj_rows` (its playoff weeks if any), against the
    owner's best kicker on the same rows."""
    if not proj_rows:
        return []
    playoff = [w for w in sorted(proj_rows) if w >= ws.state.playoff_start]
    weeks, basis = (playoff, "playoffs") if playoff else (sorted(proj_rows), "rest of season")
    pts = {w: {r["player_id"]: score(r["stats"] or {}, ws.state.scoring) for r in proj_rows[w]} for w in weeks}

    def ppg(pid: str) -> float | None:
        games = [pts[w].get(pid, 0.0) for w in weeks if pts[w].get(pid, 0.0) > 0]
        return sum(games) / len(games) if games else None

    mine = [(v, ws.state.players[pid].name) for pid in ws.state.teams[ws.my_team].players
            if pid in ws.state.players and ws.state.players[pid].pos == "K" and (v := ppg(pid)) is not None]
    best_mine = max(mine) if mine else None
    rows = []
    for p in fa.values():
        if p.pos != "K" or (v := ppg(p.id)) is None:
            continue
        when = "in the playoffs" if basis == "playoffs" else "the rest of the season"
        reason = f"{v:.1f} pts a week {when}"
        diff = v - best_mine[0] if best_mine else None
        if best_mine:
            reason += f", {diff:+.1f} over {best_mine[1]}"
        rows.append(_base(ws, p) | {"ppg": v, "basis": basis, "vs_mine": diff, "reason": reason + "."})
    rows.sort(key=lambda r: -r["ppg"])
    return rows[:KICKERS]


def suggested_drop(ws: Workspace) -> tuple[int, dict | None]:
    """(open roster spots, the drop to make room or None). The drop is the owner's lowest-value player outside
    his best lineup, taxi and IR; ties go to the oldest."""
    from dynasty.workspace import starter_points

    team = ws.state.teams[ws.my_team]
    active = [p for p in team.players if p not in team.taxi and p not in team.reserve]
    spots = max(0, ws.state.roster_size - len(active))
    if spots:
        return spots, None
    lineup = set(starter_points(ws.state, ws.my_team, ws._rank_pts())[1])
    bench = [p for p in active if p not in lineup and p in ws.state.players]
    if not bench:
        return 0, None
    pid = min(bench, key=lambda p: (ws.values.get(p, 0.0), -(ws.state.players[p].age or 0)))
    p, v = ws.state.players[pid], ws.values.get(pid, 0.0)
    return 0, {"id": pid, "name": p.name, "pos": p.pos, "value": v,
               "reason": f"Lowest value on your bench ({v:,.0f})"}


def upcoming_weeks(ws: Workspace) -> list[int]:
    """Weeks not yet scored: the rest of the regular season and the fantasy playoffs."""
    return [w for w in remaining_weeks(ws.state) if w > ws.state.last_scored_week]


def build(ws: Workspace) -> dict:
    """Everything the Warren tab shows. Network data that fails becomes a note, not an error."""
    client, state, notes = ws.client, ws.state, []
    fa = free_agents(client.get_json(f"{SLEEPER}/players/nfl", max_age_s=86400), state)
    ws.free_agent_players = fa
    try:
        trending = {r["player_id"]: int(r.get("count") or 0)
                    for r in client.get_json(TRENDING_URL, max_age_s=3600)}
    except Exception:  # any failure here only costs the trending order
        trending = None
        notes.append("Couldn't reach Sleeper's trending list, so dart throws aren't ordered by adds.")
    scored = list(range(1, state.last_scored_week + 1))
    if scored:
        stat_rows = {w: _rows(client, STATS_URL.format(season=state.season, week=w), PAST_MAX_AGE) for w in scored}
        wrs = young_wrs(ws, fa, stat_rows)
    else:
        stat_rows, wrs = {}, []
        notes.append("Young WRs show up once games are played.")
    try:
        proj_rows = {w: _rows(client, PROJ_URL.format(season=state.season, week=w)) for w in upcoming_weeks(ws)}
    except Exception:  # without projections, kickers go empty and takeover volume falls back to last season
        proj_rows = {}
    cuffs = handcuffs(ws, fa, stat_rows, proj_rows)
    shown = {r["id"] for r in cuffs["yours"] + cuffs["league"] + wrs}
    dart_rows = darts(ws, fa, trending, exclude=shown)
    ks = kickers(ws, fa, proj_rows)
    if not ks and not any(proj_rows.values()):
        proj_rows = {}
        notes.append("No kicker projections for the weeks ahead.")
    empty = {"handcuffs": not (cuffs["yours"] or cuffs["league"]), "young WRs getting play": not wrs and scored,
             "dart throws": not dart_rows, "kickers": not ks and bool(proj_rows)}
    notes += [f"No free-agent {name} worth a spot right now." for name, is_empty in empty.items() if is_empty]
    if cuffs["league"] and not cuffs["yours"]:
        notes.insert(0, "None of your running backs has a backup on the waiver wire.")
    spots, drop = suggested_drop(ws)
    ids = sorted(shown | {r["id"] for r in dart_rows + ks})
    return {"handcuffs": cuffs, "young_wrs": wrs, "darts": dart_rows, "kickers": ks, "drop": drop,
            "open_spots": spots, "quip": warren_line("|".join(ids)), "notes": notes}
