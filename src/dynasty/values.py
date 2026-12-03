"""Market values from FantasyCalc, matched to the league's format."""

from __future__ import annotations

from dataclasses import dataclass

from dynasty.client import Client, DataError
from dynasty.league import LeagueState, Pick

FC_BASE = "https://api.fantasycalc.com/values/current"
FANTASYCALC_URL = f"{FC_BASE}?isDynasty=true&numQbs=2&numTeams=12&ppr=1"  # default: superflex, 12 teams, PPR
SOURCE = "FantasyCalc (dynasty, superflex, 12 teams, PPR)"


@dataclass(frozen=True)
class ValueSettings:
    dynasty: bool
    num_qbs: int
    num_teams: int
    ppr: float


def value_settings(state: LeagueState) -> ValueSettings:
    """FantasyCalc format for this league: keeper and dynasty leagues use dynasty values."""
    qb_slots = sum(s == "QB" for s in state.slots)
    num_qbs = 2 if "SUPER_FLEX" in state.slots or qb_slots >= 2 else 1
    rec = float(state.scoring.get("rec", 0) or 0)
    ppr = min((0.0, 0.5, 1.0), key=lambda p: abs(p - rec))
    return ValueSettings(state.league_type in (1, 2), num_qbs, state.n_teams, ppr)


def fantasycalc_url(vs: ValueSettings) -> str:
    ppr = "1" if vs.ppr == 1 else "0" if vs.ppr == 0 else "0.5"
    return (f"{FC_BASE}?isDynasty={'true' if vs.dynasty else 'false'}"
            f"&numQbs={vs.num_qbs}&numTeams={vs.num_teams}&ppr={ppr}")


def describe(vs: ValueSettings) -> str:
    qbs = "superflex" if vs.num_qbs == 2 else "1 QB"
    ppr = {1.0: "PPR", 0.5: "half PPR", 0.0: "standard"}[vs.ppr]
    return f"{'dynasty' if vs.dynasty else 'redraft'}, {qbs}, {vs.num_teams} teams, {ppr}"
_ORD = {1: "1st", 2: "2nd", 3: "3rd"}


def _url(state: LeagueState | None) -> str:
    return fantasycalc_url(value_settings(state)) if state is not None else FANTASYCALC_URL


def load_values(client: Client, state: LeagueState | None = None) -> dict[str, float]:
    url = _url(state)
    data = client.get_json(url)
    if not isinstance(data, list) or not all("player" in x and "value" in x for x in data):
        raise DataError(f"{url}: unexpected response shape")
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


def load_market(client: Client, state: LeagueState | None = None) -> dict[str, dict]:
    """Sleeper id -> {"trend30", "draft_year", "draft_round"} from the FantasyCalc response."""
    data = client.get_json(_url(state))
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
