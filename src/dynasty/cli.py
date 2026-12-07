"""Terminal commands: `dynasty odds` and `dynasty trade`."""

from __future__ import annotations

from pathlib import Path

import typer
from rich.console import Console
from rich.table import Table

from dynasty.client import Client, DataError
from dynasty.league import LeagueState, bracket_slot_odds, load_bracket, load_league_state
from dynasty.lineup import optimal_lineup
from dynasty.projections import NoProjections, fit_residual_sd, last_season_ppg, weekly_projections
from dynasty.simulate import Odds, SeasonOver, in_season, remaining_weeks, simulate
from dynasty.trade import AmbiguousName, Trade, apply_trade, find_team, parse_asset
from dynasty.settings import draft_lottery, nonplayoff_order
from dynasty.values import describe, load_values, pick_blend, pick_name, pick_note, pick_value, roster_value, value_settings

LEAGUE_ENV = "DYNASTY_LEAGUE_ID"
TEAM_ENV = "DYNASTY_TEAM"
SEEDING_NOTE = "Seeding: 4 division winners (by wins, then points for), then 2 wildcards."

app = typer.Typer(add_completion=False, no_args_is_help=True, help="Dynasty trade evaluator for a Sleeper league.")
console = Console()


def make_client(refresh: bool) -> Client:
    from dynasty.settings import cache_dir

    return Client(cache_dir=cache_dir(), refresh=refresh)


def _run_sim(state: LeagueState, client):
    """Projections + variance from the real league, shared by before/after runs (same random draws)."""
    proj = weekly_projections(state, remaining_weeks(state), client)
    sd = fit_residual_sd(state, list(range(1, state.last_scored_week + 1)), client)
    return proj, sd


def _why_no_odds(state: LeagueState) -> str:
    if state.current_week <= state.playoff_start + 2:
        return "Playoffs under way: v1 doesn't simulate a bracket that has already started."
    return "Offseason: title odds need next season's projections, which aren't available yet."


def _pct(x: float) -> str:
    return f"{x:.1%}"


def _signed_pct(x: float) -> str:
    return f"{x * 100:+.1f}%"


@app.command()
def odds(league: str = typer.Option(..., envvar=LEAGUE_ENV, help=f"Sleeper league id (or set {LEAGUE_ENV})"),
         sims: int = typer.Option(10_000, help="Number of simulated seasons"),
         refresh: bool = typer.Option(False, help="Ignore cached data")):
    """Playoff and title odds for every team."""
    client = make_client(refresh)
    state = load_league_state(league, client)
    if not in_season(state):
        console.print(f"Odds unavailable. {_why_no_odds(state)}")
        raise typer.Exit(0)
    try:
        proj, sd = _run_sim(state, client)
    except NoProjections as e:
        console.print(f"Odds unavailable: Sleeper projections are missing ({e}).")
        raise typer.Exit(0)
    result = simulate(state, proj, sd, n=sims)
    table = Table(title=f"Odds after week {state.last_scored_week} ({sims:,} simulations)")
    for c in ("Team", "Record", "Playoffs", "Title", "Proj pts/wk"):
        table.add_column(c, justify="left" if c == "Team" else "right")
    for rid, o in sorted(result.items(), key=lambda kv: (-kv[1].title, -kv[1].playoffs)):
        t = state.teams[rid]
        table.add_row(t.name, f"{t.wins:g}-{t.losses}", _pct(o.playoffs), _pct(o.title), f"{o.proj_ppw:.1f}")
    console.print(table)
    console.print(SEEDING_NOTE)


def _parse_all(texts: list[str], owner: int, state: LeagueState):
    out = []
    for text in texts:
        try:
            out.append(parse_asset(text, owner, state))
        except AmbiguousName as e:
            if not e.candidates:
                console.print(f"[red]No player like '{text}' on {state.teams[owner].name}.[/red]")
                raise typer.Exit(1)
            for i, name in enumerate(e.candidates, 1):
                console.print(f"  {i}. {name}")
            n = len(e.candidates)
            while not 1 <= (choice := typer.prompt(f"Which player did you mean by '{text}'? (1-{n})", type=int)) <= n:
                console.print(f"{choice} is not in the range 1-{n}.")
            out.append(e.ids[choice - 1])
        except ValueError as e:
            console.print(f"[red]{e}[/red]")
            raise typer.Exit(1)
    return out


