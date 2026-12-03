# Pick projections — design

Date: 2026-12-03. Owner picked approach A, odds-weighted tiers.

## Why
FantasyCalc values next year's picks by tier (2027 1st Early ≈ 5,160, Mid ≈
3,400, Late ≈ 2,660). Today Abe picks the tier from the *current* record
(`values._tier`: wins, then points-for). That has two problems:

- **Cliffs:** a team one win from the Early/Mid line changes a pick's value
  by about 50% in one week.
- **Wrong order for playoff teams:** in a linear rookie draft the playoff
  teams pick last, by how far they went, with the champion last. The current
  ranking can't see that.

The season simulation already plays out the rest of the regular season and
the bracket. It can say where each team's pick will likely land and give the
pick a value weighted by those odds. Every number still comes from
FantasyCalc, in keeping with "every recommendation shows its reason".

## Goals
- Next season's picks (`season + 1`) are worth the odds-weighted blend of
  FantasyCalc's Early/Mid/Late values, and show a likely slot range
  ("likely 1.03–1.06").
- The draft order follows the league: non-playoff teams pick first, then
  playoff teams by playoff finish, champion last. The rule for the
  non-playoff picks is a setting.
- Once the order is known (during and after the playoffs), Abe uses the
  real results, not the simulation.

## Non-goals
- Picks two or more seasons out keep FantasyCalc's flat value. A team's
  finish that far ahead can't be predicted with any honesty.
- A trade doesn't re-value picks. Values come from the pre-trade
  simulation, as now (`workspace._benefit_of` assumes a trade changes no
  asset's value). Trading away your stud doesn't make your own pick look
  better.
- No per-slot value curve (approach B): Abe doesn't invent values that
  FantasyCalc doesn't publish.
- No toilet bowl. It doesn't decide the order in the owner's league.

## Anti-goals
- Nothing about the owner's league is committed (the repo is public). The
  order comes from Sleeper settings and a generic setting.
- A pick never shows a confident slot that the data doesn't support.

## Approaches considered
- **A. Odds-weighted tiers (picked).** Blend the three tier values by the
  chance of landing in each tier. Smooth, and uses only FantasyCalc numbers.
- **B. Per-slot values.** Interpolate a value for each slot (1.01 > 1.04).
  More precise, but it invents numbers. Rejected for that reason.
- **C. Fix the order only.** Keep one tier per pick. Least work, but keeps
  the cliffs.

## The draft order
For a league with `n` teams and `k` playoff teams (from Sleeper settings,
`playoff_teams`):

- **Slots 1 … n−k (non-playoff teams):** ordered by the `nonplayoff_order`
  setting. Default `"record"`: fewest wins first, ties to lower
  points-for. A second value, `"points"` (lowest points-for first), covers
  leagues that order by points. The owner's league rule for these slots is
  still unconfirmed, so this is a setting and not a constant.
- **Slots n−k+1 … n (playoff teams):** by playoff finish, champion last
  (slot n), runner-up n−1, then losers of each earlier round, earliest
  round first. Teams that went out in the same round are ordered by seed:
  the better seed picks later.

Tiers follow the existing rule: slot rank `< n/3` is Early, `< 2n/3` Mid,
else Late. With 12 teams: 1–4 Early, 5–8 Mid, 9–12 Late.

## Where the odds come from, by phase
- **In season (regular season not finished):** `simulate` also records each
  team's draft slot in every simulated season, using the rule above and the
  simulated bracket. Per team: the probability of each tier, and the slot
  distribution.
- **During the playoffs:** the non-playoff slots are known from final
  standings. Playoff teams come from Sleeper's
  `/league/{id}/winners_bracket`. A playoff team's finish that isn't decided
  yet is spread evenly over the slots it can still land in.
- **After the championship:** every slot is exact (one tier at 100%).
- **Before the season / no projections:** fall back to today's
  record-based tier, labelled as "by current standings".

## How a pick's value is shown
- **Value:** `P(Early)·V_early + P(Mid)·V_mid + P(Late)·V_late`, from
  FantasyCalc's `"{season} {round} (Early|Mid|Late)"` names. If a tier name
  is missing, fall back to the flat `"{season} {round}"` value with today's
  warning.
- **Likely range:** the 10th to 90th percentile of the slot distribution,
  as `round.slot`, e.g. "likely 1.03–1.06". When the slot is known: "1.04".
  The round is the pick's own round; the slot is the same in every round
  (linear draft).
- **Where:** pick dropdowns (`Workspace.picks`), trade panel give/get rows,
  league map pick totals, trade finder and share card (all through
  `pick_value`), and `dynasty trade` in the CLI. A definition hover on the
  pick label explains the blend: "55% Early, 45% Mid → 4,370".

## Waiting for a pick to pay off (Long-term only)
The owner's point: a pick is a player who helps years from now (a 3rd-round
rookie may not contribute for 3–4 seasons). FantasyCalc already prices some
of the wait (today a 2028 1st is about 21% below a 2027 1st), but from a
team that wants to win in the next few years, picks are worth less still.
The owner chose to apply that only to Abe's own judgment, not to fairness.

