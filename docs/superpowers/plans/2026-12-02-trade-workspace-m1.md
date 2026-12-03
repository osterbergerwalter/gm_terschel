# Trade Workspace — Milestone 1 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** `uv run dynasty web` opens a local workspace: player board, profile drawer with the owner's stats, and a live trade panel with fairness, odds, recommendation and call-outs.

**Architecture:** New pure-Python modules compute player stats (`playerstats.py`), schedule/byes/strength of schedule (`schedule.py`) and trade insights (`insights.py`). A `Workspace` object loads all data once and answers board/profile/evaluate queries. A FastAPI app exposes it as JSON and serves one static page (vanilla JS + Chart.js, no build step).

**Tech Stack:** Python 3.12, FastAPI, uvicorn, existing dynasty modules, vanilla JS, Chart.js 4.4.1 (pinned CDN).

**Spec:** `docs/superpowers/specs/2026-12-02-trade-workspace-design.md` (builds on `2026-12-02-trade-evaluator-design.md`)

**Out of scope here (milestone 2):** similar players, suggested packages.

## Global Constraints

- Server binds `127.0.0.1` only. League id / team from `DYNASTY_LEAGUE_ID` / `DYNASTY_TEAM` (same as CLI).
- Fair: `diff = (get − give) / max(get, give)`, fair if `|diff| ≤ 0.10`.
- Win-now "good": title odds change ≥ +1.0 percentage point. Long-term "good": value gained and incoming side not older on average by > 2 years.
- Simulations per trade evaluation: 3,000 per side, seed 2026, projections/SD shared between before and after.
- Call-out thresholds: tough schedule = opponents' average points allowed to the position in the hardest third of the league (rank ≤ 11 of 32); injury = ≥ 4 games missed in any of the last 3 seasons, or current status set; market = |trend30Day| / value ≥ 5%; their needs = partner's projected starters at a position rank in the league's bottom third (rank ≥ 9 of 12).
- Dart throw: age ≤ 24, value in the bottom half of rostered players at the position, height or weight ≥ 60th percentile at the position.
- Offseason/playoffs (`not in_season(state)`): odds, ROS, schedule and bye call-outs → `None` / "unavailable"; Win-now ranks by last season ppg.
- Fixtures stay anonymised — no real team names, usernames or league id (public repo).
- Each interaction (trade evaluate) under ~3 s on the real league.

## Review Focus

1. **Trade panel with only one side filled** (only "give" or only "get") — evaluates without error; fairness treats the empty side as 0. → Task 5 test.
2. **Player with no stats this season** (rookie on taxi, injured all year) — profile shows "—" values, no division by zero. → Task 2 test.
3. **Player missing height/weight in Sleeper** — percentiles `None`, dart-throw filter excludes him, no crash. → Task 4 test.
4. **Adding a player from a third team** — API rejects a trade with assets from more than two teams with a clear 400 message (the page confirms and resets). → Task 8 test.
5. **Offseason** — board, profile and evaluate all work with unavailable fields shown as `null`. → Task 7 test.

---

## File Structure

```
src/dynasty/
  league.py         # modify: Player gains height, weight, years_exp, injury_part, birth_date
  playerstats.py    # season-to-date stats, ranks, injury history, physical percentiles
  schedule.py       # NFL schedule from projection/stat rows, byes, points allowed, SOS ranks
  insights.py       # fairness, recommendation, call-outs
  workspace.py      # Workspace: load once; board(), profile(), evaluate()
  web/__init__.py
  web/app.py        # create_app(workspace) -> FastAPI
  web/static/index.html, app.js, app.css
  cli.py            # modify: `dynasty web`
tests/
  fixtures/         # add: stats_1..12 trimmed (with team/opponent), season_2023..2025 trimmed, proj with opponent
  test_playerstats.py, test_schedule.py, test_insights.py, test_workspace.py, test_web.py
```

---

### Task 1: Dependencies, player fields, fixtures

