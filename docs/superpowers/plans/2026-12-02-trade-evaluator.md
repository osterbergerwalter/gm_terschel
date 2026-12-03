# Dynasty Trade Evaluator Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A terminal tool that shows how a proposed trade changes a team's playoff/title odds this season and its dynasty value.

**Architecture:** Sleeper + FantasyCalc data is fetched and cached to disk. Weekly projected stat lines are scored with the league's scoring map, lineups are set by projection, and a vectorized Monte Carlo plays out the remaining regular season and the fixed 6-team bracket. A trade is applied to copies of the rosters and re-simulated with the same random draws.

**Tech Stack:** Python 3.12 (via `uv`), httpx, numpy, typer, rich, pytest.

**Spec:** `docs/superpowers/specs/2026-12-02-trade-evaluator-design.md`

## Global Constraints

- League ID default: `100000000000000000`; owner roster_id `5`.
- Always read scoring from `league.scoring_settings`; never hard-code scoring values.
- Player points = Σ `stats[k] * scoring[k]` over keys in both (TE premium arrives as `bonus_rec_te` in the stat line itself — verified).
- Lineup slots come from `league.roster_positions` excluding `BN`. FLEX = RB/WR/TE. SUPER_FLEX = QB/RB/WR/TE.
- Taxi players never start. Players with `injury_status` in {Out, IR, Suspended} project 0 for weeks ≤ current week + 1; later weeks use the feed's projection.
- Weeks ≤ `settings.last_scored_leg` are final: base record = roster `settings.wins/losses/ties/fpts(+fpts_decimal/100)`.
- Regular season ends at `playoff_week_start - 1` (14). Playoffs weeks 15, 16, 17, one week per round.
- Seeding (verified against live `winners_bracket`): seeds 1–4 = the 4 division winners (roster `settings.division`), ordered by wins then points-for; seeds 5–6 = best remaining by wins then points-for. Division winner = best wins then points-for within division. Ties in a matchup count 0.5 win each.
- Bracket (fixed, no reseeding): wk15 `4v5`, `3v6`; wk16 `1 v W(4v5)`, `2 v W(3v6)`; wk17 final between wk16 winners.
- Default simulations: 10,000. Default seed: 2026.
- Cache: `data/cache/` (git-ignored). Players DB max age 24h; everything else 1h; `--refresh` bypasses.
- FantasyCalc URL: `https://api.fantasycalc.com/values/current?isDynasty=true&numQbs=2&numTeams=12&ppr=1`.
- Undocumented endpoint shape changes must raise a clear error naming the URL, not silently produce zeros.

## Review Focus

1. **A trade that empties a position** (e.g. trading away every QB) — the slot stays empty and scores 0; no crash. → Task 6 test.
2. **A name that matches several players or none** ("Taylor") — clear error listing candidates on that roster. → Task 9 test.
3. **A pick FantasyCalc doesn't list** (2030 pick, past season) — value 0 with a warning line, not a crash. → Task 9 test.
4. **Player on bye or ruled Out** — projects 0 and is benched in favor of the next-best player. → Task 5 & 6 tests.
5. **Run after the season is over** (current week > 17 or no projections) — offseason output: value change + last-season points/game, title odds shown as "unavailable". → Task 10 test.

---

## File Structure

```
pyproject.toml, README.md, .gitignore
src/dynasty/
  client.py       # HTTP + disk cache
  league.py       # dataclasses + load_league_state()
  scoring.py      # score()
  projections.py  # weekly projections, residual SD fit, last-season ppg
  lineup.py       # optimal_lineup()
  playoffs.py     # seed_playoffs(), bracket constants
  simulate.py     # simulate()
  values.py       # FantasyCalc values, pick naming
  trade.py        # parse + apply trades, name matching
  cli.py          # typer app: `dynasty odds`, `dynasty trade`
tests/
  fixtures/       # trimmed real JSON captured 2026-12-02
  test_*.py       # one per module
```

---

### Task 1: Project setup and GitHub

**Files:** Create `pyproject.toml`, `README.md`, `.gitignore`, `src/dynasty/__init__.py`, `tests/test_smoke.py`

