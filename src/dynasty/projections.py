"""Weekly projections, projection error (variance), and last-season production."""

from __future__ import annotations

import statistics

from dynasty.client import Client, DataError
from dynasty.league import LeagueState
from dynasty.scoring import score

_Q = "season_type=regular&position[]=QB&position[]=RB&position[]=WR&position[]=TE&position[]=K"
PROJ_URL = "https://api.sleeper.app/projections/nfl/{season}/{week}?" + _Q
STATS_URL = "https://api.sleeper.app/stats/nfl/{season}/{week}?" + _Q
SEASON_STATS_URL = "https://api.sleeper.app/stats/nfl/{season}?" + _Q

OUT_STATUSES = {"Out", "IR", "Suspended", "PUP", "NFI"}
MIN_SAMPLES = 30
FALLBACK_SD = 6.0
MIN_PROJ_FOR_RESIDUAL = 3.0
PAST_MAX_AGE = 7 * 86400
MIN_PROJECTED_SHARE = 0.25  # below this share of rostered players with points, treat the week as unprojected


class NoProjections(DataError):
    """Sleeper has no usable projections for a week we need."""


def _rows(client: Client, url: str, max_age_s: int = 3600) -> list[dict]:
    data = client.get_json(url, max_age_s=max_age_s)
    if not isinstance(data, list) or (data and not all("player_id" in r and "stats" in r for r in data)):
        raise DataError(f"{url}: unexpected projections/stats shape")
    return data


def _scored(rows: list[dict], scoring: dict[str, float]) -> dict[str, float]:
    return {r["player_id"]: score(r["stats"] or {}, scoring) for r in rows}


def weekly_projections(state: LeagueState, weeks: list[int], client: Client) -> dict[int, dict[str, float]]:
    rostered = {p for t in state.teams.values() for p in t.players}
    out: dict[int, dict[str, float]] = {}
    for week in weeks:
        pts = _scored(_rows(client, PROJ_URL.format(season=state.season, week=week)), state.scoring)
        week_pts = {pid: pts.get(pid, 0.0) for pid in rostered}
        if sum(v > 0 for v in week_pts.values()) < MIN_PROJECTED_SHARE * len(rostered):
            raise NoProjections(f"no usable projections for week {week}")
        if week <= state.current_week + 1:
            for pid in rostered:
                p = state.players.get(pid)
                if p and p.injury in OUT_STATUSES:
                    week_pts[pid] = 0.0
        out[week] = week_pts
    return out


def fit_residual_sd(state: LeagueState, weeks: list[int], client: Client) -> dict[str, float]:
    residuals: dict[str, list[float]] = {pos: [] for pos in ("QB", "RB", "WR", "TE", "K")}
    for week in weeks:
        proj_rows = _rows(client, PROJ_URL.format(season=state.season, week=week), PAST_MAX_AGE)
        stat_rows = _rows(client, STATS_URL.format(season=state.season, week=week), PAST_MAX_AGE)
        proj = _scored(proj_rows, state.scoring)
        pos_of = {r["player_id"]: (r.get("player") or {}).get("position") for r in proj_rows}
        for r in stat_rows:
            pid = r["player_id"]
            if (r["stats"] or {}).get("gp", 0) < 1 or proj.get(pid, 0) < MIN_PROJ_FOR_RESIDUAL:
                continue
            pos = pos_of.get(pid) or (r.get("player") or {}).get("position")
            if pos in residuals:
                residuals[pos].append(score(r["stats"], state.scoring) - proj[pid])
    return {
        pos: statistics.pstdev(vals) if len(vals) >= MIN_SAMPLES else FALLBACK_SD
        for pos, vals in residuals.items()
    }


def last_season_ppg(state: LeagueState, client: Client) -> dict[str, float]:
    # After a dynasty league renews, its season has no games yet: use the one before.
    season = state.season if state.last_scored_week > 0 else state.season - 1
    rows = _rows(client, SEASON_STATS_URL.format(season=season), PAST_MAX_AGE)
    out = {}
    for r in rows:
        gp = (r["stats"] or {}).get("gp", 0)
        if gp:
            out[r["player_id"]] = score(r["stats"], state.scoring) / gp
    return out
