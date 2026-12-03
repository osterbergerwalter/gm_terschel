# Dynasty Trade Evaluator — Design

Date: 2026-12-02
League: Example's Dynasty (Sleeper league `100000000000000000`)
Owner's team: Team 5 (roster_id 5, user `manager5`)

## Why

The owner runs a contending dynasty team that has traded away most of its
2027–2028 early picks to win now. Trades are their main lever. Today they use
KeepTradeCut as a market reference and judgment for the rest.

The gap showed up in the Dec 1, 2026 trade (2028 1st for Mike Evans + Tony
Pollard). KTC said the price was fair, but the question that actually drove the
decision was: **"How much does this help my playoff / championship odds?"**
Nothing answered that, so it was a gut call. The deal also grew through
negotiation (started as "Pollard for a few picks"), so the tool should be quick
to re-run on variations of a deal.

## What it does

Given a proposed trade, report two numbers side by side:

1. **Win-now impact:** change in this team's odds of making the playoffs and
   winning the championship this season (with vs. without the trade).
2. **Long-term cost:** change in total dynasty value of the roster (players +
   picks), using market values adjusted for this league's format.

The owner weighs the two and decides. The tool does not say "accept/decline."

## Goals

- Answer "how much does this trade change my title odds?" with a number the
  owner trusts.
- Show the dynasty-value cost of the same trade next to it.
- Fast to re-run on deal variations during a negotiation (seconds, not minutes).
- Score players with **this league's** scoring (superflex, full PPR, +0.5 TE
  reception premium, etc.), not generic PPR.
- Work for any team in the league, so it can also show what a trade does for
  the other side (useful in negotiating).
- Be checkable: back-test against this season (e.g. the Evans/Pollard deal).

## Non-goals (for now)

- Our own dynasty valuation model (age curves etc.). Market values are the
  long-term input for v1; a custom model may come later.
- Rookie draft rankings, waiver/FAAB advice, start/sit advice.
- Making moves in Sleeper (the API is read-only anyway).
- A web UI. Terminal first.

## Anti-goals

- A confident-looking number built on hidden assumptions. Show the inputs that
  drive the result (projected points added per week, simulation count, value
  source) so the owner can judge it.
- Fragile scraping as a hard dependency.

## Constraints and facts about the data (verified 2026-12-02)

League settings (from `GET /v1/league/{id}`):
- 12 teams, 4 divisions. Lineup: QB, RB, RB, WR, WR, TE, FLEX, FLEX,
  SUPER_FLEX, K; 12 bench, 3 taxi, 3 IR.
- Scoring: rec 1.0, bonus_rec_te 0.5, pass_td 4, pass_yd 0.04, int -2,
  rush/rec yd 0.1, TDs 6, fum_lost -2, 2pt 2, plus kicker scoring. Full map is
  in `scoring_settings`; always read it from the API rather than hard-coding.
- Playoffs: 6 teams, start week 15, `playoff_week_start` = 15. Regular season
  ends week 14. Rookie draft 4 rounds; pick trading on.
- `previous_league_id` links to prior seasons.

Sources:
- **Sleeper public API** (no auth): league, rosters, users, matchups per week
  (future weeks include `matchup_id` pairings), `winners_bracket`,
  `traded_picks`, transactions per week, `/v1/players/nfl` (~15 MB; fetch at
  most once a day and cache), `/v1/state/nfl`.
- **Sleeper projections** (unofficial, undocumented):
  `https://api.sleeper.app/projections/nfl/{season}/{week}?season_type=regular&position[]=QB&...`
  Returns per-player projected **stat lines** (rec, rush_yd, ...), so we can
  score them with the league's scoring map. Works for 2026 week 14.
- **Sleeper stats** (unofficial): `https://api.sleeper.app/stats/nfl/{season}/{week}?...`
  Actual stat lines per player-week, same shape.
- **FantasyCalc** (public, free):
  `https://api.fantasycalc.com/values/current?isDynasty=true&numQbs=2&numTeams=12&ppr=1`
  Dynasty values adjusted for superflex/team count, includes draft picks
  (e.g. "2027 1st (Early)") and a `sleeperId` per player.
- KTC has no API; not used in v1.

Undocumented endpoints can change without notice, so everything fetched is
cached to disk with a timestamp, and the code fails loudly if a shape changes.

## Approaches considered

- **A. Season simulator + market values (chosen).** Weekly projections →
  Monte Carlo of remaining regular season and playoffs → title odds with vs.
  without the trade; long-term value from FantasyCalc. Answers the owner's
  actual question. Depends on outside projections.
- **B. Own dynasty value model first.** Most original, but a large project
  before it produces anything useful, and it doesn't answer the playoff-odds
  question.
- **C. Simple "points added per week" calculator.** Fast to build, but ignores
  scoring variance, schedule and bracket, which are what decide playoff odds.

Owner picked A.

## How it works