**Files:** Modify `pyproject.toml`, `src/dynasty/league.py`, `tests/conftest.py`; add fixtures; Test `tests/test_league.py`

**Produces:** `Player` gains `height: int | None` (inches), `weight: int | None`, `years_exp: int | None`, `injury_part: str | None`, `birth_date: str | None` (all default `None`, parsed from Sleeper strings).

- [ ] **Step 1:** `uv add fastapi uvicorn`. Recapture fixtures (trimmed to rostered players, keep `player_id, stats, week, team, opponent, player.position`): `proj_12..17`, `stats_1..12`; season stats `season_2023..2025` (`player_id`, `stats.gp`). Anonymisation check: `git grep` for the real league id and old team names returns nothing.
- [ ] **Step 2: Test** `test_player_physical_fields` — Tony Pollard: `height == 72`, `weight == 209`, `years_exp == 7`.
- [ ] **Step 3–5:** fail → implement → pass; full suite green; commit `feat: player physical fields and fixtures`.

### Task 2: Season stats

**Files:** Create `src/dynasty/playerstats.py`, `tests/test_playerstats.py`

**Produces:**
```python
@dataclass(frozen=True)
class SeasonStats:
    gp: int; ppg: float | None; snap_share: float | None
    carries_pg: float | None; targets_pg: float | None
    weekly: list[tuple[int, float | None, float | None]]   # (week, actual pts or None if no game, projected pts)

def season_stats(state, client, weeks: list[int]) -> dict[str, SeasonStats]    # rostered players
def position_ranks(values: dict[str, float | None], state) -> dict[str, int]  # 1 = best within position; None values unranked
```
`ppg` = league-scored points / gp over weeks with `gp ≥ 1`; snap share = Σoff_snp / Σtm_off_snp.

- [ ] **Step 1: Tests:** `test_pollard_week12` (with `weeks=[12]`: gp 1, snap_share ≈ 67/70, carries 20, targets 5, ppg == score(that line)); `test_player_without_games` → `gp == 0`, `ppg is None` *(Review Focus 2)*; `test_position_ranks` (synthetic: 3 RBs ranked by value, `None` excluded).
- [ ] **Step 2–5:** fail → implement → pass → commit `feat: season stats`.

### Task 3: Schedule, byes, strength of schedule

**Files:** Create `src/dynasty/schedule.py`, `tests/test_schedule.py`

**Produces:**
```python
def nfl_schedule(rows_by_week: dict[int, list[dict]]) -> dict[str, dict[int, str | None]]  # team -> week -> opponent (None = bye)
def bye_weeks(schedule) -> dict[str, list[int]]
def points_allowed(stat_rows_by_week, state) -> dict[tuple[str, str], float]   # (defense team, pos) -> pts per game allowed
def sos_rank(team: str, pos: str, weeks: list[int], schedule, allowed) -> int | None  # 1 = hardest (fewest pts allowed), of 32
```
Rows come from projection/stat feeds already fetched (`team`, `opponent`). A team present in the season but absent from a week's rows is on bye.

- [ ] **Step 1: Tests:** `test_schedule_has_opponents` (a known team has an opponent in week 15 from fixture); `test_bye_detected` (synthetic rows: team missing from week 7 → bye 7); `test_points_allowed_and_rank` (synthetic: defense allowing fewest RB pts ranks 1).
- [ ] **Step 2–5:** fail → implement → pass → commit `feat: schedule and strength of schedule`.

### Task 4: Physical percentiles and injury history

**Files:** Modify `src/dynasty/playerstats.py`, `tests/test_playerstats.py`

**Produces:**
```python
def physical_percentiles(raw_players: dict[str, dict]) -> dict[str, tuple[float | None, float | None]]
    # pid -> (height pct, weight pct) within position among active players (Sleeper `active` true), 0–100
def games_played(client, seasons: list[int]) -> dict[str, dict[int, int]]   # pid -> season -> gp
def is_dart_throw(pid, state, values, pct, age_max=24) -> bool
```

