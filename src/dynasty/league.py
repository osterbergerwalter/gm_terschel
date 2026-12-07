"""League state loaded from the Sleeper API."""

from __future__ import annotations

from dataclasses import dataclass, field

from dynasty.client import Client, DataError

SLEEPER = "https://api.sleeper.app/v1"
PICK_YEARS_AHEAD = 3


@dataclass(frozen=True)
class Player:
    id: str
    name: str
    pos: str
    team: str | None
    age: float | None
    injury: str | None
    height: int | None = None
    weight: int | None = None
    years_exp: int | None = None
    injury_part: str | None = None
    birth_date: str | None = None
    depth: int | None = None  # order on his NFL team's depth chart (1 = starter)


@dataclass
class Team:
    roster_id: int
    name: str
    owner: str
    division: int
    players: list[str]
    taxi: set[str] = field(default_factory=set)
    reserve: set[str] = field(default_factory=set)
    wins: float = 0.0
    losses: int = 0
    pf: float = 0.0


@dataclass(frozen=True)
class Pick:
    season: int
    round: int
    original_roster_id: int


@dataclass
class LeagueState:
    league_id: str
    season: int
    current_week: int
    last_scored_week: int
    playoff_start: int
    slots: list[str]
    scoring: dict[str, float]
    teams: dict[int, Team]
    players: dict[str, Player]
    picks: dict[int, list[Pick]]
    schedule: dict[int, list[tuple[int, int]]]
    league_type: int = 2   # Sleeper settings.type: 0 redraft, 1 keeper, 2 dynasty
    n_teams: int = 12
    playoff_teams: int = 6
    roster_size: int = 0   # every roster spot (starters and bench), not taxi or IR

    @property
    def regular_season_end(self) -> int:
        return self.playoff_start - 1


def _require(data, keys, url):
    if not isinstance(data, dict) or any(k not in data for k in keys):
        raise DataError(f"{url}: unexpected response shape (missing one of {keys})")
    return data


def _int(v) -> int | None:
    try:
        return int(str(v).strip()) if v not in (None, "") else None
    except ValueError:
        return None


def _player(pid: str, raw: dict) -> Player:
    name = raw.get("full_name") or f"{raw.get('first_name', '')} {raw.get('last_name', '')}".strip()
    age = raw.get("age")
    return Player(
        id=pid,
        name=name or pid,
        pos=raw.get("position") or "",
        team=raw.get("team"),
        age=float(age) if age is not None else None,
        injury=raw.get("injury_status"),
        height=_int(raw.get("height")),
        weight=_int(raw.get("weight")),
        years_exp=_int(raw.get("years_exp")),
        injury_part=raw.get("injury_body_part"),
        birth_date=raw.get("birth_date"),
        depth=_int(raw.get("depth_chart_order")),
    )


