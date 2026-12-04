import pytest

from dynasty import league as lg
from dynasty.settings import abe_dir, league_teams, load_settings, save_settings, sleeper_leagues
from tests.conftest import LEAGUE_ID, FakeClient, league_routes, load

USER_ID = "200000000000000000"


@pytest.fixture
def home(tmp_path, monkeypatch):
    monkeypatch.setenv("ABE_HOME", str(tmp_path))
    return tmp_path


def setup_routes():
    league = load("league.json")
    routes = league_routes()
    routes[f"{lg.SLEEPER}/user/someone"] = {"user_id": USER_ID, "username": "someone"}
    routes[f"{lg.SLEEPER}/user/nobody"] = None
    routes[f"{lg.SLEEPER}/user/{USER_ID}/leagues/nfl/2026"] = [league]
    return routes


def test_settings_round_trip(home):
    assert abe_dir() == home
    assert load_settings() == {}
    save_settings({"league_id": LEAGUE_ID, "roster_id": 5})
    assert load_settings() == {"league_id": LEAGUE_ID, "roster_id": 5}


def test_settings_corrupt_file_is_empty(home):
    (home / "settings.json").write_text("{not json")
    assert load_settings() == {}


def test_sleeper_leagues(home):
    leagues = sleeper_leagues("someone", FakeClient(setup_routes()))
    assert leagues[0]["league_id"] == load("league.json")["league_id"]
    assert leagues[0]["user_id"] == USER_ID and "name" in leagues[0]


def test_sleeper_leagues_unknown_user(home):
    with pytest.raises(ValueError, match="No Sleeper user"):
        sleeper_leagues("nobody", FakeClient(setup_routes()))


def test_league_teams_marks_users_team(home):
    owner = load("rosters.json")[4]["owner_id"]
    teams = league_teams(LEAGUE_ID, owner, FakeClient(setup_routes()))
    assert len(teams) == 12
    assert [t["roster_id"] for t in teams if t["mine"]] == [load("rosters.json")[4]["roster_id"]]


def test_nonplayoff_order_env_settings_and_invalid(home, monkeypatch):
    from dynasty.settings import nonplayoff_order

    assert nonplayoff_order(LEAGUE_ID) == "record"
    save_settings({"nonplayoff_order": {LEAGUE_ID: "points"}})
    assert nonplayoff_order(LEAGUE_ID) == "points"
    assert nonplayoff_order("other") == "record"
    monkeypatch.setenv("DYNASTY_NONPLAYOFF_ORDER", "record")
    assert nonplayoff_order(LEAGUE_ID) == "record"
    monkeypatch.setenv("DYNASTY_NONPLAYOFF_ORDER", "bogus")
    assert nonplayoff_order(LEAGUE_ID) == "points"  # an invalid env value doesn't override a valid setting
    assert nonplayoff_order("other") == "record"


def test_nonplayoff_order_tolerates_hand_edits(home, monkeypatch):
    from dynasty.settings import nonplayoff_order

    save_settings({"nonplayoff_order": "points"})
    assert nonplayoff_order(LEAGUE_ID) == "record"
    save_settings({"nonplayoff_order": {LEAGUE_ID: "points"}})
    monkeypatch.setenv("DYNASTY_NONPLAYOFF_ORDER", "bogus")
    assert nonplayoff_order(LEAGUE_ID) == "points"


def test_draft_lottery_setting(home):
    from dynasty.playoffs import Lottery
    from dynasty.settings import draft_lottery

    assert draft_lottery(LEAGUE_ID) is None
    save_settings({"draft_lottery": {LEAGUE_ID: {"weights": [10, 8, 6, 4, 2, 1], "floors": [3, 4, 5]}}})
    assert draft_lottery(LEAGUE_ID) == Lottery((10, 8, 6, 4, 2, 1), (3, 4, 5))
    assert draft_lottery("other") is None
    save_settings({"draft_lottery": "yes"})
    assert draft_lottery(LEAGUE_ID) is None
