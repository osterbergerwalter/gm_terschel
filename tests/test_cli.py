import pytest
from typer.testing import CliRunner

from dynasty import cli
from dynasty.league import load_league_state
from dynasty.projections import SEASON_STATS_URL
from dynasty.values import FANTASYCALC_URL
from tests.conftest import LEAGUE_ID, FakeClient, league_routes, load, proj_routes

runner = CliRunner()
SD = {"QB": 7.0, "RB": 7.0, "WR": 7.5, "TE": 5.5, "K": 4.0}


@pytest.fixture
def fake(monkeypatch):
    routes = league_routes() | proj_routes()
    routes[FANTASYCALC_URL] = load("fantasycalc.json")
    routes[SEASON_STATS_URL.format(season=2026)] = load("proj_14.json")
    client = FakeClient(routes)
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