def load_league_state(league_id: str, client: Client) -> LeagueState:
    base = f"{SLEEPER}/league/{league_id}"
    league = _require(client.get_json(base), ["season", "settings", "roster_positions", "scoring_settings"], base)
    rosters = client.get_json(f"{base}/rosters")
    users = {u["user_id"]: u for u in client.get_json(f"{base}/users")}
    traded = client.get_json(f"{base}/traded_picks")
    nfl_state = _require(client.get_json(f"{SLEEPER}/state/nfl"), ["week", "season"], f"{SLEEPER}/state/nfl")
    raw_players = client.get_json(f"{SLEEPER}/players/nfl", max_age_s=86400)

    settings = league["settings"]
    season = int(league["season"])
    playoff_start = int(settings["playoff_week_start"])
    last_scored = int(settings.get("last_scored_leg") or 0)
    current_week = int(nfl_state["week"]) if str(nfl_state["season"]) == str(season) else playoff_start + 3

    teams: dict[int, Team] = {}
    for r in rosters:
        s = r["settings"]
        u = users.get(r.get("owner_id"), {})
        meta = u.get("metadata") or {}
        teams[r["roster_id"]] = Team(
            roster_id=r["roster_id"],
            name=meta.get("team_name") or u.get("display_name") or f"Team {r['roster_id']}",
            owner=u.get("display_name") or "",
            division=int(s.get("division") or 0),
            players=list(r.get("players") or []),
            taxi=set(r.get("taxi") or []),
            reserve=set(r.get("reserve") or []),
            wins=s.get("wins", 0) + 0.5 * s.get("ties", 0),
            losses=s.get("losses", 0),
            pf=s.get("fpts", 0) + s.get("fpts_decimal", 0) / 100,
        )

    rostered = {p for t in teams.values() for p in t.players}
    players = {pid: _player(pid, raw_players[pid]) for pid in rostered if pid in raw_players}

    seasons = range(season + 1, season + 1 + PICK_YEARS_AHEAD)
    rounds = range(1, int(settings.get("draft_rounds") or 4) + 1)
    owner_of = {Pick(s, rd, rid): rid for s in seasons for rd in rounds for rid in teams}
    for t in traded:
        pk = Pick(int(t["season"]), int(t["round"]), int(t["roster_id"]))
        if pk in owner_of:
            owner_of[pk] = int(t["owner_id"])
    picks: dict[int, list[Pick]] = {rid: [] for rid in teams}
    for pk, owner in sorted(owner_of.items(), key=lambda kv: (kv[0].season, kv[0].round, kv[0].original_roster_id)):
        picks[owner].append(pk)

    schedule: dict[int, list[tuple[int, int]]] = {}
    for week in range(last_scored + 1, playoff_start):
        by_id: dict[int, list[int]] = {}
        for m in client.get_json(f"{base}/matchups/{week}"):
            if m.get("matchup_id") is not None:
                by_id.setdefault(m["matchup_id"], []).append(m["roster_id"])
        schedule[week] = [tuple(v) for _, v in sorted(by_id.items()) if len(v) == 2]

    return LeagueState(
        league_id=league_id,
        season=season,
        current_week=current_week,
        last_scored_week=last_scored,
        playoff_start=playoff_start,
        slots=[s for s in league["roster_positions"] if s != "BN"],
        roster_size=len(league["roster_positions"]),
        scoring={k: float(v) for k, v in league["scoring_settings"].items()},
        teams=teams,
        players=players,
        picks=picks,
        schedule=schedule,
        league_type=int(settings.get("type") or 0),
        n_teams=int(league.get("total_rosters") or len(teams)),
        playoff_teams=int(settings.get("playoff_teams") or 6),
    )


def load_bracket(league_id: str, client: Client) -> list[dict]:
    """Sleeper's winners bracket ([] before it exists, on an unexpected shape, or if Sleeper can't be
    reached: picks then fall back to standings tiers instead of the page failing to load)."""
    try:
        data = client.get_json(f"{SLEEPER}/league/{league_id}/winners_bracket")
    except DataError:
        return []
    return data if isinstance(data, list) else []


def bracket_slot_odds(state: LeagueState, bracket: list[dict], rule: str = "record",
                      lottery=None) -> dict[int, tuple[float, ...]]:
    """Next rookie draft slot odds once the regular season is over: non-playoff teams by final standings
    (exact), playoff teams by the rounds decided so far; teams whose finish is still open are spread evenly
    over the slots left. {} if the bracket isn't usable."""
    from dynasty.playoffs import nonplayoff_slot_odds, order_nonplayoff, seed_playoffs

    main = [g for g in bracket if g.get("p") in (None, 1)]  # placement games (3rd, 5th) don't set the order
    in_bracket = {g[k] for g in main for k in ("t1", "t2") if g.get(k) is not None}
    if len(in_bracket) != state.playoff_teams:
        return {}
    t = state.teams.values()
    wins, pf = {x.roster_id: x.wins for x in t}, {x.roster_id: x.pf for x in t}
    standings = seed_playoffs(wins, pf, {x.roster_id: x.division for x in t}, n_seeds=len(state.teams))
    seeds = [r for r in standings if r in in_bracket]
    n = state.n_teams
    order = order_nonplayoff([r for r in state.teams if r not in in_bracket], wins, pf, rule)
    open_teams = list(in_bracket)
    for rnd in sorted({g["r"] for g in main}):
        games = [g for g in main if g["r"] == rnd]
        if any(g.get("w") is None for g in games):
            break
        losers = sorted((g["l"] for g in games), key=lambda r: -seeds.index(r))
        order += losers
        open_teams = [r for r in open_teams if r not in losers]
        if rnd == max(g["r"] for g in main):
            order += [g["w"] for g in games]
            open_teams = []
    out: dict[int, tuple[float, ...]] = {}
    lottery_rows = nonplayoff_slot_odds(order[:n - len(in_bracket)], lottery)
    for i, rid in enumerate(order):
        row = lottery_rows.get(rid)
        out[rid] = tuple(row + [0.0] * (n - len(row))) if row else tuple(1.0 if s == i else 0.0 for s in range(n))
    spread = 1.0 / len(open_teams) if open_teams else 0.0
    for rid in open_teams:
        out[rid] = tuple(spread if s >= len(order) else 0.0 for s in range(n))
    return out
