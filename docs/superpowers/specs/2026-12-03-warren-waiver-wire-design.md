# Warren — waiver wire design

Date: 2026-12-03. Owner picked approach A (a Warren tab) and "both kinds of
handcuff, mine first".

## Why
Abe grades trades; Warren finds bargains. When the owner goes to the waiver
wire they're looking for value: usually a **dart throw** (a cheap bet on
upside) or a **handcuff** they think is worth a roster spot. Today Abe can't
help, because it only loads rostered players. Warren, named after Warren
Buffett, is a value hunter in the same spirit as Abe: every suggestion shows
its reason, and nothing is dressed up as better than it is.

## Goals
- A **Warren** tab next to Players and League map listing unrostered
  players in four sections: **Handcuffs**, **Young WRs getting play**,
  **Dart throws** and **Kickers**, each player with a one-line reason.
- Handcuffs to the owner's own starters come first, then handcuffs to other
  teams' starters.
- A suggested drop, so the owner sees what each pickup costs.

## Non-goals (v1)
- FAAB bid advice, waiver priority, or placing claims in Sleeper (Abe never
  writes to Sleeper).
- Team defenses. A full "every free agent" board.
- WR/TE handcuffs (the existing `handcuff` label is RB depth 2 only).

## Anti-goals
- Padding the lists: if no free agent passes a rule, the section says so.
- Making the Players board or startup slower: free agents load only when the
  Warren tab is first opened.

## Approaches considered
- **A. Warren tab (picked).** Own tab and endpoint, lazy load, short lists.
  Keeps Warren a feature with a job and leaves the board untouched; free agents
  aren't searchable from the main board.
- **B. Free agents on the Players board** with Warren as filter presets. One
  search for everyone, but the board roughly doubles, every load fetches more,
  and Warren becomes a filter rather than a feature.

## Who counts
**Free agent:** a player in Sleeper's `/players/nfl` with position QB, RB, WR
or TE, an NFL team, not on any league roster (including taxi and IR), and not
`Inactive`/`Retired`. The workspace builds `Player` objects for them with the
same `_player` parser used for rostered players, kept in a separate dict so
existing code that iterates `state.players` (rostered only) is unchanged.

**Handcuff (Warren's rule):** a free-agent RB with `depth == 2` whose NFL
team's depth-1 RB (the "starter ahead of him") is known. If the starter is on
the owner's roster (not taxi), it's **yours**, whether or not he starts for
the owner; otherwise it's **league**. League handcuffs are shown only when the
starter ahead is a top-36 RB (`RELEVANT`), so backups to committee or
low-volume backs don't clutter the list.

**RB rank (cutoff and the "RB{rank}" in reasons):** RBs ranked by
`_rank_pts()`: rest-of-season points per game in season, last season's points
per game in the offseason. This is Warren's own helper, not the labels'
`prod_rank`, because after a dynasty league renews that rank is empty and the
League section would vanish all offseason. (Call made by Claude.)

**Young WR getting play:** a free-agent WR, 25 or younger, who over his
team's last 3 scored weeks averaged at least a 50% offensive snap share or at
least 4 targets a game (weeks he didn't play count as 0, so a player who just
got the job isn't hidden by an early bye or inactive week; at least 1 game
played in that window). Sleeper's weekly stats (`off_snp`, `tm_off_snp`,
`rec_tgt`) already cover every player. The window is recent on purpose: a
new role is the signal, and it's what other managers are slow to notice. A
player can be in this section and Dart throws at once; he's shown in this one
only. (Rule set by Claude: age 25 is the WR peak start plus one year, as the
labels' "young" uses; 50% / 4 targets marks a real role in the offense.)

**Kicker:** a free-agent K with an NFL team (owner added kickers after
approving the design). His number is his projected points per game over the
playoff weeks while any are ahead, otherwise over the rest of the season
(weeks with a 0 projection, e.g. byes, left out), from Sleeper's weekly
projections scored with the league's settings. The row compares him with the
owner's best rostered kicker on the same number: "+1.8 a week over
{your K}". Up to 5, best first. Out of season there are no projections, so
the section shows a note and stays empty. A second kicker on the bench has no
dynasty value, so he's the usual suggested drop; the drop rule is unchanged.
(Rule set by Claude.)

**Dart throw:** the existing `is_dart_throw` rule (24 or younger, value at or
below the median for his position among rostered players, 60th+ percentile in
height or weight). Free agents with no FantasyCalc value count as 0, which
passes the value test.

## What each row shows
- Name, position, NFL team, age, headshot; clicking the name opens the
  existing profile drawer (the drawer must accept a free agent: owner shows
  "Free agent").
- **Handcuff reason:** "Backs up {starter} ({yours / team name}, RB{rank})"
  and his **takeover points**: what he'd score a week if the starter went
  down, as volume × efficiency (owner, after "no way Khalil Herbert would be
  a 20 ppg guy"; the first version gave the backup the starter's full
  projection):
  - **Volume:** the starter's projected touches (carries + targets) a game
    over the weeks ahead, or last season's touches a game in the offseason,
    × **85%**. In 2025–26, in 58 games where a team's lead back sat, the
    busiest fill-in got about 100% of the lead's usual touches, but the work
    often splits and the depth-chart RB2 isn't always the one who gets it.
  - **Efficiency:** the backup's points per touch in league scoring over this
    season and the last two, pulled toward **0.72** (what fill-in backs scored
    per touch in those games) as if the prior were **100 touches** of his own:
    `(pts + 100 × 0.72) / (touches + 100)`. A rookie with no history gets 0.72.
  - The row shows it: "If he takes over: ~13.4 pts a week (20 touches at
    0.67 a touch)." (Calls made by Claude from that calibration.)
