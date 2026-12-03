from dynasty.schedule import bye_weeks, nfl_schedule, points_allowed, sos_rank
from tests.conftest import load


def _row(pid, team, opp, pos="RB", pts=None):
    return {"player_id": pid, "team": team, "opponent": opp, "player": {"position": pos},
            "stats": {"gp": 1, "rush_yd": pts * 10} if pts is not None else {}}


def test_schedule_has_opponents():
    sched = nfl_schedule({15: load("proj_15.json")})
    assert sched["TEN"][15] is not None


def test_bye_detected():
    rows = {6: [_row("a", "TEN", "JAX"), _row("b", "JAX", "TEN")],
            7: [_row("b", "JAX", "HOU"), _row("c", "HOU", "JAX")]}
    sched = nfl_schedule(rows)
    assert sched["TEN"][7] is None
    assert bye_weeks(sched)["TEN"] == [7]
    assert bye_weeks(sched)["JAX"] == []


def test_points_allowed_and_rank(state):
    rows = {1: [_row("a", "TEN", "JAX", pts=20), _row("b", "MIA", "BUF", pts=5), _row("c", "NE", "NYJ", pts=12)]}
    allowed = points_allowed(rows, state)
    assert allowed[("BUF", "RB")] == 5.0 and allowed[("JAX", "RB")] == 20.0
    sched = {"TEN": {2: "BUF", 3: "NYJ"}, "MIA": {2: "JAX"}}
    assert sos_rank("TEN", "RB", [2], sched, allowed) == 1   # BUF allows fewest → hardest
    assert sos_rank("MIA", "RB", [2], sched, allowed) == 2   # ranked among teams' schedules
    assert sos_rank("TEN", "RB", [9], sched, allowed) is None  # no games in those weeks


def test_sos_ranks_against_other_schedules_not_single_defenses():
    allowed = {("A", "RB"): 5.0, ("B", "RB"): 10.0, ("C", "RB"): 15.0, ("D", "RB"): 20.0}
    sched = {"T1": {1: "A", 2: "B"}, "T2": {1: "C", 2: "D"}, "T3": {1: "B", 2: "C"}}
    # T1 averages 7.5; vs single defenses it would rank 2nd, but it is the hardest schedule.
    assert sos_rank("T1", "RB", [1, 2], sched, allowed) == 1
    assert sos_rank("T3", "RB", [1, 2], sched, allowed) == 2
    assert sos_rank("T2", "RB", [1, 2], sched, allowed) == 3
