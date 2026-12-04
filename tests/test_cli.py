import pytest
from typer.testing import CliRunner

from dynasty import cli
from dynasty.league import load_league_state
from dynasty.projections import SEASON_STATS_URL
from dynasty.values import FANTASYCALC_URL
from dynasty.kickers import SCHEDULE_URL
from tests.conftest import LEAGUE_ID, FakeClient, league_routes, load, proj_routes

runner = CliRunner()
SD = {"QB": 7.0, "RB": 7.0, "WR": 7.5, "TE": 5.5, "K": 4.0}


@pytest.fixture
def fake(monkeypatch):
    routes = league_routes() | proj_routes()
    routes[FANTASYCALC_URL] = load("fantasycalc.json")
    routes[SEASON_STATS_URL.format(season=2026)] = load("proj_14.json")
    client = FakeClient(routes)
    monkeypatch.setenv(cli.LEAGUE_ENV, LEAGUE_ID)
    monkeypatch.setenv(cli.TEAM_ENV, "5")
    monkeypatch.setattr(cli, "make_client", lambda refresh: client)
    monkeypatch.setattr(cli, "fit_residual_sd", lambda state, weeks, client: SD)
    return client


def test_odds_lists_12_teams(fake):
    r = runner.invoke(cli.app, ["odds", "--sims", "500"])
    assert r.exit_code == 0, r.output
    assert "Team 5" in r.output and "Team 6" in r.output
    assert r.output.count("%") >= 24


def test_trade_table_has_rows(fake):
    r = runner.invoke(cli.app, ["trade", "--give", "2029 1st", "--get", "Chase Brown", "--with", "11", "--sims", "500"],
                      terminal_width=140)
    assert r.output.count("Title odds") == 2, r.output
    assert "Dynasty value" in r.output and "manager11" in r.output and "Team 5" in r.output


def test_trade_bad_pick_message(fake):
    r = runner.invoke(cli.app, ["trade", "--give", "2028 1st", "--with", "11", "--sims", "100"])
    assert r.exit_code != 0 and "doesn't own" in r.output


def test_offseason_mode(fake, monkeypatch):
    def offseason(league_id, client):
        s = load_league_state(league_id, client)
        s.current_week = 18
        return s

    monkeypatch.setattr(cli, "load_league_state", offseason)
    r = runner.invoke(cli.app, ["trade", "--give", "2029 1st", "--with", "11"], terminal_width=140)
    assert r.exit_code == 0, r.output
    assert "unavailable" in r.output and "Dynasty value" in r.output


def test_empty_projections_fall_back(fake):
    from dynasty.projections import PROJ_URL

    for w in range(13, 18):
        fake.routes[PROJ_URL.format(season=2026, week=w)] = []
    r = runner.invoke(cli.app, ["trade", "--give", "2029 1st", "--with", "11"], terminal_width=140)
    assert r.exit_code == 0, r.output
    assert "unavailable" in r.output and "projections" in r.output.lower()
    r = runner.invoke(cli.app, ["odds"])
    assert r.exit_code == 0 and "unavailable" in r.output


def test_prompt_rejects_out_of_range(fake):
    r = runner.invoke(cli.app, ["trade", "--give", "Mike", "--with", "11", "--sims", "100"],
                      input="0\n2\n", terminal_width=140)
    assert r.exit_code == 0, r.output
    assert "not in the range" in r.output


def test_playoffs_footer(fake, monkeypatch):
    def playoffs(league_id, client):
        s = load_league_state(league_id, client)
        s.current_week = 16
        return s

    monkeypatch.setattr(cli, "load_league_state", playoffs)
    r = runner.invoke(cli.app, ["trade", "--give", "2029 1st", "--with", "11"], terminal_width=140)
    assert r.exit_code == 0, r.output
    assert "Playoffs under way" in r.output and "Offseason" not in r.output


def test_league_id_required(fake, monkeypatch):
    monkeypatch.delenv(cli.LEAGUE_ENV)
    r = runner.invoke(cli.app, ["odds", "--sims", "100"])
    assert r.exit_code != 0 and "DYNASTY_LEAGUE_ID" in r.output