def _starter_ppg(state: LeagueState, rid: int, ppg: dict[str, float]) -> float:
    team = state.teams[rid]
    cands = [(p, state.players[p].pos, ppg.get(p, 0.0)) for p in team.players if p in state.players]
    return sum(ppg.get(p, 0.0) for p in optimal_lineup(cands, state.slots) if p)


@app.command()
def trade(give: list[str] = typer.Option([], "--give", help="Asset you give (player name or pick like '2028 1st' or '2027 3rd (7)')"),
          get: list[str] = typer.Option([], "--get", help="Asset you get"),
          with_: str = typer.Option(..., "--with", help="Other team: roster id, team name or owner"),
          team: str = typer.Option(..., envvar=TEAM_ENV, help=f"Your team: roster id, team name or owner (or set {TEAM_ENV})"),
          league: str = typer.Option(..., envvar=LEAGUE_ENV, help=f"Sleeper league id (or set {LEAGUE_ENV})"),
          sims: int = typer.Option(10_000, help="Number of simulated seasons"),
          refresh: bool = typer.Option(False, help="Ignore cached data")):
    """How a trade changes both teams' odds and dynasty value."""
    client = make_client(refresh)
    state = load_league_state(league, client)
    try:
        me, other = find_team(team, state), find_team(with_, state)
    except ValueError as e:
        console.print(f"[red]{e}[/red]")
        raise typer.Exit(1)
    deal = Trade(me, other, _parse_all(give, me, state), _parse_all(get, other, state))
    after = apply_trade(state, deal)

    values = load_values(client, state)
    for pk in [a for a in deal.a_gives + deal.b_gives if not isinstance(a, str)]:
        _, warning = pick_value(pk, values, state)
        if warning:
            console.print(f"[yellow]{warning}[/yellow]")

    rows: dict[int, list[tuple[str, str, str, str]]] = {me: [], other: []}
    footer = _why_no_odds(state)
    proj, pick_odds = None, {}
    if in_season(state):
        try:
            proj, sd = _run_sim(state, client)
        except NoProjections as e:
            footer = f"Title odds unavailable: Sleeper projections are missing ({e})."
    if proj is not None:
        rule = nonplayoff_order(league)
        before_o = simulate(state, proj, sd, n=sims, nonplayoff_rule=rule, lottery=draft_lottery(league))
        after_o = simulate(after, proj, sd, n=sims)
        pick_odds = {rid: o.draft_slots for rid, o in before_o.items()}
        for rid in rows:
            b, a = before_o[rid], after_o[rid]
            rows[rid] += [
                ("Playoff odds", _pct(b.playoffs), _pct(a.playoffs), _signed_pct(a.playoffs - b.playoffs)),
                ("Title odds", _pct(b.title), _pct(a.title), _signed_pct(a.title - b.title)),
                ("Proj pts/wk (start)", f"{b.proj_ppw:.1f}", f"{a.proj_ppw:.1f}", f"{a.proj_ppw - b.proj_ppw:+.1f}"),
            ]
        footer = f"{sims:,} simulations · {SEEDING_NOTE}"
    else:
        if state.last_scored_week >= state.regular_season_end:
            pick_odds = bracket_slot_odds(state, load_bracket(league, client), nonplayoff_order(league),
                                          draft_lottery(league))
        ppg = last_season_ppg(state, client)
        for rid in rows:
            b, a = _starter_ppg(state, rid, ppg), _starter_ppg(after, rid, ppg)
            rows[rid] += [
                ("Playoff odds", "unavailable", "unavailable", ""),
                ("Title odds", "unavailable", "unavailable", ""),
                ("Pts/game (latest season, starters)", f"{b:.1f}", f"{a:.1f}", f"{a - b:+.1f}"),
            ]
    for rid in rows:
        b, a = roster_value(rid, state, values, pick_odds), roster_value(rid, after, values, pick_odds)
        rows[rid].append(("Dynasty value", f"{b:,.0f}", f"{a:,.0f}", f"{a - b:+,.0f}"))

    for rid, lines in rows.items():
        table = Table(title=state.teams[rid].name)
        for c in ("", "Before", "After", "Change"):
            table.add_column(c, justify="left" if not c else "right")
        for line in lines:
            table.add_row(*line)
        console.print(table)
    for pk in [a for a in deal.a_gives + deal.b_gives if not isinstance(a, str)]:
        note = pick_note(pk, state, pick_odds)
        if note:
            blend = pick_blend(pk, values, state, pick_odds)
            console.print(f"{pick_name(pk)} ({state.teams[pk.original_roster_id].name}): {note}"
                          + (f" · {blend}" if blend else ""))
    console.print(f"{footer}\nValues: FantasyCalc ({describe(value_settings(state))})")


