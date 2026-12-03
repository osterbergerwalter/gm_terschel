# dynasty-model

A terminal tool for a Sleeper dynasty league that shows how a proposed trade
changes a team's playoff and title odds this season (via Monte Carlo
simulation) next to the change in dynasty value (FantasyCalc).

## Setup

Install [uv](https://docs.astral.sh/uv/), then tell the tool which league and
team are yours (add these to `~/.zshrc` so they stick):

```bash
export DYNASTY_LEAGUE_ID=<your Sleeper league id>
export DYNASTY_TEAM=<your roster id, team name or Sleeper username>
```

## Use

```bash
uv run dynasty odds
uv run dynasty trade --give "2028 1st" --get "Some Player" --with 11
```

Test fixtures are real Sleeper API responses with team names, usernames and
ids replaced by placeholders.

Design: `docs/superpowers/specs/`. Plan: `docs/superpowers/plans/`.
