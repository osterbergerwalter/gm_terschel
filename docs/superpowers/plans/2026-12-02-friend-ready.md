# Friend-ready Abe Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans. Steps use checkbox (`- [ ]`) syntax.

**Goal:** `abe` command with a start screen, saved settings, league-matched values, home cache.
**Spec:** `docs/superpowers/specs/2026-12-02-friend-ready-design.md`

## Global Constraints
- Public repo: no league id, usernames or team names in code, fixtures or docs.
- The fixture league (superflex, 12 teams, rec 1, dynasty) must map to today's FantasyCalc URL, so existing fixtures keep working.

## Review Focus
1. Unknown Sleeper username, or a user with no leagues this season → clear message, no crash.
2. Saved settings pointing at a league that no longer loads → start screen with the error, not a dead server.
3. `/api/*` calls before setup → 409 "setup needed", and the page shows the start screen.
4. Half-PPR (rec 0.5) and 1-QB leagues → correct FantasyCalc query.
5. Port 8765 already in use → pick the next free port.

---

### Task 1: League-matched values
**Files:** `league.py` (LeagueState gains `league_type: int = 2`, `n_teams: int = 12`), `values.py`; tests `test_values.py`.
**Interfaces:** `ValueSettings(dynasty: bool, num_qbs: int, num_teams: int, ppr: float)`; `value_settings(state) -> ValueSettings`; `fantasycalc_url(vs) -> str`; `describe(vs) -> str`; `load_values(client, state=None)`, `load_market(client, state=None)` (None → today's default URL); `FANTASYCALC_URL` stays the default.
- [ ] Tests: fixture state → default URL; 1-QB 10-team half-PPR redraft → `isDynasty=false&numQbs=1&numTeams=10&ppr=0.5`; rec 0.3 → ppr 0.5; keeper → dynasty; two QB slots without SF → 2 QBs.

### Task 2: Settings, cache, setup API
**Files:** new `src/dynasty/settings.py`; `cli.py` (`make_client` uses `~/.abe/cache`); `web/app.py`; tests `test_settings.py`, `test_web.py`.
**Interfaces:** `abe_dir() -> Path` (env `ABE_HOME` overrides, for tests); `load_settings() -> dict`; `save_settings(d)`; `sleeper_leagues(username, client) -> list[{league_id, name, season, teams: [{roster_id, name}]}]` (raises ValueError for unknown user). App: `create_app(ws | None, reload=None, loader=None)`; `GET /api/setup/leagues?username=`; `POST /api/setup {league_id, roster_id}` → loads via `loader`, saves settings; other `/api/*` return 409 when no workspace; `/api/meta` gains `values: str`.
- [ ] Tests: settings round-trip in tmp `ABE_HOME`; leagues lookup via FakeClient; 409 before setup; setup then meta works; unknown user → 404 with message.

### Task 3: `abe` command + start screen
**Files:** `pyproject.toml` (`abe = "dynasty.cli:abe_main"`), `cli.py`, `web/static/*`, README, USAGE; tests `test_cli.py`.
- [ ] `abe_main` runs the web app: league/team from options/env, else saved settings, else start screen; free port from 8765 upward; saved league that fails → start screen with the error.
- [ ] Page: start screen (username → league list → team list → Load, spinner), Switch league link, values tag.
- [ ] README "Share Abe with friends"; browser check (fresh `ABE_HOME`, set up the real league via the screen). Commit.