1. **Load** league, rosters, users, schedule (matchups for remaining weeks),
   bracket format, scoring settings, player DB. Cache to `data/cache/`.
2. **Project** each player for each remaining week (regular season + playoff
   weeks): Sleeper projected stat line × league scoring = projected points.
   Bye weeks and injured/out players project to 0 (use Sleeper's projection
   for that week, which already reflects byes; treat `injury_status` Out/IR as
   0 for the near-term weeks).
3. **Model variance.** Fit how far actual scores land from projections by
   position, using 2026 weeks 1–12 stats vs. the projections made for those
   weeks. v1: per-position normal distribution of (actual − projected), with
   simulated scores floored at 0 (builder may choose a better distribution if
   residuals are clearly skewed).
4. **Set lineups.** For each simulated week, each team starts its optimal
   lineup **by projection** (not by simulated outcome — a real manager can't see
   the future), respecting slots incl. SUPER_FLEX and FLEX eligibility. Taxi
   players can't start; IR players start only once projected again.
   Weeks already final use the real scores from Sleeper matchups; only
   unplayed weeks are simulated. A week in progress is treated as unplayed in
   v1.
5. **Simulate** N seasons (default 10,000): play remaining regular-season
   matchups, apply standings and tiebreakers (wins, then points for — check
   Sleeper's rule and document it), seed 6-team bracket (top 2 byes), play
   playoffs weeks 15–17. Record playoff and title outcomes per team.
   Seeding: `playoff_seed_type` is 0; the league has 4 divisions. Confirm
   against the live `winners_bracket` whether division winners get priority;
   until confirmed, seed by record then points for, and say so in the output.
6. **Trade = roster swap.** Apply the trade to copies of both rosters (players
   and picks), re-run the same simulation with the same random seed, and
   report the difference.
7. **Dynasty value.** Sum FantasyCalc values for each side's players and picks
   before and after. Map traded picks to FantasyCalc pick entries (year +
   round; use the "(Early/Mid/Late)" variant from projected finish if
   available, else the generic one). FantasyCalc lists picks for 2027–2029;
   2027 has Early/Mid/Late, later years only generic.

### Offseason behaviour

The owner is building for next season, and most dynasty trades happen in the
offseason, when there are no weekly projections. Sleeper's 2027 season
projections endpoint exists but is empty (placeholder values) as of today; it
fills in around the summer. So:

- **In season:** full win-now numbers from the weekly simulation.
- **Offseason, once season-long projections exist:** simulate next season from
  season projections spread across 17 weeks (no schedule detail needed early;
  use the real schedule once Sleeper publishes matchups).
- **Offseason before that:** show dynasty value change plus "projected points
  per week added" from last season's per-game production in league scoring,
  and clearly mark title odds as unavailable.

This season (weeks 13–17) is the test bed for the in-season simulator.

## Interface (v1)

Terminal command, something like:

```
dynasty trade --give "2028 1st" --get "Mike Evans" --get "Tony Pollard" --with 11
```

Output for both teams in the trade:

```
                     Before   After   Change
Playoff odds          88.1%   91.4%   +3.3%
Title odds            14.2%   18.9%   +4.7%
Proj pts/wk (start)   142.3   148.0   +5.7
Dynasty value        61,200  58,900   -2,300
```

Plus a `dynasty odds` command that prints current playoff/title odds for every
team (useful on its own, and a sanity check).

Player names are matched fuzzily against rosters; ambiguous names prompt for
a pick.

## Back-testing / success check

- The odds output for all 12 teams should look sane (top seeds high, eliminated
  teams near 0, totals sum to 100% title odds).
- Re-run the Dec 1 Evans/Pollard trade "as of" week 13 to see what it did to
  the Team 5' odds.
- Calibration (later): replay earlier weeks of 2026 with only data available
  then, compare predicted playoff odds to what happened.

## Tech

- Python 3.12+, managed with `uv`. `requests`/`httpx`, `numpy`, `pandas`,
  `typer` (CLI), `rich` (tables), `pytest`.
- Repo: `dynasty-model`, local at `~/Desktop/dynasty-model`, pushed to a new
  GitHub repo (GitHub CLI `gh` is not installed yet; set up in the plan).
- Works the same from the terminal or VS Code.

## Left to the builder

- Module layout, caching format, exact CLI flags.
- Variance distribution details, provided they're fit from real residuals.
- Kicker handling (simple: projected points, low variance).
- Tiebreak details once confirmed from Sleeper.

## Calls made by Claude (owner, please check)

- FantasyCalc instead of KTC for long-term values (has an API and league
  adjustments; KTC would need scraping).
- Sleeper's own projections as the weekly projection source.
- Lineups chosen by projection, not by outcome.
- Terminal tool first, no web page.
- 10,000 simulations by default.
- Offseason fallback as described above (no made-up title odds before
  season projections exist).
- The 2026 trade deadline (week 12) has passed, so this season the tool is
  for testing and "what if" only.
- Project lives at `~/Desktop/dynasty-model`.
