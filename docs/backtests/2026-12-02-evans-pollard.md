# Back-test: Evans + Pollard for a 2028 1st (Dec 1, 2026)

Run 2026-12-02, after week 12 (weeks 13–14 and the playoffs still to play),
10,000 simulations, projection error fitted from weeks 1–12
(QB 7.6, RB 6.8, WR 6.6, TE 6.6, K 4.6 points per player-week).

The trade already went through, so the command *undoes* it. Read the
Team 5' "Change" column with the sign flipped to see what the trade did.

```
uv run dynasty trade --give "Mike Evans" --give "Tony Pollard" --get "2028 1st (5)" --with 11
```

```
                  Team 5                   
┏━━━━━━━━━━━━━━━━━━━━━┳━━━━━━━━┳━━━━━━━━┳━━━━━━━━┓
┃                     ┃ Before ┃  After ┃ Change ┃
┡━━━━━━━━━━━━━━━━━━━━━╇━━━━━━━━╇━━━━━━━━╇━━━━━━━━┩
│ Playoff odds        │ 100.0% │ 100.0% │  +0.0% │
│ Title odds          │   9.8% │   4.2% │  -5.6% │
│ Proj pts/wk (start) │  157.3 │  148.2 │   -9.1 │
│ Dynasty value       │ 68,544 │ 66,597 │ -1,947 │
└─────────────────────┴────────┴────────┴────────┘
                  manager11                   
┏━━━━━━━━━━━━━━━━━━━━━┳━━━━━━━━┳━━━━━━━━┳━━━━━━━━┓
┃                     ┃ Before ┃  After ┃ Change ┃
┡━━━━━━━━━━━━━━━━━━━━━╇━━━━━━━━╇━━━━━━━━╇━━━━━━━━┩
│ Playoff odds        │  76.3% │  80.7% │  +4.4% │
│ Title odds          │   3.0% │   5.6% │  +2.6% │
│ Proj pts/wk (start) │  148.7 │  155.4 │   +6.7 │
│ Dynasty value       │ 77,320 │ 79,267 │ +1,947 │
└─────────────────────┴────────┴────────┴────────┘
10,000 simulations · Seeding: 4 division winners (by wins, then points for), then 2 wildcards.
Values: FantasyCalc (dynasty, superflex, 12 teams, PPR)
```

## Read

- **Title odds: about 4.2% → 9.8%.** The trade more than doubled the
  Team 5' championship odds, mostly through +9.1 projected starter points
  per week. Playoff odds were already ~100% either way.
- **Dynasty value went *up* ~1,950** by FantasyCalc: Evans + Pollard are valued
  above a 2028 1st, which matches KTC liking the deal at the time.
- manager11's title odds fell (5.6% → 3.0%), so the trade also weakened a
  likely playoff opponent.
- Verdict from the model: a good win-now trade that didn't cost dynasty value
  on paper.

Caveats: projection error is the same size for every player at a position,
and the 2028 1st is valued generically (no early/mid/late yet).