- **Discount:** when Abe decides whether a Long-term deal helps the owner
  (`_benefit_of` and `evaluate`, the `value_delta` behind
  `insights._benefit`), each pick counts at `0.9 ** years`, with
  `years = pick.season − state.season` (next year's pick 90%, the one after
  81%, then 73%). Constant `PICK_YEAR_DISCOUNT = 0.10`.
- **Not discounted:** the fairness bar, the counter and lopsided fixes, the
  values shown next to assets, the league map, and the share card. All of
  these stay at market value, so Abe never asks a partner for more than a
  fair deal.
- **Win-now:** unchanged. Picks already add nothing to title odds or
  starter points.
- **Shown reason:** when the trade has picks, the Long-term reason says so,
  e.g. "gains 310 dynasty value (picks counted 10% less per year until
  they're drafted)".
- **Trade finder:** Long-term packages are ranked by the same discounted
  value change, so it stops favouring far-off picks as filler.

## Constraints
- The bracket logic in `simulate` assumes 6 playoff teams (two byes). Slots
  for playoff teams use the same bracket. Other bracket sizes keep today's
  `SeasonOver`-style limits; draft slots for them fall back to
  record-based tiers.
- Pick odds come from the base simulation (`ws.base_odds`, `SIMS` seasons),
  so they add no extra simulation runs.
- `pick_value(pick, values, state)` keeps its signature for callers without
  odds. Odds are passed in as an optional argument.

## Settings
- `nonplayoff_order`: `"record"` (default) or `"points"`, saved per league
  in `~/.abe/settings.json`. An env var `DYNASTY_NONPLAYOFF_ORDER` overrides
  it, as with the league and team.

## Tests
- Slot assignment from given wins, points-for, seeds and bracket results
  (pure function): non-playoff order for both settings, same-round losers
  by seed, champion last.
- Tier boundaries for 10, 12 and 14 teams.
- Blend math, and the fallback when a tier name is missing.
- The playoffs phase from a `winners_bracket` fixture (anonymized like the
  other fixtures): settled slots exact, open ones spread evenly.
- Long-term discount: a give-a-player-for-a-far-pick deal that's
  value-positive at market value but negative once discounted is a Pass,
  while fairness for the same deal is unchanged.
- Simulation: tier probabilities for each team sum to 1, and a team with
  0% playoff odds never lands in a playoff slot.

## Left to the builder
- Exact function names and where the slot logic lives (`playoffs.py` fits).
- How the slot distribution is stored on `Odds` or alongside it.
- The wording of the hover text, within the meaning above.

## Calls made by Claude
- The default non-playoff order is reverse record, ties to lower points-for.
- Same-round playoff losers are ordered by seed, better seed later.
- The likely range is the 10th–90th percentile.
- The 10% discount compounds per year and counts next year's pick as one
  year away.
- During the playoffs, an undecided finish is spread evenly over possible
  slots rather than simulated.