- [ ] **Step 1: Tests:** `test_percentiles_bounds` (all in 0–100; tallest RB in fixture ≥ 90); `test_missing_height_is_none_and_not_dart` *(Review Focus 3)*; `test_games_played_history` (Pollard 2025 gp == 17 from fixture); `test_dart_throw_rules` (synthetic: 23-year-old, low value, 75th pct weight → True; 26-year-old → False).
- [ ] **Step 2–5:** fail → implement → pass → commit `feat: physical percentiles and injury history`.

### Task 5: Fairness and recommendation

**Files:** Create `src/dynasty/insights.py`, `tests/test_insights.py`

**Produces:**
```python
@dataclass(frozen=True)
class Fairness: give: float; get: float; diff: float; fair: bool
def fairness(give_value: float, get_value: float) -> Fairness

@dataclass(frozen=True)
class Recommendation: verdict: str; reason: str; fix: str | None   # verdict in {"propose","counter","lopsided","pass"}
def recommend(fair: Fairness, mode: str, title_delta: float | None,
              value_delta: float, age_delta: float | None,
              balancing_assets: list[tuple[str, float]]) -> Recommendation
```
`balancing_assets` = candidate `(label, value)` the counter/lopsided fix may name; pick the smallest value that brings `|diff| ≤ 0.10`.

- [ ] **Step 1: Tests:** `test_fair_within_10pct` (5300 vs 5120 → fair, diff ≈ −0.034); `test_empty_side` (give 0, get 1000 → not fair, no error) *(Review Focus 1)*; `test_propose_winnow` (fair, +2.1 pt → "propose"); `test_counter_names_smallest_fix` (overpay 20%; assets 300, 900, 2000 → fix names the 900 one if it is the smallest that makes it fair); `test_lopsided_for_them`; `test_pass_when_fair_but_bad` (fair, −0.5 pt → "pass"); `test_longterm_mode_uses_value_and_age`; `test_winnow_offseason_falls_back` (title_delta None → reason mentions last season).
- [ ] **Step 2–5:** fail → implement → pass → commit `feat: fairness and recommendation`.

### Task 6: Call-outs

**Files:** Modify `src/dynasty/insights.py`, `tests/test_insights.py`

**Produces:**
```python
@dataclass(frozen=True)
class Callout: kind: str; text: str      # kind in {"schedule","byes","overlap","injury","market","needs"}
def callouts(ctx: "CalloutContext") -> list[Callout]
@dataclass
class CalloutContext:
    incoming: list[str]; outgoing: list[str]               # player ids
    my_starters_after: list[str]; my_starter_byes: dict[str, list[int]]
    player_team: dict[str, str]; player_pos: dict[str, str]
    sos: dict[str, int | None]; byes: dict[str, list[int]]; remaining_weeks: list[int]
    games_missed: dict[str, dict[int, int]]; injury: dict[str, str | None]
    value: dict[str, float]; trend: dict[str, float]
    partner_weak_positions: list[str]
```
Thresholds from Global Constraints. Byes call-out only for bye weeks in `remaining_weeks`.

- [ ] **Step 1: Tests** (one per kind, synthetic context): schedule rank 4 → schedule call-out; rank 20 → none; shared remaining bye → byes; past bye → none; incoming not in starters → overlap; 5 games missed → injury; trend −6% → market "buying low"; partner weak at QB → needs mentions QB.
- [ ] **Step 2–5:** fail → implement → pass → commit `feat: trade call-outs`.

### Task 7: Workspace

**Files:** Create `src/dynasty/workspace.py`, `tests/test_workspace.py`

**Consumes:** everything above plus `load_league_state`, `weekly_projections`, `fit_residual_sd`, `simulate`, `load_values`, `parse_asset`, `apply_trade`, `roster_value`, `pick_value`.
**Produces:**
```python
class Workspace:
    @classmethod
    def load(cls, league_id: str, my_team: int, client) -> "Workspace"
    def board(self, mode: str = "winnow") -> list[dict]       # one row per rostered player (keys below)
    def profile(self, pid: str) -> dict
    def picks(self, roster_id: int) -> list[dict]             # {"id": "2029-1-5", "label": "2029 1st", "value": ...}
    def evaluate(self, give: list[str], get: list[str], partner: int, mode: str) -> dict
```
Also add to `values.py`: `load_market(client) -> dict[str, dict]` — Sleeper id → `{"trend30": float, "draft_year": int | None, "draft_round": int | None}` from the same FantasyCalc response (`trend30Day`, `maybeDraftInfo`).

