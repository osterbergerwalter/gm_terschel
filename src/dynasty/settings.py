"""Where Abe keeps its files, the saved league choice, and the Sleeper lookups behind the start screen."""

from __future__ import annotations

import json
import os
from pathlib import Path

from dynasty.client import Client
from dynasty.league import SLEEPER

LOOKUP_MAX_AGE = 600  # seconds: leagues and rosters change, so don't cache them long


def abe_dir() -> Path:
    """~/.abe on every OS (ABE_HOME overrides, e.g. for tests)."""
    return Path(os.environ.get("ABE_HOME") or Path.home() / ".abe")


def cache_dir() -> Path:
    return abe_dir() / "cache"


def _settings_path() -> Path:
    return abe_dir() / "settings.json"


def load_settings() -> dict:
    try:
        data = json.loads(_settings_path().read_text())
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def save_settings(data: dict) -> None:
    path = _settings_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2))


def sleeper_leagues(username: str, client: Client) -> list[dict]:
    """The user's NFL leagues for the current Sleeper season."""
    user = client.get_json(f"{SLEEPER}/user/{username.strip()}", max_age_s=LOOKUP_MAX_AGE)
    if not isinstance(user, dict) or not user.get("user_id"):
        raise ValueError(f"No Sleeper user called '{username}'.")
    season = client.get_json(f"{SLEEPER}/state/nfl", max_age_s=LOOKUP_MAX_AGE).get("league_season")
    leagues = client.get_json(f"{SLEEPER}/user/{user['user_id']}/leagues/nfl/{season}",
                              max_age_s=LOOKUP_MAX_AGE) or []
    kinds = {0: "redraft", 1: "keeper", 2: "dynasty"}
    return [{"league_id": lg["league_id"], "name": lg.get("name") or "League", "season": lg.get("season"),
             "kind": kinds.get(int((lg.get("settings") or {}).get("type") or 0), "redraft"),
             "teams": lg.get("total_rosters"), "user_id": user["user_id"]}
            for lg in leagues if lg.get("league_id")]


def league_teams(league_id: str, user_id: str | None, client: Client) -> list[dict]:
    """Teams in a league, with the user's own team marked."""
    base = f"{SLEEPER}/league/{league_id}"
    rosters = client.get_json(f"{base}/rosters", max_age_s=LOOKUP_MAX_AGE) or []
    users = {u["user_id"]: u for u in client.get_json(f"{base}/users", max_age_s=LOOKUP_MAX_AGE) or []}
    out = []
    for r in sorted(rosters, key=lambda r: r["roster_id"]):
        u = users.get(r.get("owner_id"), {})
        name = (u.get("metadata") or {}).get("team_name") or u.get("display_name") or f"Team {r['roster_id']}"
        out.append({"roster_id": r["roster_id"], "name": name,
                    "mine": bool(user_id) and r.get("owner_id") == user_id})
    return out


NONPLAYOFF_ORDERS = ("record", "points")
NONPLAYOFF_ENV = "DYNASTY_NONPLAYOFF_ORDER"


def nonplayoff_order(league_id: str) -> str:
    """How non-playoff teams are ordered in the rookie draft: env, else the saved per-league choice, else
    "record". Unknown values fall back to "record"."""
    env = os.environ.get(NONPLAYOFF_ENV)
    if env in NONPLAYOFF_ORDERS:
        return env
    saved = load_settings().get("nonplayoff_order")
    rule = saved.get(str(league_id)) if isinstance(saved, dict) else None
    return rule if rule in NONPLAYOFF_ORDERS else "record"


def draft_lottery(league_id: str):
    """The league's draft lottery for non-playoff teams, saved per league in settings.json as
    {"draft_lottery": {"<league id>": {"weights": [...worst team first], "floors": [...]}}}; None if unset."""
    from dynasty.playoffs import Lottery

    saved = load_settings().get("draft_lottery")
    return Lottery.from_setting(saved.get(str(league_id))) if isinstance(saved, dict) else None