def main():  # pragma: no cover
    try:
        app()
    except DataError as e:
        console.print(f"[red]Data problem: {e}[/red]")
        raise SystemExit(1)




def load_workspace(league_id: str, roster_id: int, refresh: bool = False):
    from dynasty.workspace import Workspace

    return Workspace.load(league_id, int(roster_id), make_client(refresh), nonplayoff_order(league_id),
                          draft_lottery(league_id))


def free_port(start: int, tries: int = 20) -> int:
    """First port from `start` upward that nothing on this computer is listening on."""
    import socket

    for port in range(start, start + tries):
        with socket.socket() as s:
            try:
                s.bind(("127.0.0.1", port))
            except OSError:
                continue
            return port
    raise SystemExit(f"No free port between {start} and {start + tries - 1}.")


def _serve(league: str | None, team: str | None, port: int, open_browser: bool, refresh: bool) -> None:
    """Load the league (options/env, else the saved choice) and run the page; with no league, open the start screen."""
    import webbrowser

    import uvicorn

    from dynasty.settings import load_settings
    from dynasty.web.app import create_app

    ws, choice, error = None, None, None
    if league and team:
        client = make_client(refresh)
        try:
            state = load_league_state(league, client)
            choice = (league, find_team(team, state))
        except (DataError, ValueError) as e:
            console.print(f"[red]{e}[/red]")
            raise typer.Exit(1)
    elif (saved := load_settings()).get("league_id") and saved.get("roster_id"):
        choice = (str(saved["league_id"]), int(saved["roster_id"]))
    if choice:
        console.print("Loading league data (first run takes ~20 s while it downloads)…")
        try:
            ws = load_workspace(*choice, refresh=refresh)
        except Exception as e:  # any failure on a saved league falls back to the start screen
            if league and team:
                console.print(f"[red]{e}[/red]")
                raise typer.Exit(1)
            error, choice = f"Couldn't load your saved league ({e}). Pick it again below.", None
    app_ = create_app(ws, loader=load_workspace, error=error, choice=choice)
    port = free_port(port)
    url = f"http://127.0.0.1:{port}/"
    console.print(f"Abe is running at {url}  (Ctrl+C to stop)")
    if open_browser:
        webbrowser.open(url)
    uvicorn.run(app_, host="127.0.0.1", port=port, log_level="warning")


@app.command()
def web(league: str = typer.Option(None, envvar=LEAGUE_ENV, help=f"Sleeper league id (or set {LEAGUE_ENV})"),
        team: str = typer.Option(None, envvar=TEAM_ENV, help=f"Your team (or set {TEAM_ENV})"),
        port: int = typer.Option(8765, help="Local port (the next free one is used if it's busy)"),
        open_browser: bool = typer.Option(True, "--open/--no-open", help="Open the browser"),
        refresh: bool = typer.Option(False, help="Ignore cached data")):
    """Open Abe in your browser (runs on this computer only)."""
    _serve(league, team, port, open_browser, refresh)


abe_app = typer.Typer(add_completion=False, help="Abe: an honest trade tool for your Sleeper league.")


@abe_app.command()
def abe(league: str = typer.Option(None, envvar=LEAGUE_ENV, help="Sleeper league id (optional: Abe asks otherwise)"),
        team: str = typer.Option(None, envvar=TEAM_ENV, help="Your team (optional: Abe asks otherwise)"),
        port: int = typer.Option(8765, help="Local port (the next free one is used if it's busy)"),
        open_browser: bool = typer.Option(True, "--open/--no-open", help="Open the browser"),
        refresh: bool = typer.Option(False, help="Ignore cached data")):
    """Open Abe in your browser. The first time, it asks for your Sleeper username and league."""
    _serve(league, team, port, open_browser, refresh)


def abe_main() -> None:  # pragma: no cover
    abe_app()