- **Yours, in season, when the starter is in the owner's best lineup:** "If {starter} misses the rest of the season: your
  title odds {without}% → {with}% with {handcuff}." Computed by two
  simulations per starter (see below).
- **Dart reason:** the size percentile that qualified him, his value and
  30-day trend if he has one, and a "trending" tag when he's in Sleeper's
  trending-adds list ("added in N leagues in the last day").
- Existing labels (rookie, rising, breakout, …) as on the board.

## Ranking
- Handcuffs: yours first, by takeover points; then league, by takeover
  points. Up to 10 league handcuffs.
- Young WRs: by targets per game over the last 3 weeks, then snap share.
  Up to 10. The reason shows the trend: "Snaps 31% → 68% over the last 3
  weeks, 5.7 targets a game". In the offseason (no scored weeks) the section
  shows a note and stays empty.
- Dart throws: trending adds first (by add count), then dynasty value, then
  the better of height/weight percentile. Up to 15.

## Title odds for your handcuffs (in season)
For each RB in the owner's best lineup who has a free-agent handcuff:
1. **Without:** copy the league with that starter's projection set to 0 for
   every remaining week; simulate.
2. **With:** same copy, plus the handcuff added to the owner's roster with the
   starter's weekly projections scaled by takeover points ÷ the starter's
   points a game; simulate.
Both use the same seed (common random numbers, as the trade evaluator does)
and `FINDER_SIMS` (1,000) seasons. The handcuff is put into both runs'
projections by Warren (0 in "without", the scaled numbers in "with"), so
`weekly_projections` doesn't change. The odds line and takeover points
describe the same scenario: the backup takes over at his own takeover
points (above). Sleeper's own projection for a backup assumes the starter
plays, so it isn't useful here. A handful of
starters keeps this to a few seconds. Once the playoffs are under way
(`simulate` raises `SeasonOver`) or in the offseason, the odds line is left
out and takeover points carry the reason.

## Suggested drop
If the owner's roster has an open spot (roster size from `roster_positions`
minus players not on taxi or IR), the header says "1 open spot" and no drop is
suggested. Otherwise, the drop is the owner's lowest-value player who is not
in the best lineup, not on taxi or IR; ties go to the oldest. One drop for the
whole page, shown in the header with its value.

## Warren's voice
Warren gets a short pool of one-liners in the same style as `abe_line`
(deterministic per page), e.g. "Price is what you pay. Value is what you
get." Kept to a handful; shown under the tab title.

## API and page
- `GET /api/warren` → `{handcuffs: {yours: [...], league: [...]},
  young_wrs: [...], darts: [...], kickers: [...], drop: {...} | null, open_spots: int, quip: str,
  notes: [str]}`. Answers 409 before a league is picked, like the other data
  routes. Computed on first request and cached on the workspace until Refresh.
- Page: a third tab button "Warren"; content rendered on first open. Same
  styles as the board table; empty sections show their note.

## Data sources
- `/players/nfl` (already cached daily) for free agents and depth charts.
- Sleeper projections (already fetched per week; no change).
- `https://api.sleeper.app/v1/players/nfl/trending/add?lookback_hours=24&limit=50`,
  cached for an hour. If it fails, darts rank without it and a note says so.

## Left to the builder
- Keeping free agents out of `state.players` without breaking
  `is_dart_throw`, ranks, `simulate` and `profile`.
- The drawer for a free agent: hide "+ get" and "Find offers".
- Storing the full `roster_positions` length to count open spots.
- Exact copy and Warren's line pool; table columns and styling.
- Whether the tab shows a spinner while the first load runs.
- Test fixtures: extend the anonymized fixtures with a few free agents and a
  trending-adds response.

## Ground rules that carry forward
Repo is public: no league id, names or user ids in fixtures. Every
suggestion shows its reason.
