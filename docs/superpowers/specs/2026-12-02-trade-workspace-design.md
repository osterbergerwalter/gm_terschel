# Trade Workspace (web app) — Design

Date: 2026-12-02
Builds on: `2026-12-02-trade-evaluator-design.md` (simulator, values, trades)

## Why

The terminal trade evaluator answers "what does this deal do to my title odds
and dynasty value?", but the owner uses trade tools **before and during
negotiations**, where the real questions are:

- *Who is the best player to go after?* They start from any of three places:
  a need ("I need an RB"), a team they think will deal, or a specific player.
- *If not him, who else?* Similar players and alternative packages.
- *Is this deal fair?* The owner wants fair deals and doesn't want to fleece
  leaguemates. Fair = dynasty values within **10%** (owner confirmed).
- *What should I do?* A clear recommendation, plus call-outs that would change
  the negotiation (tough schedule, overlapping byes, injury history, ...).

The owner values: production that projects well this season (rest-of-year)
and over a career (depending on the trade's context), and bigger physical
profiles for "dart throw" players.

## What it is

A local web app: `uv run dynasty web` starts a server on `127.0.0.1` and opens
the browser. One workspace screen (layout **B**, owner's pick):

- **Left: player board** with search and filters.
- **Profile drawer**: slides in when a player is clicked.
- **Right: trade panel**, always visible, updating as assets are added or removed.

Reference mockups (local only, git-ignored):
`.superpowers/brainstorm/*/content/{layout,workspace-detail,trade-panel-v2}.html`.

## Goals

1. Find targets fast from a need, a team, or a player.
2. Show the stats the owner cares about for each player (below).
3. Build a trade by clicking; see fairness, title/playoff odds for both teams,
   a recommendation, and call-outs, within ~2 seconds of each change.
4. Suggest similar players and alternative fair packages.
5. Two modes that change ranking and recommendations: **Win-now** (title odds
   this season lead) and **Long-term** (dynasty value / age lead).

## Non-goals (v1)

- Sending trades in Sleeper (API is read-only).
- Free agents / waiver targets (trade tool only; board shows rostered players).
- Athletic testing (40 time, RAS): no source yet. Show "not available".
- Hosting it anywhere public. Localhost only; nothing league-specific is
  committed (league id and team come from env vars, as in the CLI).
- Mobile layout polish.

## Anti-goals

- A recommendation that hides its reasoning. Every recommendation shows the
  one-line why.
- Suggesting lopsided deals in the owner's favour as "good". Fairness first.
- Slow interactions mid-negotiation (> ~3 s per change).

## Screens and contents

### Player board (left)
- Search box (player, team name/number, or position).
- Filters: position, team, age max, "dart throws only", mode (Win-now /
  Long-term). Mode also lives in the header and applies everywhere.
- Columns: Player, Pos, Team (league team), Age, PPG (season), ROS pts/g,
  Value, 30-day value trend. Sortable. Owner's own players visually marked.
- Each row has **+ get** (other teams' players) or **+ give** (own players).
- Own picks and the other team's picks are addable from the trade panel.

**Dart throw** (builder's call on exact thresholds, defaults): age ≤ 24,
value in the bottom half of the position, and height **or** weight ≥ 60th
percentile for the position.

### Profile drawer
- Header: name, pos, NFL team, league team, age, years in league, draft
  year/round, height, weight.
- **This season:** PPG in league scoring (+ positional rank), ROS projection
  per game (+ rank), snap share (`off_snp / tm_off_snp`), carries/g, targets/g;
  chart of weekly actual vs projected points.
- **Career outlook:** dynasty value + 30-day trend; age-curve chart showing
  where the player sits vs his position's typical peak/decline (simple
  per-position curve; builder's call on the curve, e.g. RB peak 23–26,
  WR 24–28, TE 25–29, QB 26–33).
- **Physical profile:** height and weight percentiles within position (among
  all active players at the position in Sleeper's player DB).
- **Injury history:** games played per season for the last 3 seasons (from
  Sleeper season stats `gp`, out of 17) and current injury status/body part.
  Labelled as "games missed", since Sleeper doesn't record past injury types.
- **Similar players:** up to 5 players on other teams, same position, closest
  by (value, ROS pts/g, age), each with **+ get**.

### Trade panel (right)
- You give / you get lists with ✕ to remove. The other team is set by the
  first asset added from them; adding a player from a third team replaces the
  trade partner after a confirm.
- **Recommendation box** (top): verdict + one-line reason (rules below).
- **Fairness bar:** value given vs received; "fair" if within 10% of the
  larger side.
- **Call-outs** (only those that apply):
  - *Tough schedule:* incoming player's remaining opponents, and especially
    playoff weeks 15–17, rank in the hardest third vs his position.
  - *Overlapping byes:* incoming player's bye matches one of your starters'
    byes (only when the season's byes are known and still ahead).
  - *Roster overlap:* incoming player wouldn't start for you (by projection).
  - *Injury history:* missed ≥ 4 games in a season in the last 3, or currently
    injured; shown for players on both sides.
  - *Market:* value trend ≥ ±5% over 30 days (buy low / sell high).
  - *Their needs:* positions where the partner's projected starters rank in
    the league's bottom third (e.g. "thin at QB in superflex").
- **This season table:** title odds, playoff odds, projected starter pts/wk,
  before → after, both teams. Offseason/playoffs: "unavailable" as in the CLI.
- **Suggested alternatives:** button → up to 5 alternative deals for the same
  target(s) (rules below), each one click to load into the panel.

## Rules

**Fairness:** `diff = (get − give) / max(get, give)`; fair if `|diff| ≤ 0.10`.
Values are FantasyCalc sums (players + picks), as in the CLI.

**Recommendation** (mode-aware):
- Fair and good for the owner (Win-now: title odds +1.0 pt or more;
  Long-term: value gained and the incoming side isn't older on average by
  more than 2 years) → **Propose it.**
- Owner overpays by more than 10% → **Counter**: suggest the smallest single
  asset to add from their side, or remove from yours, that makes it fair.
- Owner gets more than 10% too much → **Too lopsided for them**: suggest
  what to add on your side so it's fair (the owner wants fair deals).
- Fair but bad for the owner in the current mode → **Pass**, with the reason.

**Suggested packages:** for the target(s) on the "get" side, enumerate
packages of 1–3 of the owner's assets (players + picks, excluding the owner's
top projected starters in Win-now mode) whose value is within 10% of the
target value. Pre-rank by value fit, simulate the top ~15, return the best 5
by mode (Win-now: title odds change; Long-term: value change, then age).

**Offseason / playoffs under way:** odds, ROS projections, schedule and bye
call-outs show "unavailable"; Win-now mode falls back to last season's
points per game for ranking and recommendations, and says so.

**Similar players:** same position, other teams, nearest by normalised
distance on (value, ROS pts/g, age).

## Data (all verified available 2026-12-02)

Existing (from the CLI): league state, weekly projections, residual SD,
FantasyCalc values, simulator.

New:
- Sleeper player DB: `height` (inches), `weight`, `birth_date`, `years_exp`,
  `injury_status`, `injury_body_part`.
- Sleeper weekly stats (`/stats/nfl/{season}/{week}`): `gp`, `off_snp`,
  `tm_off_snp`, `rush_att`, `rec_tgt` for season-to-date.
- Sleeper season stats for the 3 prior seasons: `gp` for injury history.
- Weekly projection/stat rows carry `team` and `opponent`: gives the NFL
  schedule (bye = week a team has no game), and points allowed by each
  defense to each position (strength of schedule).
- FantasyCalc: `trend30Day`, draft info.

All loaded once at server start and cached (the CLI's disk cache);
a **Refresh** button reloads.

## Approaches considered

- **A. FastAPI + a hand-built single page (chosen by owner).** JSON API on
  top of the existing Python modules; one HTML page with vanilla JS (or a
  light library) and Chart.js. Full control of the trade-builder feel.
- **B. Streamlit.** Fastest start, but clunky for click-to-build trades and
  re-runs the page on every click.
- **Static site / GitHub Pages:** dropped — can't run simulations on demand
  and would publish league data.

## Tech

- FastAPI + uvicorn (new deps), served on 127.0.0.1 only.
- Front end: one `index.html` + `app.js` + `app.css` in the package; Chart.js
  via a pinned CDN URL (or vendored). No build step.
- Simulations per trade change: 3,000 per side (CLI default stays 10,000),
  same common-random-numbers approach. Base odds cached.
- Tests: pytest for the new logic (fairness, recommendation, suggestions,
  call-outs, stats/derived metrics) using fixtures; API tests with FastAPI's
  TestClient. Front end checked by running it in a browser.
- Fixtures stay anonymised (team names/usernames replaced) — the repo is public.

## Build order (two milestones, each its own plan)

1. **Workspace core:** server + page, player board, profile drawer (stats,
   physical, injury history, value/age), trade panel with fairness, odds,
   recommendation and call-outs.
2. **Alternatives:** similar players in the drawer, suggested packages.

## Left to the builder

- Exact dart-throw thresholds, age-curve shapes, chart styling.
- JS approach (vanilla vs a small library), as long as there's no build step.
- How "hardest third" SOS is computed (points allowed per game to position,
  season to date, is the default).

## Calls made by Claude (owner, please check)

- Board shows rostered players only (no free agents) in v1.
- Injury history = games missed per season (proxy), not injury types.
- 3,000 simulations per trade change for speed (vs 10,000 in the CLI).
- Recommendation thresholds: +1.0 pt title odds (Win-now) counts as "good".
- Two milestones: workspace core first, alternatives second.