def test_web_command_builds_app(fake, monkeypatch):
    import uvicorn
    import webbrowser

    from tests.conftest import load
    from dynasty.values import FANTASYCALC_URL

    fake.routes[FANTASYCALC_URL] = load("fantasycalc.json")
    fake.routes[SCHEDULE_URL.format(season=2026)] = load("schedule_2026.json")
    calls = {}
    monkeypatch.setattr(uvicorn, "run", lambda app, host, port, **kw: calls.update(host=host, port=port, app=app))
    monkeypatch.setattr(webbrowser, "open", lambda url: calls.update(url=url))
    r = runner.invoke(cli.app, ["web", "--port", "8899"])
    assert r.exit_code == 0, r.output
    assert calls["host"] == "127.0.0.1" and calls["port"] == 8899
    assert calls["url"] == "http://127.0.0.1:8899/"


def _serve_spy(monkeypatch):
    import uvicorn
    import webbrowser

    calls = {}
    monkeypatch.setattr(uvicorn, "run", lambda app, host, port, **kw: calls.update(host=host, port=port, app=app))
    monkeypatch.setattr(webbrowser, "open", lambda url: calls.update(url=url))
    return calls


def test_abe_uses_saved_league(fake, monkeypatch, tmp_path):
    from fastapi.testclient import TestClient

    from dynasty.settings import save_settings
    from dynasty.values import FANTASYCALC_URL
    from tests.conftest import LEAGUE_ID, load

    monkeypatch.setenv("ABE_HOME", str(tmp_path))
    monkeypatch.delenv("DYNASTY_LEAGUE_ID", raising=False)
    monkeypatch.delenv("DYNASTY_TEAM", raising=False)
    fake.routes[FANTASYCALC_URL] = load("fantasycalc.json")
    fake.routes[SCHEDULE_URL.format(season=2026)] = load("schedule_2026.json")
    save_settings({"league_id": LEAGUE_ID, "roster_id": 5})
    calls = _serve_spy(monkeypatch)
    r = runner.invoke(cli.abe_app, ["--no-open"])
    assert r.exit_code == 0, r.output
    assert calls["host"] == "127.0.0.1"
    assert TestClient(calls["app"]).get("/api/meta").json()["my_team"] == 5


def test_abe_without_league_shows_start_screen(monkeypatch, tmp_path):
    from fastapi.testclient import TestClient

    monkeypatch.setenv("ABE_HOME", str(tmp_path))
    monkeypatch.delenv("DYNASTY_LEAGUE_ID", raising=False)
    monkeypatch.delenv("DYNASTY_TEAM", raising=False)
    calls = _serve_spy(monkeypatch)
    r = runner.invoke(cli.abe_app, ["--no-open"])
    assert r.exit_code == 0, r.output
    assert TestClient(calls["app"]).get("/api/setup/status").json() == {"ready": False, "error": None}


def test_abe_broken_saved_league_reports_error(monkeypatch, tmp_path):
    from fastapi.testclient import TestClient

    from dynasty.client import DataError
    from dynasty.settings import save_settings

    monkeypatch.setenv("ABE_HOME", str(tmp_path))
    monkeypatch.delenv("DYNASTY_LEAGUE_ID", raising=False)
    monkeypatch.delenv("DYNASTY_TEAM", raising=False)
    save_settings({"league_id": "123", "roster_id": 1})

    def boom(*a, **k):
        raise DataError("league gone")

    monkeypatch.setattr(cli, "load_workspace", boom)
    calls = _serve_spy(monkeypatch)
    r = runner.invoke(cli.abe_app, ["--no-open"])
    assert r.exit_code == 0, r.output
    status = TestClient(calls["app"]).get("/api/setup/status").json()
    assert status["ready"] is False and "league gone" in status["error"]


def test_free_port_skips_busy_one():
    import socket

    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    s.listen()
    busy = s.getsockname()[1]
    try:
        assert cli.free_port(busy) != busy
    finally:
        s.close()


def test_abe_odd_saved_league_data_opens_start_screen(monkeypatch, tmp_path):
    from fastapi.testclient import TestClient

    from dynasty.settings import save_settings

    monkeypatch.setenv("ABE_HOME", str(tmp_path))
    monkeypatch.delenv("DYNASTY_LEAGUE_ID", raising=False)
    monkeypatch.delenv("DYNASTY_TEAM", raising=False)
    save_settings({"league_id": "123", "roster_id": 1})

    def boom(*a, **k):
        raise TypeError("'NoneType' object is not subscriptable")

    monkeypatch.setattr(cli, "load_workspace", boom)
    calls = _serve_spy(monkeypatch)
    r = runner.invoke(cli.abe_app, ["--no-open"])
    assert r.exit_code == 0, r.output
    status = TestClient(calls["app"]).get("/api/setup/status").json()
    assert status["ready"] is False and "Pick it again" in status["error"]