- [ ] **Step 1:** Install uv (ask the owner first — downloads and runs Astral's installer): `curl -LsSf https://astral.sh/uv/install.sh | sh`. Verify: `uv --version` prints a version.
- [ ] **Step 2:** `uv init --package --name dynasty --python 3.12 .` then `uv add httpx numpy typer rich` and `uv add --dev pytest`. Script entry point `dynasty = "dynasty.cli:app"`.
- [ ] **Step 3:** `.gitignore`: `.venv/`, `__pycache__/`, `data/cache/`, `.pytest_cache/`. README: one paragraph + `uv run dynasty odds`.
- [ ] **Step 4:** `tests/test_smoke.py::test_import` — `import dynasty`. Run `uv run pytest` → 1 passed.
- [ ] **Step 5:** Commit `chore: project setup`.
- [ ] **Step 6:** Owner creates an empty private GitHub repo `dynasty-model` (no README). `git remote add origin <url>`; `git push -u origin main`. Expected: push succeeds (owner may need to sign in when git asks).

### Task 2: Cached HTTP client

**Files:** Create `src/dynasty/client.py`, `tests/test_client.py`

**Interfaces — Produces:**
- `class Client(cache_dir: Path = Path("data/cache"), refresh: bool = False)`
- `Client.get_json(url: str, max_age_s: int = 3600) -> Any` — cache file name = sha1(url).json; returns cached copy if younger than max_age_s and not refresh; on HTTP error or non-JSON raises `DataError(f"{url}: ...")`.
- `class DataError(Exception)`

- [ ] **Step 1: Tests** (monkeypatch `httpx.get`, `tmp_path` cache):
  - `test_fetches_and_caches` — second call does not hit network (call counter == 1).
  - `test_refresh_bypasses_cache` — counter == 2.
  - `test_http_error_raises_dataerror` — 500 → `DataError` whose message contains the URL.
- [ ] **Step 2:** Run → FAIL. **Step 3:** Implement. **Step 4:** Run → PASS.
- [ ] **Step 5:** Commit `feat: cached http client`.

### Task 3: League state loader

**Files:** Create `src/dynasty/league.py`, `tests/test_league.py`, `tests/fixtures/{league,rosters,users,traded_picks,matchups_14,state}.json`, `tests/fixtures/players_min.json` (only players on rosters)

Capture fixtures from the live API now (the cached copies under the scratchpad from brainstorming are fine to reuse).

**Interfaces — Produces:**
```python
@dataclass(frozen=True)
class Player: id: str; name: str; pos: str; team: str | None; age: float | None; injury: str | None

@dataclass
class Team: roster_id: int; name: str; owner: str; division: int
            players: list[str]; taxi: set[str]; reserve: set[str]
            wins: float; losses: int; pf: float          # ties added as 0.5 to wins

@dataclass(frozen=True)
class Pick: season: int; round: int; original_roster_id: int

@dataclass
class LeagueState:
    league_id: str; season: int; current_week: int; last_scored_week: int
    playoff_start: int; slots: list[str]; scoring: dict[str, float]
    teams: dict[int, Team]; players: dict[str, Player]
    picks: dict[int, list[Pick]]          # owner roster_id -> picks, seasons > league season only
    schedule: dict[int, list[tuple[int, int]]]   # week -> [(rid, rid)] for unplayed regular-season weeks

def load_league_state(league_id: str, client: Client) -> LeagueState
```

Pick ownership: every roster starts owning its own picks for seasons `season+1 .. season+3`, rounds `1..settings.draft_rounds`; apply `traded_picks` (owner_id is current owner).

- [ ] **Step 1: Tests** (fake client serving fixtures):
  - `test_slots_exclude_bench` — `slots == ["QB","RB","RB","WR","WR","TE","FLEX","FLEX","SUPER_FLEX","K"]`.
  - `test_team5_record` — team 5: name "Team 5", wins 9, losses 3, pf ≈ 1863.5, division 4.
  - `test_team5_picks` — team 5 picks for 2027 == {(2027,3,5),(2027,3,7)}; 2029 has rounds 1–4 own.
  - `test_schedule_week14` — `(5, 8)` or `(8, 5)` in `schedule[14]`.
- [ ] **Step 2–4:** fail → implement → pass.
- [ ] **Step 5:** Commit `feat: load league state`.

### Task 4: Scoring

**Files:** Create `src/dynasty/scoring.py`, `tests/test_scoring.py`

**Produces:** `score(stats: dict[str, float], scoring: dict[str, float]) -> float`

- [ ] **Step 1: Tests:**
  - `test_rb_line` — stats `{rec: 3, rec_yd: 20, rush_yd: 60, rush_td: 1, fum_lost: 1}` with league scoring → `3 + 2 + 6 + 6 - 2 == 15.0`.
  - `test_te_premium` — `{rec: 4, bonus_rec_te: 4, rec_yd: 40}` → `4 + 2 + 4 == 10.0`.
  - `test_unknown_keys_ignored` — `{pts_ppr: 99, adp_dd_ppr: 3}` → `0.0`.
- [ ] **Step 2–5:** fail → implement → pass → commit `feat: league scoring`.

### Task 5: Projections and variance

**Files:** Create `src/dynasty/projections.py`, `tests/test_projections.py`, fixtures `proj_14.json`, `stats_12.json`, `proj_12.json` (trimmed to ~30 players)

**Consumes:** `Client`, `score`, `LeagueState`.
**Produces:**
- `PROJ_URL = "https://api.sleeper.app/projections/nfl/{season}/{week}?season_type=regular&position[]=QB&position[]=RB&position[]=WR&position[]=TE&position[]=K"` (same with `/stats/` for `STATS_URL`)
- `weekly_projections(state: LeagueState, weeks: list[int], client: Client) -> dict[int, dict[str, float]]` — week → player_id → points; players missing from the feed (bye) → 0; injured per Global Constraints → 0.
- `fit_residual_sd(state: LeagueState, weeks: list[int], client: Client) -> dict[str, float]` — per position, SD of (actual − projected) over player-weeks where projected ≥ 3 points and player had `gp ≥ 1`. Fallback 6.0 for a position with < 30 samples.
- `last_season_ppg(state: LeagueState, client: Client) -> dict[str, float]` — season-total stats `https://api.sleeper.app/stats/nfl/{season}?season_type=regular` scored ÷ `gp` (for offseason mode).

- [ ] **Step 1: Tests:**
  - `test_projection_scored_with_league_rules` — fixture player's week-14 value equals `score(that stat line)`.
  - `test_bye_player_is_zero` — a rostered player absent from the fixture → 0.
  - `test_out_player_is_zero` — set `injury="Out"` on a player → 0 for `current_week+1`.
  - `test_residual_sd_positive` — every returned position SD > 0.
  - `test_shape_change_raises` — feed returns `{"oops": 1}` → `DataError`.
- [ ] **Step 2–5:** fail → implement → pass → commit `feat: projections and variance`.

### Task 6: Optimal lineup

**Files:** Create `src/dynasty/lineup.py`, `tests/test_lineup.py`

**Produces:** `optimal_lineup(players: list[tuple[str, str, float]], slots: list[str]) -> list[str | None]` — input `(player_id, pos, projected)`; returns one player_id (or `None`) per slot, same order as `slots`.

Algorithm: fill slots in order of restrictiveness — single-position slots (QB, RB, WR, TE, K), then FLEX, then SUPER_FLEX — each time taking the highest-projected unused eligible player. The eligibility sets are nested, so this greedy fill is optimal.

- [ ] **Step 1: Tests:**
  - `test_superflex_takes_second_qb` — QBs 22, 18; WRs 15, 14, 12, 10; RBs 16, 13, 9; TE 8 → SUPER_FLEX gets the 18 QB.
  - `test_flex_prefers_best_remaining` — same players: after RB/RB/WR/WR/TE are filled, the two FLEX slots get WR 12 and WR 10 (not RB 9).
  - `test_zero_projection_benched` — a WR at 0 (bye) is not started when a 5-point WR exists.
  - `test_empty_position_slot_is_none` — no QBs at all → QB slot `None`, no exception. *(Review Focus 1)*
- [ ] **Step 2–5:** fail → implement → pass → commit `feat: optimal lineup`.

### Task 7: Playoff seeding

**Files:** Create `src/dynasty/playoffs.py`, `tests/test_playoffs.py`

**Produces:** `seed_playoffs(wins: dict[int, float], pf: dict[int, float], division: dict[int, int], n_seeds: int = 6) -> list[int]` (roster_ids, seed 1 first). Constants `ROUND1 = [(4, 5), (3, 6)]` (seed pairs), wk16 `1 v W(4v5)`, `2 v W(3v6)`.

- [ ] **Step 1: Tests:**
  - `test_matches_live_bracket` — current standings from fixture → `[8, 1, 9, 3, 5, 11]` (matches Sleeper's `winners_bracket`: 3v5, 11v9, 8 and 1 on byes).
  - `test_division_winner_beats_better_wildcard` — 6-6 division winner seeded above a 9-3 wildcard.
  - `test_pf_breaks_tie` — two 7-5 non-winners → higher PF gets seed 6.
- [ ] **Step 2–5:** fail → implement → pass → commit `feat: playoff seeding`.

### Task 8: Season simulator

**Files:** Create `src/dynasty/simulate.py`, `tests/test_simulate.py`

**Consumes:** `LeagueState`, `optimal_lineup`, `seed_playoffs`.
**Produces:**
```python
@dataclass
class Odds: playoffs: float; title: float; proj_ppw: float   # proj_ppw = mean projected starter points over remaining weeks

def simulate(state: LeagueState, proj: dict[int, dict[str, float]],
             sd: dict[str, float], n: int = 10_000, seed: int = 2026) -> dict[int, Odds]
```

Algorithm (vectorized; the part the tests don't pin):
- Universe = sorted union of all player ids in `proj`. Draw `Z = rng.standard_normal((n, n_weeks, len(universe)))` once. Simulated points = `max(0, proj + sd[pos] * Z)`. Because draws are indexed by player id, re-running with a traded roster uses identical draws for every player (common random numbers).
- Per remaining week, each team's starters = `optimal_lineup` on projections (not simulated values); team score = sum over starters.
- Regular season: add matchup results to base wins/pf from `state.teams`. Playoffs: seed per simulation, play bracket weeks 15–17 using those weeks' simulated scores; higher score wins (tie → higher seed).
- If `current_week > last regular week`, regular season is fixed and only the remaining bracket is simulated. If all playoff weeks are past, raise `SeasonOver`.

- [ ] **Step 1: Tests** (small synthetic 12-team state built in the test):
  - `test_title_odds_sum_to_one` — `sum(o.title) == 1 ± 1e-9`; `sum(o.playoffs) == 6`.
  - `test_deterministic_when_sd_zero` — sd all 0, the top projected team wins title with odds 1.0.
  - `test_eliminated_team_zero` — a team mathematically out has `playoffs == 0`.
  - `test_same_seed_same_result` — two runs identical.
  - `test_real_fixture_sane` — on fixture state: team 8 playoffs > 0.95; teams 6 and 7 playoffs < 0.01. Runtime < 5 s.
- [ ] **Step 2–5:** fail → implement → pass → commit `feat: season simulator`.

### Task 9: Trades and dynasty values

**Files:** Create `src/dynasty/values.py`, `src/dynasty/trade.py`, `tests/test_values.py`, `tests/test_trade.py`, fixture `fantasycalc.json`

**Produces:**
- `load_values(client: Client) -> dict[str, float]` — keyed by Sleeper player id, plus pick names like `"2027 1st (Early)"`, `"2028 2nd"`.
- `pick_value(pick: Pick, values: dict[str, float], state: LeagueState) -> tuple[float, str | None]` — returns `(value, warning)`. Name: `f"{season} {ordinal(round)}"`; for the nearest season append ` (Early|Mid|Late)` from the original owner's current standing rank (worst 4 Early, middle 4 Mid, best 4 Late) if that key exists. Missing key → `(0.0, "no value for 2030 1st")`. *(Review Focus 3)*
- `roster_value(team_id: int, state: LeagueState, values) -> float` — players + picks.
- `@dataclass Trade: team_a: int; team_b: int; a_gives: list[str | Pick]; b_gives: list[str | Pick]`
- `parse_asset(text: str, owner: int, state: LeagueState) -> str | Pick` — `"2028 1st"` → owner's own 2028 R1; `"2027 3rd (7)"` → pick originally team 7's (must be owned by `owner`); otherwise fuzzy-match player name (difflib, case-insensitive, cutoff 0.6) among `owner`'s players. Zero or multiple close matches → `AmbiguousName(text, candidates)`. *(Review Focus 2)*
- `find_team(text: str, state: LeagueState) -> int` — roster_id, owner display name, or team name.
- `apply_trade(state: LeagueState, trade: Trade) -> LeagueState` — deep copy with assets swapped; traded players lose taxi status.

- [ ] **Step 1: Tests:**
  - `test_player_ids_map` — Jahmyr Gibbs sleeperId `9221` has value 11006 in fixture.
  - `test_pick_early_mid_late` — 2027 R1 of the worst team → `"2027 1st (Early)"` value.
  - `test_missing_pick_warns` — 2030 R1 → `(0.0, warning)`.
  - `test_parse_own_pick` / `test_parse_acquired_pick` / `test_pick_not_owned_errors`.
  - `test_fuzzy_name` — `"tony polard"` on team 5 → Pollard's id.
  - `test_ambiguous_name` — a name matching two roster players raises `AmbiguousName` with both listed.
  - `test_apply_trade_swaps` — after applying, player is on the other roster and the pick's owner changed; original state unchanged.
- [ ] **Step 2–5:** fail → implement → pass → commit `feat: trades and dynasty values`.

### Task 10: CLI

**Files:** Create `src/dynasty/cli.py`, `tests/test_cli.py`

**Produces:** typer `app` with:
- `dynasty odds [--league ID] [--sims N] [--refresh]` — table of all teams: record, playoff %, title %, sorted by title %.
- `dynasty trade --give TEXT... --get TEXT... --with TEAM [--team 5] [--league ID] [--sims N] [--refresh]` — table for both teams: Playoff odds, Title odds, Proj pts/wk (start), Dynasty value with Before / After / Change, as in the spec. Footer: sims count, value source, seeding rule. Ambiguous names: print candidates and `typer.prompt` for a choice.
- Offseason mode (when `simulate` raises `SeasonOver` or no remaining weeks have projections): rows Dynasty value and "Pts/game (last season, starters)" using `last_season_ppg`; Playoff/Title rows show `unavailable`. *(Review Focus 5)*

- [ ] **Step 1: Tests** (typer `CliRunner`, fake client):
  - `test_odds_lists_12_teams`.
  - `test_trade_table_has_rows` — output contains "Title odds" and "Dynasty value" for both team names.
  - `test_offseason_mode` — state with `current_week = 18` → output contains "unavailable" and "Dynasty value".
- [ ] **Step 2–5:** fail → implement → pass → commit `feat: cli`. Push.

### Task 11: Back-test the Evans/Pollard trade (live)

- [ ] **Step 1:** `uv run dynasty odds` — check sanity: top seeds high, 1-11 team near 0, title % sums to ~100.
- [ ] **Step 2:** Undo the Dec 1 trade to see its effect: `uv run dynasty trade --give "Mike Evans" --give "Tony Pollard" --get "2028 1st (5)" --with 11`. The negated "Change" column is what the trade did for the Team 5.
- [ ] **Step 3:** Record both outputs and a one-paragraph read in `docs/backtests/2026-12-02-evans-pollard.md`. Commit and push.

## Deferred (later plan)

- Offseason simulation from season-long projections (Sleeper's 2027 projections are empty until ~summer 2027; can't be built or tested yet).
- Calibration against earlier 2026 weeks.
