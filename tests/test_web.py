import pytest
from fastapi.testclient import TestClient

from dynasty.web.app import create_app


@pytest.fixture
def api(workspace):
    return TestClient(create_app(workspace))


def test_board(api, workspace):
    r = api.get("/api/board?mode=longterm")
    assert r.status_code == 200 and len(r.json()) == len(workspace.board())


def test_player_and_404(api, workspace):
    pid = workspace.board()[0]["id"]
    assert api.get(f"/api/player/{pid}").status_code == 200
    assert api.get("/api/player/nope").status_code == 404


def test_picks(api):
    r = api.get("/api/picks/5")
    assert r.status_code == 200 and any(p["label"] == "2029 1st" for p in r.json())


def test_meta(api):
    m = api.get("/api/meta").json()
    assert m["my_team"] == 5 and len(m["teams"]) == 12 and "in_season" in m


def test_evaluate(api, workspace):
    target = workspace.state.teams[11].players[0]
    r = api.post("/api/evaluate", json={"give": ["2029-1-5"], "get": [target], "partner": 11, "mode": "winnow"})
    assert r.status_code == 200 and "fairness" in r.json()


def test_third_team_rejected(api, workspace):
    other = workspace.state.teams[3].players[0]
    r = api.post("/api/evaluate", json={"give": [], "get": [other], "partner": 11, "mode": "winnow"})
    assert r.status_code == 400 and "one other team" in r.json()["detail"]


def test_index(api):
    r = api.get("/")
    assert r.status_code == 200 and '<table id="board"' in r.text


def test_meta_te_premium(api):
    assert api.get("/api/meta").json()["te_premium"] == 0.5


def test_league_endpoint(api):
    m = api.get("/api/league").json()
    assert len(m["teams"]) == 12 and "y_label" in m


def test_headshot_proxy_ok(api, monkeypatch):
    import dynasty.web.app as appmod

    monkeypatch.setattr(appmod, "fetch_headshot", lambda pid: b"\xff\xd8jpeg")
    r = api.get("/api/headshot/4034")
    assert r.status_code == 200 and r.headers["content-type"] == "image/jpeg" and r.content == b"\xff\xd8jpeg"


def test_headshot_rejects_bad_id(api):
    assert api.get("/api/headshot/..%2F..%2Fx").status_code in (400, 404)
    assert api.get("/api/headshot/abc").status_code == 400


def test_headshot_missing(api, monkeypatch):
    import dynasty.web.app as appmod

    monkeypatch.setattr(appmod, "fetch_headshot", lambda pid: None)
    assert api.get("/api/headshot/123").status_code == 404


def test_headshot_ascii_digits_only(api):
    assert api.get("/api/headshot/٤٠٣٤").status_code == 400
    assert api.get("/api/headshot/04034").status_code == 400


# ---------- start screen ----------
@pytest.fixture
def setup_api(tmp_path, monkeypatch, workspace):
    from tests.test_settings import setup_routes
    from tests.conftest import FakeClient

    monkeypatch.setenv("ABE_HOME", str(tmp_path))
    loaded = []

    def loader(league_id, roster_id, refresh=False):
        loaded.append((league_id, roster_id))
        return workspace

    app = create_app(None, loader=loader, lookup_client=FakeClient(setup_routes()))
    return TestClient(app), loaded


def test_api_needs_setup_first(setup_api):
    c, _ = setup_api
    assert c.get("/api/board").status_code == 409
    assert c.get("/api/meta").status_code == 409
    assert c.get("/api/setup/status").json()["ready"] is False


def test_setup_flow_saves_choice(setup_api):
    from dynasty.settings import load_settings
    from tests.conftest import LEAGUE_ID

    c, loaded = setup_api
    leagues = c.get("/api/setup/leagues", params={"username": "someone"}).json()
    lid = leagues[0]["league_id"]
    teams = c.get("/api/setup/teams", params={"league_id": lid, "user_id": leagues[0]["user_id"]}).json()
    assert len(teams) == 12
    r = c.post("/api/setup", json={"league_id": LEAGUE_ID, "roster_id": 5})
    assert r.status_code == 200 and loaded == [(LEAGUE_ID, 5)]
    assert load_settings() == {"league_id": LEAGUE_ID, "roster_id": 5}
    meta = c.get("/api/meta").json()
    assert meta["my_team"] == 5 and meta["values"] == "dynasty, superflex, 12 teams, PPR"


def test_setup_unknown_user(setup_api):
    c, _ = setup_api
    r = c.get("/api/setup/leagues", params={"username": "nobody"})
    assert r.status_code == 404 and "No Sleeper user" in r.json()["detail"]


def test_setup_load_failure_is_reported(tmp_path, monkeypatch):
    from dynasty.client import DataError

    monkeypatch.setenv("ABE_HOME", str(tmp_path))

    def loader(league_id, roster_id, refresh=False):
        raise DataError("league not found")

    c = TestClient(create_app(None, loader=loader, error="Couldn't load your saved league: gone"))
    assert c.get("/api/setup/status").json() == {"ready": False, "error": "Couldn't load your saved league: gone"}
    r = c.post("/api/setup", json={"league_id": "1", "roster_id": 1})
    assert r.status_code == 502 and "league not found" in r.json()["detail"]


