import json
from pathlib import Path

import pytest

from dynasty import league as lg

FIX = Path(__file__).parent / "fixtures"
LEAGUE_ID = "100000000000000000"


def load(name):
    return json.loads((FIX / name).read_text())


class FakeClient:
    """Serves fixture data for exact URLs; unknown URLs fail loudly."""

    def __init__(self, routes):
        self.routes = dict(routes)

    def get_json(self, url, max_age_s=3600):
        if url not in self.routes:
            raise KeyError(f"no fixture for {url}")
        return self.routes[url]


def league_routes():
    base = f"{lg.SLEEPER}/league/{LEAGUE_ID}"
    return {
        base: load("league.json"),
        f"{base}/rosters": load("rosters.json"),
        f"{base}/users": load("users.json"),
        f"{base}/traded_picks": load("traded_picks.json"),
        f"{base}/matchups/13": load("matchups_13.json"),
        f"{base}/matchups/14": load("matchups_14.json"),
        f"{lg.SLEEPER}/state/nfl": load("state.json"),
        f"{lg.SLEEPER}/players/nfl": load("players_min.json"),
    }


@pytest.fixture
def fake_client():
    return FakeClient(league_routes())


@pytest.fixture
def state(fake_client):
    return lg.load_league_state(LEAGUE_ID, fake_client)


def proj_routes():
    from dynasty import projections as pj

    routes = {pj.PROJ_URL.format(season=2026, week=w): load(f"proj_{w}.json") for w in range(1, 18)}
    for w in range(1, 13):
        routes[pj.STATS_URL.format(season=2026, week=w)] = load(f"stats_{w}.json")
    for s in (2023, 2024, 2025):
        routes[pj.SEASON_STATS_URL.format(season=s)] = load(f"season_{s}.json")
    return routes


@pytest.fixture
def full_client():
    return FakeClient(league_routes() | proj_routes())


@pytest.fixture
def values():
    from dynasty.values import FANTASYCALC_URL, load_values

    return load_values(FakeClient({FANTASYCALC_URL: load("fantasycalc.json")}))


@pytest.fixture
def ws_client():
    from dynasty.kickers import SCHEDULE_URL
    from dynasty.values import FANTASYCALC_URL

    routes = league_routes() | proj_routes()
    routes[FANTASYCALC_URL] = load("fantasycalc.json")
    routes[SCHEDULE_URL.format(season=2026)] = load("schedule_2026.json")
    return FakeClient(routes)


@pytest.fixture
def workspace(ws_client):
    from dynasty.workspace import Workspace

    return Workspace.load(LEAGUE_ID, 5, ws_client)


@pytest.fixture
def warren_client(ws_client):
    from tests.warren_data import warren_routes

    return FakeClient(warren_routes(ws_client.routes))


@pytest.fixture
def warren_ws(warren_client):
    from dynasty.workspace import Workspace

    return Workspace.load(LEAGUE_ID, 5, warren_client)
