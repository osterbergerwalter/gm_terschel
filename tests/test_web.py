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
