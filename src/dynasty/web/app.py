"""FastAPI app serving the trade workspace page and its JSON API (localhost only)."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Callable

from fastapi import FastAPI, HTTPException
import httpx
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from dynasty.simulate import in_season
from dynasty.workspace import Workspace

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


class TradeIn(BaseModel):
    give: list[str] = []
    get: list[str] = []
    partner: int
    mode: str = "winnow"


def create_app(ws: Workspace, reload: Callable[[], Workspace] | None = None) -> FastAPI:
    app = FastAPI(title="Dynasty trade workspace", docs_url=None, redoc_url=None)
    holder = {"ws": ws}
    app.mount("/static", StaticFiles(directory=STATIC), name="static")

    @app.get("/")
    def index():
        return FileResponse(STATIC / "index.html")

    @app.get("/api/league")
    def league():
        return holder["ws"].league_map()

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
        w = holder["ws"]
        return {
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
        return holder["ws"].board(mode)

    @app.get("/api/player/{pid}")
    def player(pid: str):
        try:
            return holder["ws"].profile(pid)
        except KeyError:
            raise HTTPException(404, f"No rostered player with id {pid}")

    @app.get("/api/picks/{roster_id}")
    def picks(roster_id: int):
        w = holder["ws"]
        if roster_id not in w.state.teams:
            raise HTTPException(404, "No such team")
        return w.picks(roster_id)

    @app.post("/api/evaluate")
    def evaluate(t: TradeIn):
        try:
            return holder["ws"].evaluate(t.give, t.get, t.partner, t.mode)
        except ValueError as e:
            raise HTTPException(400, str(e))

    @app.post("/api/refresh")
    def refresh():
        if reload is None:
            raise HTTPException(400, "Refresh isn't available")
        holder["ws"] = reload()
        return {"ok": True}

    return app