def test_picks_need_setup(setup_api):
    c, _ = setup_api
    assert c.get("/api/picks/5").status_code == 409


def test_page_files_revalidate(api):
    assert api.get("/").headers["cache-control"] == "no-cache"
    assert api.get("/static/app.js").headers["cache-control"] == "no-cache"


def test_late_refresh_does_not_undo_league_switch(tmp_path, monkeypatch, workspace):
    import threading

    monkeypatch.setenv("ABE_HOME", str(tmp_path))
    started, release = threading.Event(), threading.Event()
    old, new = object(), workspace

    def loader(league_id, roster_id, refresh=False):
        if refresh:  # the slow refresh of the old league
            started.set()
            release.wait(5)
            return old
        return new

    c = TestClient(create_app(workspace, loader=loader, choice=("111", 1)))
    out = {}
    t = threading.Thread(target=lambda: out.update(r=c.post("/api/refresh")))
    t.start()
    assert started.wait(5)
    assert c.post("/api/setup", json={"league_id": "222", "roster_id": 5}).status_code == 200
    release.set()
    t.join(5)
    assert out["r"].status_code == 409
    assert c.get("/api/meta").json()["my_team"] == 5  # still the new league's workspace


def test_unexpected_load_errors_get_a_message(tmp_path, monkeypatch, workspace):
    monkeypatch.setenv("ABE_HOME", str(tmp_path))

    def loader(league_id, roster_id, refresh=False):
        raise TypeError("'NoneType' object is not subscriptable")

    c = TestClient(create_app(workspace, loader=loader, choice=("1", 5)), raise_server_exceptions=False)
    r = c.post("/api/setup", json={"league_id": "1", "roster_id": 1})
    assert r.status_code == 502 and "Couldn't load that league" in r.json()["detail"]
    r = c.post("/api/refresh")
    assert r.status_code == 502 and "Couldn't refresh" in r.json()["detail"]


# ---------- trade finder ----------
def _top_partner_player(ws):
    return max(ws.state.teams[11].players, key=lambda p: ws.values.get(p, 0))


def test_offers_route(api, workspace):
    r = api.post("/api/offers", json={"get": [_top_partner_player(workspace)], "partner": 11, "mode": "winnow"})
    assert r.status_code == 200
    body = r.json()
    assert body["packages"] and body["note"] is None
    assert {"give", "give_value", "get_value", "fairness", "benefit", "why", "fills_need"} <= set(body["packages"][0])


def test_offers_route_bad_input(api, workspace):
    target = _top_partner_player(workspace)
    assert api.post("/api/offers", json={"get": [target], "partner": 5}).status_code == 400
    assert api.post("/api/offers", json={"get": [target], "partner": 11, "mode": "yolo"}).status_code == 400
    assert api.post("/api/offers", json={"get": [], "partner": 11}).status_code == 400


def test_offers_need_setup(setup_api):
    c, _ = setup_api
    assert c.post("/api/offers", json={"get": ["1"], "partner": 11}).status_code == 409


def test_finder_route(api):
    r = api.get("/api/finder?pos=TE&mode=longterm")
    assert r.status_code == 200
    body = r.json()
    assert body["deals"] and {"target", "partner", "partner_name", "package"} <= set(body["deals"][0])


def test_finder_bad_input(api):
    assert api.get("/api/finder?pos=K").status_code == 400
    assert api.get("/api/finder?pos=RB&mode=yolo").status_code == 400


def test_finder_needs_setup(setup_api):
    c, _ = setup_api
    assert c.get("/api/finder?pos=RB").status_code == 409


def test_picks_carry_note_and_blend(api):
    picks = api.get("/api/picks/5").json()
    assert all({"note", "blend"} <= set(p) for p in picks)
    assert any(p["note"] and p["note"].startswith(("likely", "1.", "2.", "3.", "4.")) for p in picks)


# ---------- Warren ----------
@pytest.fixture
def warren_api(warren_ws):
    return TestClient(create_app(warren_ws))


def test_warren_route(warren_api):
    r = warren_api.get("/api/warren")
    assert r.status_code == 200 and r.json()["handcuffs"]["yours"][0]["id"] == "90001"


def test_warren_needs_setup(setup_api):
    c, _ = setup_api
    assert c.get("/api/warren").status_code == 409


def test_free_agent_profile(warren_api):
    assert warren_api.get("/api/player/90004").status_code == 404  # not known until Warren loads
    warren_api.get("/api/warren")
    p = warren_api.get("/api/player/90004").json()
    assert p["free_agent"] and p["team_name"] is None and p["season"]["gp"] == 3
    assert p["equal_value"]["same_pos"] is not None
