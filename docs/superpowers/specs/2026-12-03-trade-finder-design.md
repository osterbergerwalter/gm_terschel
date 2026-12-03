# Trade finder — short design

Date: 2026-12-03. Owner picked approach C ("do C"): A first, then B on top.

## Why
Abe grades trades the owner already thought of. The finder builds fair offers
for them, in keeping with "I don't want to scam teams": every suggestion is
inside the fairness band, and suggestions that don't help the owner are not
shown.

## What
**A. "Find offers" for players you want.** From a player's drawer (any player
on another team), or from the trade panel when "You get" has players, Abe
lists up to 5 packages of 1–3 of the owner's assets (players and picks) that
are fair for what they'd get and that help the owner in the current mode.
Each has **Load**, which fills "You give" and runs the normal evaluation.

**B. "I need a …" finder.** In the trade panel: pick QB, RB, WR or TE, press
**Find**. Abe looks at every other team's players at that position who would
improve the owner's lineup, pairs each with its best package from A, and
lists up to 8 deals. Each has **Load** (sets partner, get and give).

## Rules
- **Fair:** `insights.fairness(give, get).fair` (within `FAIR_BAND`, 10%).
- **Helps the owner:** same test as the verdict, `insights._benefit` (title
  odds in Win-now in season, starter ppg in the offseason, value and age in
  Long-term). Packages that fail it are dropped. If none are left, the
  response says so ("No fair package helps you here") instead of padding.
- **Win-now keeps your starters:** in Win-now, the owner's current starters
  (by `starter_points`) are never offered. Long-term may offer anyone.
- **Ranking:** best benefit first (title-odds change / ppg change / value
  change); ties go to fewer pieces, then to packages that fill a position the
  partner is thin at (`_weak_positions`), shown as "fills their need".
- **B's "improves your lineup":** in Win-now, the target's rest-of-season
  ppg (last-season ppg offseason) beats the owner's worst starter at that
  position; in Long-term, the target's value beats the owner's best player
  at that position or they're 2+ years younger with ≥ 80% of the value.

## Calls made by Claude
- Search is brute force over combinations of the owner's assets worth
  between 5% and 110% of the target total (keeps it to a few thousand
  combos); the 20 closest-to-even fair combos get a full odds simulation.
  Measured: 3,000 simulated seasons take ~0.04 s, so this stays under ~2 s.
- B scores up to 12 targets, with 1,000-season simulations, aiming at ~3 s.
- One partner per package (Abe's trades are two-team).
- Picks count at their usual pick value; redraft leagues have no pick values,
  so picks with value 0 are left out of packages.

## Non-goals
- Multi-team trades; asking the partner for extra pieces; any automatic
  posting to Sleeper.
