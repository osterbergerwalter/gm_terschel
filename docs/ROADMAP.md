# Roadmap: proposed next steps

Status as of 2026-12-02. Nothing here is started; each item is a proposal to
discuss before building. Bigger items get their own design and plan in
`docs/superpowers/`, as the first two milestones did.

## Done so far

- **Trade evaluator (CLI):** `dynasty odds` and `dynasty trade`. Monte Carlo
  playoff and title odds with the league's scoring and seeding, next to the
  change in FantasyCalc dynasty value.
- **Trade workspace, milestone 1 (web):** `dynasty web`. Player board, profile
  drawer, live trade panel with fairness, recommendation, call-outs and odds.
  See [USAGE.md](USAGE.md).

- **Trade tool polish:** Trade Tool label and TE-premium tag, multi-select
  positions with FLEX and SUPER FLEX, a playoff points column, playoff
  opponents and a tough-playoff-schedule call-out, usage percentiles, and
  equal-value players in the profile.

- **Fun extras:** Abe's name and logo, player headshots, the league map, the
  shareable trade card, and Abe's one-liners.

- **Trade finder:** "Find offers" (fair packages from your roster for the
  players you want) and "I need a …" (upgrades at a position across the
  league, each with a fair package). See
  `superpowers/specs/2026-12-03-trade-finder-design.md`.

- **Pick projections:** next season's picks valued by the odds of landing
  Early, Mid or Late (simulation in season, real bracket once the playoffs
  start), with a likely slot range, and picks counted 10% less per year in
  Long-term judgment. See `superpowers/specs/2026-12-03-pick-projections-design.md`.

- **Warren (waiver wire):** a tab of free agents worth a roster spot:
  handcuffs (yours first, with title odds), young WRs getting play, dart
  throws, kickers, and a suggested drop. See
  `superpowers/specs/2026-12-03-warren-waiver-wire-design.md`.

## Next up

### 1. Trade workspace milestone 2: alternatives
Already designed (see `specs/2026-12-02-trade-workspace-design.md`); it needs a plan.
Suggested packages are done (the trade finder); similar players are left.

- **Similar players** in the profile drawer: up to 5 players on other teams at
  the same position, closest by value, rest-of-season points per game and
  age, each with **+ get**. Answers "if not him, who else?"
- ~~**Suggested packages**~~: done as the trade finder's **Find offers**.
  Open question: Long-term offers are ranked by value gained, which is tiny
  for any fair deal (+15 to +60); ranking by age gained, or requiring a
  minimum gain, may read better.

### 2. Polish from the milestone 1 review
These are small fixes, best done together in one pass:

- **Counter suggestions** can also suggest removing one of your own assets,
  not only asking them to add.
- Make the fairness bar and the recommendation agree when both sides are
  worth 0.
- Clearer errors: duplicate assets, a pick owned by a third team, a failed
  Refresh (show "couldn't reach Sleeper" instead of a 500 error).
- Drop trade assets that moved teams after a Refresh.
- Label the injury section "games missed", and stop saying "by projection"
  in the offseason.
- Reject unknown mode values. Base the "thin at a position" cutoff on the
  league's team count, not a fixed 12.
- Hardening for the local server: only answer requests addressed to
  localhost, add an integrity hash to the chart library (or bundle it), and
  escape every field shown on the page.
- Tests: tighten the fair-trade test, and add workspace tests for get-only
  trades, players with no games, and 0-vs-0 trades.

## Ideas for the offseason

Not designed yet. Roughly in order of how much they'd help a contender in
a dynasty league:

1. **TE premium and kicker values.** FantasyCalc values ignore the league's
   TE bonus and rate every kicker 0. Look for a TE-premium value source (or
   adjust TE values by the extra points they score), and give kickers a value
   from points over a replacement-level kicker.

2. **Rookie draft helper.** Rank incoming rookies by FantasyCalc value plus
   draft capital and size, apply the dart-throw lens, and show what each of
   your picks is likely to land.
3. **Second value source.** Show KeepTradeCut (or another market) next to
   FantasyCalc and flag big disagreements, since those are where trades get
   made.
4. **Roster window view.** Your team's value and age by position over the next
   3 seasons, to see when the contending window closes and what to buy or
   sell ahead of it.
5. **Back-tests.** Replay past league trades: did the tool's recommendation
   match how they turned out? This calibrates the +1 point title-odds bar and
   the 10% fairness band. (One worked example is in `backtests/`.)
6. **Athletic testing.** Add 40 time, size and RAS-style scores to the
   physical profile once there's a reliable free source.
7. **Notifications.** A weekly note on market movers among your players and
   targets (value trend at or past ±5%).

## Ground rules that carry forward

- The repo is public. No league id, team names, usernames or ids are
  committed. Fixtures stay anonymized, and league settings come from
  environment variables.
- Aim for fair deals: the tool never presents a lopsided deal in your favour
  as a good one.
- Every recommendation shows its reason.
