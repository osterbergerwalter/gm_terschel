"""FastAPI app serving the trade workspace page and its JSON API (localhost only)."""

from __future__ import annotations

import logging
import re
from pathlib import Path
from typing import Callable

from fastapi import FastAPI, HTTPException
import httpx
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from dynasty.client import Client, DataError
from dynasty.settings import cache_dir, league_teams, save_settings, sleeper_leagues
from dynasty.simulate import in_season
from dynasty.values import describe, value_settings
from dynasty.workspace import Workspace

log = logging.getLogger("abe")
STATIC = Path(__file__).parent / "static"
HEADSHOT_URL = "https://sleepercdn.com/content/nfl/players/thumb/{pid}.jpg"
_HEADSHOTS: dict[str, bytes] = {}  # successes only, so a network blip isn't remembered


def fetch_headshot(pid: str) -> bytes | None:
    """Sleeper's CDN sends no CORS headers, so the trade card loads photos through us."""
    try:
        r = httpx.get(HEADSHOT_URL.format(pid=pid), timeout=5)
    except httpx.HTTPError:
        return None
    return r.content if r.status_code == 200 and r.headers.get("content-type", "").startswith("image/") else None


class SetupIn(BaseModel):
    league_id: str
    roster_id: int


class TradeIn(BaseModel):
    give: list[str] = []
    get: list[str] = []
    partner: int
    mode: str = "winnow"


class OffersIn(BaseModel):
    get: list[str] = []
    partner: int
    mode: str = "winnow"


def create_app(ws: Workspace | None, reload: Callable[[], Workspace] | None = None,
               loader: Callable[..., Workspace] | None = None, lookup_client: Client | None = None,
               error: str | None = None, choice: tuple[str, int] | None = None) -> FastAPI:
    """`loader(league_id, roster_id, refresh=False)` powers the start screen; without a
    workspace every data route answers 409 until the user picks a league."""
    app = FastAPI(title="Abe trade tool", docs_url=None, redoc_url=None)
    holder: dict = {"ws": ws, "error": error, "choice": choice}

    def _ws() -> Workspace:
        if holder["ws"] is None:
            raise HTTPException(409, "Pick your league first.")
        return holder["ws"]

    def _lookup() -> Client:
        return lookup_client or Client(cache_dir=cache_dir())
    app.mount("/static", StaticFiles(directory=STATIC), name="static")

    @app.middleware("http")
    async def revalidate(request, call_next):
        # Page files change when Abe is updated: make browsers check (ETag) instead of reusing stale copies.
        response = await call_next(request)
        if request.url.path == "/" or request.url.path.startswith("/static/"):
            response.headers["Cache-Control"] = "no-cache"
        return response

    @app.get("/")
    def index():
        return FileResponse(STATIC / "index.html")

    @app.get("/api/league")
    def league():
        return _ws().league_map()

    @app.get("/api/headshot/{pid}")
    def headshot(pid: str):
        if not re.fullmatch(r"[1-9][0-9]{0,9}", pid):
            raise HTTPException(400, "Bad player id")
        img = _HEADSHOTS.get(pid) or fetch_headshot(pid)
        if img is not None:
            _HEADSHOTS[pid] = img
        if img is None:
            raise HTTPException(404, "No photo")
        return Response(img, media_type="image/jpeg", headers={"Cache-Control": "max-age=86400"})

    @app.get("/api/meta")
    def meta():
        w = _ws()
        return {
            "values": describe(value_settings(w.state)),
            "my_team": w.my_team,
            "in_season": w.proj is not None,
            "season": w.state.season,
            "week": w.state.current_week,
            "regular_season": in_season(w.state),
            "te_premium": float(w.state.scoring.get("bonus_rec_te", 0) or 0),
            "teams": [{"id": rid, "name": t.name} for rid, t in sorted(w.state.teams.items())],
        }

    @app.get("/api/board")
    def board(mode: str = "winnow"):
        return _ws().board(mode)

    @app.get("/api/player/{pid}")
    def player(pid: str):
        try:
            return _ws().profile(pid)
        except KeyError:
            raise HTTPException(404, f"No player with id {pid}")

    @app.get("/api/picks/{roster_id}")
    def picks(roster_id: int):
        w = _ws()
        if roster_id not in w.state.teams:
            raise HTTPException(404, "No such team")
        return w.picks(roster_id)

    @app.post("/api/evaluate")
    def evaluate(t: TradeIn):
        try:
            return _ws().evaluate(t.give, t.get, t.partner, t.mode)
        except ValueError as e:
            raise HTTPException(400, str(e))

    @app.post("/api/offers")
    def offers(o: OffersIn):
        w = _ws()
        try:
            return w.offers(o.get, o.partner, o.mode)
        except ValueError as e:
            raise HTTPException(400, str(e))

    @app.get("/api/finder")
    def finder(pos: str, mode: str = "winnow"):
        w = _ws()
        try:
            return w.find_upgrades(pos, mode)
        except ValueError as e:
            raise HTTPException(400, str(e))

    @app.get("/api/warren")
    def warren():
        return _ws().warren()

    @app.post("/api/refresh")
    def refresh():
        _ws()
        choice = holder["choice"]
        if not (loader and choice) and not reload:
            raise HTTPException(400, "Refresh isn't available")
        try:
            ws_new = loader(*choice, refresh=True) if loader and choice else reload()
        except DataError as e:
            raise HTTPException(502, f"Couldn't reach Sleeper or FantasyCalc: {e}")
        except Exception as e:  # odd league data shouldn't surface as a bare 500
            log.exception("refresh failed")
            raise HTTPException(502, f"Couldn't refresh this league ({type(e).__name__}: {e}).")
        if holder["choice"] != choice:  # the user switched league while this was loading
            raise HTTPException(409, "You switched league while refreshing; nothing to do.")
        holder["ws"] = ws_new
        return {"ok": True}

    # ---------- start screen ----------
    @app.get("/api/setup/status")
    def setup_status():
        return {"ready": holder["ws"] is not None, "error": holder["error"]}

    @app.get("/api/setup/leagues")
    def setup_leagues(username: str):
        try:
            return sleeper_leagues(username, _lookup())
        except ValueError as e:
            raise HTTPException(404, str(e))
        except DataError as e:
            raise HTTPException(502, f"Couldn't reach Sleeper: {e}")

    @app.get("/api/setup/teams")
    def setup_teams(league_id: str, user_id: str | None = None):
        if not re.fullmatch(r"[0-9]{1,25}", league_id):
            raise HTTPException(400, "Bad league id")
        try:
            return league_teams(league_id, user_id, _lookup())
        except DataError as e:
            raise HTTPException(502, f"Couldn't reach Sleeper: {e}")

    @app.post("/api/setup")
    def setup(s: SetupIn):
        if loader is None:
            raise HTTPException(400, "Setup isn't available")
        try:
            ws_new = loader(s.league_id, s.roster_id)
        except (DataError, ValueError, KeyError) as e:
            raise HTTPException(502, f"Couldn't load that league: {e}")
        except Exception as e:  # odd league data: say so instead of a bare 500
            log.exception("loading league %s failed", s.league_id)
            raise HTTPException(502, f"Couldn't load that league ({type(e).__name__}: {e}).")
        holder.update(ws=ws_new, error=None, choice=(s.league_id, s.roster_id))
        save_settings({"league_id": s.league_id, "roster_id": s.roster_id})
        return {"ok": True}

    return app
