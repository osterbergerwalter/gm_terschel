"""Made-up free agents layered on the anonymized league fixtures, for Warren's tests."""

from __future__ import annotations

import copy

from dynasty import league as lg
from dynasty import projections as pj

TRENDING_URL = f"{lg.SLEEPER}/players/nfl/trending/add?lookback_hours=24&limit=50"
MCMANUS = "1433"  # the owner's kicker in the fixtures


def _raw(pid, name, pos, team, age, depth, height="72", weight="200", years_exp=2, active=True):
    first, last = name.split(" ", 1)
    return {"player_id": pid, "full_name": name, "first_name": first, "last_name": last, "position": pos,
            "fantasy_positions": [pos], "team": team, "age": age, "birth_date": None, "height": height,
            "weight": weight, "years_exp": years_exp, "depth_chart_order": depth, "active": active,
            "status": "Active" if active else "Inactive", "injury_status": None}


FREE_AGENTS = [
    _raw("90001", "Cuff Mine", "RB", "TEN", 23, 2),       # behind Tony Pollard (the owner's starter)
    _raw("90002", "Cuff League", "RB", "ATL", 24, 2),     # behind Bijan Robinson (team 11)
    _raw("90003", "Cuff Nowhere", "RB", None, 23, 2),     # no NFL team: excluded
    _raw("90004", "Young Wideout", "WR", "NYG", 23, 3),
    _raw("90005", "Old Wideout", "WR", "NYG", 29, 4),
    _raw("90006", "Big Dart", "TE", "MIA", 22, 2, height="78", weight="262"),
    _raw("90007", "Free Kicker", "K", "BUF", 28, 1),
    _raw("90008", "Gone Guy", "RB", "KC", 25, 2, active=False),  # inactive: excluded
]

WR_WEEK = {"gp": 1.0, "off_snp": 45.0, "tm_off_snp": 65.0, "rec_tgt": 6.0, "rec": 4.0, "rec_yd": 50.0}


def _row(pid, week, team, pos, stats):
    return {"player_id": pid, "week": week, "team": team, "opponent": None, "player": {"position": pos}, "stats": stats}


def warren_routes(routes: dict) -> dict:
    out = dict(routes)
    players = copy.deepcopy(routes[f"{lg.SLEEPER}/players/nfl"])
    for r in FREE_AGENTS:
        players[r["player_id"]] = r
    out[f"{lg.SLEEPER}/players/nfl"] = players
    for w in (10, 11, 12):
        url = pj.STATS_URL.format(season=2026, week=w)
        out[url] = list(routes[url]) + [_row("90004", w, "NYG", "WR", dict(WR_WEEK)),
                                        _row("90005", w, "NYG", "WR", dict(WR_WEEK))]
    for w in range(13, 18):
        url = pj.PROJ_URL.format(season=2026, week=w)
        mine = next((r for r in routes[url] if r["player_id"] == MCMANUS), None)
        rows = list(routes[url])
        if mine:
            stats = {k: v * 1.2 if k != "gp" else v for k, v in (mine["stats"] or {}).items()}
            rows.append(_row("90007", w, "BUF", "K", stats))
        out[url] = rows
    # Cuff League has a backup's history: 100 touches for 50 points last season.
    url = pj.SEASON_STATS_URL.format(season=2025)
    pollard_2025 = {"player_id": "5967", "stats": {"gp": 17.0, "rush_att": 260.0, "rec_tgt": 50.0}}
    out[url] = [r for r in routes[url] if r["player_id"] != "5967"] + [pollard_2025, {"player_id": "90002", "stats": {
        "gp": 10.0, "rush_att": 80.0, "rec_tgt": 20.0, "rush_yd": 300.0, "rec": 14.0, "rec_yd": 80.0}}]
    out[TRENDING_URL] = [{"player_id": "90006", "count": 1200}, {"player_id": "90001", "count": 300}]
    return out
