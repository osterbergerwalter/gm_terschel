"""Dynasty market values from FantasyCalc (superflex, 12-team, PPR)."""

from __future__ import annotations

from dynasty.client import Client, DataError
from dynasty.league import LeagueState, Pick

FANTASYCALC_URL = "https://api.fantasycalc.com/values/current?isDynasty=true&numQbs=2&numTeams=12&ppr=1"
SOURCE = "FantasyCalc (dynasty, superflex, 12 teams, PPR)"
_ORD = {1: "1st", 2: "2nd", 3: "3rd"}


def load_values(client: Client) -> dict[str, float]:
    data = client.get_json(FANTASYCALC_URL)
    if not isinstance(data, list) or not all("player" in x and "value" in x for x in data):
        raise DataError(f"{FANTASYCALC_URL}: unexpected response shape")
    out: dict[str, float] = {}
    for x in data:
        p = x["player"]
        key = p["name"] if p.get("position") == "PICK" else p.get("sleeperId")
        if key:
            out[str(key)] = float(x["value"])
    return out


def pick_name(pick: Pick) -> str:
    return f"{pick.season} {_ORD.get(pick.round, f'{pick.round}th')}"


def _tier(original: int, state: LeagueState) -> str:
    order = sorted(state.teams.values(), key=lambda t: (t.wins, t.pf))  # worst first
    rank = [t.roster_id for t in order].index(original)
    third = len(order) / 3
    return "Early" if rank < third else "Mid" if rank < 2 * third else "Late"


def pick_value(pick: Pick, values: dict[str, float], state: LeagueState) -> tuple[float, str | None]:
    name = pick_name(pick)
    if pick.season == state.season + 1:
        tiered = f"{name} ({_tier(pick.original_roster_id, state)})"
        if tiered in values:
            return values[tiered], None
    if name in values:
        return values[name], None
    return 0.0, f"no value for {name}; counted as 0"


def roster_value(team_id: int, state: LeagueState, values: dict[str, float]) -> float:
    players = sum(values.get(pid, 0.0) for pid in state.teams[team_id].players)
    picks = sum(pick_value(pk, values, state)[0] for pk in state.picks[team_id])
    return players + picks


def load_market(client: Client) -> dict[str, dict]:
    """Sleeper id -> {"trend30", "draft_year", "draft_round"} from the FantasyCalc response."""
    data = client.get_json(FANTASYCALC_URL)
    out: dict[str, dict] = {}
    for x in data:
        p = x.get("player") or {}
        sid = p.get("sleeperId")
        if not sid or p.get("position") == "PICK":
            continue
        draft = p.get("maybeDraftInfo") or {}
        out[str(sid)] = {"trend30": float(x.get("trend30Day") or 0),
                         "draft_year": draft.get("year"), "draft_round": draft.get("round")}
    return out
