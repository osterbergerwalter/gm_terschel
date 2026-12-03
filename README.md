# dynasty-model

A terminal tool for a Sleeper dynasty league that shows how a proposed trade
changes a team's playoff and title odds this season (via Monte Carlo
simulation) next to the change in dynasty value (FantasyCalc).

```bash
uv run dynasty odds
uv run dynasty trade --give "2028 1st" --get "Mike Evans" --with 11
```

Design: `docs/superpowers/specs/`. Plan: `docs/superpowers/plans/`.