Board row keys: `id, name, pos, nfl_team, team_id, team_name, mine, age, ppg, ros_ppg, value, trend_pct, dart`. Evaluate returns `fairness, recommendation, callouts, odds {me: {before, after}, partner: {...}}` (odds `null` when not in season). Assets are player ids or pick ids `"{season}-{round}-{original}"`. Base odds computed once at load (3,000 sims) and reused.

- [ ] **Step 1: Tests** (full fixture client): `test_board_has_all_rostered_players`; `test_profile_pollard` (has ppg, snap_share, height pct, games history, sos rank, draft year, trend); `test_evaluate_fair_trade` (my 2029 1st for a team-11 player of similar value → fairness.fair, odds present, recommendation verdict set); `test_evaluate_runtime_under_3s`; `test_offseason_nulls` (current_week 18 → odds null, ros null, board and profile still work) *(Review Focus 5)*.
- [ ] **Step 2–5:** fail → implement → pass → commit `feat: workspace`.

### Task 8: Web API

**Files:** Create `src/dynasty/web/__init__.py`, `src/dynasty/web/app.py`, `tests/test_web.py`

**Produces:** `create_app(ws: Workspace) -> FastAPI` with:
- `GET /` → `static/index.html`; static files under `/static`.
- `GET /api/board?mode=` · `GET /api/player/{pid}` (404 unknown) · `GET /api/picks/{roster_id}`
- `POST /api/evaluate` body `{give: [..], get: [..], partner: int, mode: str}` → evaluate result; 400 with `{"detail": ...}` when an asset isn't owned by the right side or assets span more than two teams *(Review Focus 4)*.
- `POST /api/refresh` → reloads the workspace with `refresh=True`.

- [ ] **Step 1: Tests** (TestClient, fixture workspace): board 200 and length; unknown player 404; evaluate 200 with `fairness`; third-team asset → 400 mentioning "one other team"; index page 200 contains `<div id="board"`.
- [ ] **Step 2–5:** fail → implement → pass → commit `feat: web api`.

### Task 9: Page and `dynasty web`

**Files:** Create `src/dynasty/web/static/{index.html,app.js,app.css}`; Modify `src/dynasty/cli.py`, `tests/test_cli.py`

**Produces:** `dynasty web [--league] [--team] [--port 8765] [--no-open]` — loads the Workspace, prints the URL, opens the browser, runs uvicorn on 127.0.0.1.

Page (layout B from the mockups): header with mode toggle + Refresh; left board (search box, position/team/age/dart filters, sortable columns, + get / + give); profile drawer (sections and charts per spec: weekly actual vs projection bar chart, age-curve line with the player marked); right trade panel (give/get lists with ✕, pick dropdowns for both teams, recommendation box, fairness bar, call-outs, odds table). Every change POSTs `/api/evaluate` (debounced 300 ms) and shows a loading state. Third-team add → confirm, then reset partner. Light/dark via `prefers-color-scheme`.

- [ ] **Step 1: Test** `test_web_command_builds_app` (monkeypatch uvicorn.run and webbrowser.open; assert called with host 127.0.0.1).
- [ ] **Step 2–4:** fail → implement → pass.
- [ ] **Step 5: Browser check** on the real league: start `uv run dynasty web --no-open`, open it in the browser pane; verify board loads, drawer shows Pollard's stats and charts, building "2029 1st for a team-11 player" shows fairness, recommendation, call-outs and odds within ~3 s; screenshot.
- [ ] **Step 6:** Update README (web usage). Commit `feat: trade workspace page`.
