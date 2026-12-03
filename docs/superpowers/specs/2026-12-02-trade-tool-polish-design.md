# Trade tool polish — short design

Date: 2026-12-02
Builds on: `2026-12-02-trade-workspace-design.md` (milestone 1, shipped)

## Why

Owner feedback after using the workspace: name it as the *trade* tool (other
tools may come later); make the position filter fit a superflex league; show
how a player's usage compares to his position; factor the fantasy playoffs
into schedule judgments, because a win-now trade is made for those weeks;
see who else is worth the same; and keep the league's **TE premium** visible.

## What changes

1. **Header:** "Dynasty GM · Trade Tool", plus a "TE premium +N" tag when the
   league's `bonus_rec_te` is above 0.
2. **Position filter:** multi-select toggle buttons QB, RB, WR, TE, K, FLEX
   (RB/WR/TE), SUPER FLEX (QB/RB/WR/TE). None selected = all. A player shows
   if his position is covered by any selected button.
3. **Usage percentiles (profile):** snap share, carries/g and targets/g each
   get a percentile within position, among rostered players with ≥ 3 games
   this season. Shown as "62% · 81st pct". Nothing when he has < 3 games.
4. **Equal-value players (profile):** the 5 rostered players closest in
   dynasty value at his position, and the 5 closest at other positions
   (excluding himself and players with no value), each with team and
   + get / + give.
5. **Playoffs (owner chose "column + warning"):**
   - Board column **PO/g**: projected points per game over the fantasy
     playoff weeks (`playoff_start` … +2), sortable. Blank out of season.
   - Profile lists his opponents in those weeks (or BYE).
   - Trade call-out **"Tough playoff schedule"** for an incoming player whose
     playoff-weeks schedule ranks in the hardest third (≤ 11 of 32), same
     threshold as the rest-of-season call-out.
6. **TE premium noted:** points, projections and odds already use the
   league's scoring (TE +0.5/catch). FantasyCalc values do **not** adjust for
   TE premium. Say so in USAGE and ROADMAP (look for a TE-premium value
   source later).

## Approaches

- Owner picked: playoff column + warning (vs warning only).
- Filter as toggle buttons (chosen) vs a native multi-select box: toggles are
  one click each and show state at a glance.

## Left to the builder

Styling, chip layout, percentile wording.

## Non-goals

Changing title-odds math (already simulates the playoff bracket); a
TE-premium value source and a value for kickers, which FantasyCalc rates 0 (both roadmap); similar-player matching by stats
(milestone 2).
