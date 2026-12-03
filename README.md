# Abe

*Honest trades for your dynasty league.*

Abe is a trade tool for a Sleeper dynasty league. He shows how a proposed
trade changes your playoff and title odds this season (via Monte Carlo
simulation) next to the change in dynasty value (FantasyCalc), and only calls
a deal worth proposing when it helps you and is fair to the other team.

## Setup

Install [uv](https://docs.astral.sh/uv/), then tell the tool which league and
team are yours (add these to `~/.zshrc` so they stick):

```bash
export DYNASTY_LEAGUE_ID=<your Sleeper league id>
export DYNASTY_TEAM=<your roster id, team name or Sleeper username>
```

## Use

```bash
uv run dynasty web      # trade workspace in your browser (localhost only)
uv run dynasty odds
uv run dynasty trade --give "2028 1st" --get "Some Player" --with 11
```

The web workspace has a player board (search, filters, dart-throw flag), a
player profile drawer (season stats, rest-of-season projection, schedule,
size percentiles, games-missed history, value trend) and a live trade panel
(fairness within ±10%, recommendation, call-outs, title/playoff odds).

Test fixtures are real Sleeper API responses with team names, usernames and
ids replaced by placeholders.

**How to use it:** [docs/USAGE.md](docs/USAGE.md). **What's next:** [docs/ROADMAP.md](docs/ROADMAP.md).

Design: `docs/superpowers/specs/`. Plan: `docs/superpowers/plans/`.
