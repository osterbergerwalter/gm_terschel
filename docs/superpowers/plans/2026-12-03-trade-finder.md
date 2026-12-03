# Trade Finder Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Abe suggests fair, helpful trade packages: for players you want (A), and for a position you need across the league (B).

**Architecture:** Two new `Workspace` methods in `src/dynasty/workspace.py` (`offers`, `find_upgrades`) reuse the existing fairness, benefit and simulation code; two JSON routes in `src/dynasty/web/app.py`; UI in `app.js` (drawer + trade panel). B calls A's package search per target.

**Tech Stack:** Python 3.12, FastAPI, pytest (FakeClient fixtures in `tests/conftest.py`), vanilla JS. Run tests with `~/.local/bin/uv run pytest -q`.

**Spec:** `docs/superpowers/specs/2026-12-03-trade-finder-design.md`

## Global Constraints
- Public repo: never commit league ids, team names, usernames or user ids from the owner's real league. Tests use the fixture league only.
- Every suggested package is fair: `insights.fairness(give_value, get_value).fair` is True.
- A package is shown only if `insights._benefit(...)` says it helps the owner in the chosen mode.
- Win-now never offers the owner's current starters (`starter_points(state, my_team, self._rank_pts())[1]`).
- Packages are 1–3 assets; picks with value 0 are excluded.
- Speed: `offers` < 3 s, `find_upgrades` < 6 s on the fixture league (tests assert this).
- Work on branch `trade-finder`. Ask the owner before merging or pushing.

## Review Focus
1. **Target with value 0** (e.g. a kicker): return no packages and the note "Abe has no trade value for <name>, so it can't size an offer." — test in Task 1.
2. **Nothing fits** (owner's tradeable assets can't reach the band): note "No fair package from your roster." — test in Task 1.
3. **Offseason** (`ws.proj is None`): benefit uses ppg change; no simulation runs — test in Task 1 (reuse the offseason monkeypatch from `test_offseason_nulls`).
4. **Bad input:** partner = my team / unknown, a "get" player not on the partner, pos not in QB/RB/WR/TE → `ValueError` → HTTP 400 — tests in Tasks 1–4.
5. **Stale UI responses:** a finder response arriving after the trade changed must be ignored (sequence counter like `evalSeq` in app.js) — browser check in Tasks 2 and 4.

---

### Task 1: `Workspace.offers` — fair packages for players you want

**Files:**
- Modify: `src/dynasty/workspace.py`
- Test: `tests/test_workspace.py`

**Interfaces:**
- Produces: `Workspace.offers(get: list[str], partner: int, mode: str = "winnow", n: int = 5, sims: int = SIMS) -> dict`
  returning `{"packages": [Package], "note": str | None}` where `Package = {"give": [{"id", "label", "value"}], "give_value": float, "get_value": float, "fairness": dict (vars(Fairness)), "benefit": float, "why": str, "fills_need": list[str]}`. Package `give` ids use the same ids as `evaluate` (`pick_id(pk)` for picks), so the UI can load them directly.
- Also produces helper `Workspace._benefit_of(after: LeagueState, mode: str, g: list, r: list, sims: int) -> tuple[bool, float, str]` (good, score, why) used by Task 3. Score = title_delta (in season, Win-now), ppg_delta (offseason, Win-now), value_delta (Long-term).

- [ ] **Step 1: Write failing tests** in `tests/test_workspace.py`:
  - `test_offers_are_fair_and_small(workspace)`: target = `_partner_player(workspace, 3000)`; `res = workspace.offers([target], 11)`; for each package: `1 <= len(give) <= 3`, `fairness["fair"] is True`, every give id is in `workspace.state.teams[5].players` or in `{pick_id(p) for p in workspace.state.picks[5]}`; `len(packages) <= 5`.
  - `test_offers_winnow_keeps_starters(workspace)`: starters = `starter_points(workspace.state, 5, workspace._rank_pts())[1]`; no give id in starters.
  - `test_offers_ranked_by_benefit(workspace)`: benefits are non-increasing.
  - `test_offers_none_helpful_says_so(workspace, monkeypatch)`: `monkeypatch.setattr(insights, "WINNOW_GOOD", 1.0)` → `packages == []` and `note == "No fair package from your roster helps you here."`.
  - `test_offers_zero_value_target(workspace)`: pick a partner player with value 0 (skip if none) → `packages == []`, note starts with `"Abe has no trade value for"`.
  - `test_offers_bad_partner(workspace)`: `offers([target], 5)` raises `ValueError`.
  - `test_offers_fast(workspace)`: under 3 s.
  - `test_offers_offseason(ws_client, monkeypatch)`: offseason workspace (copy the pattern from `test_offseason_nulls`) → call works, every `why` mentions "points/game" or packages are empty with a note.
- [ ] **Step 2: Run** `~/.local/bin/uv run pytest -q tests/test_workspace.py -k offers` — Expected: FAIL (`AttributeError: offers`).
- [ ] **Step 3: Implement.** Validate partner and `get` via `self._asset(a, partner)`. Target total = sum of `_asset_value`. Pool = owner's players (excluding Win-now starters) and picks with value in `[0.05 * target, 1.10 * target]`, value > 0. Enumerate `itertools.combinations` of size 1–3, keep `fairness(...).fair`; sort by `(abs(diff), size)`; take the first 20; for each, `after = apply_trade(...)`, score with `_benefit_of` (simulate with `n=sims` when `self.proj`, else ppg via `starter_points(..., self.last_ppg)`, Long-term via `roster_value` and ages like `evaluate`). Keep good ones, sort by `(-score, size, not fills_need)`, cut to `n`. `fills_need` = positions of given players that are in `self._weak_positions(partner)`. Notes exactly as in Review Focus / tests.
- [ ] **Step 4: Run** the same command — Expected: PASS. Then the full suite — Expected: all pass.
- [ ] **Step 5: Commit** `feat: trade finder — fair packages for players you want`.

### Task 2: `/api/offers` and the "Find offers" UI

**Files:**
- Modify: `src/dynasty/web/app.py`, `src/dynasty/web/static/app.js`, `src/dynasty/web/static/index.html`, `src/dynasty/web/static/app.css`
- Test: `tests/test_web.py`

**Interfaces:**
- Consumes: `Workspace.offers` (Task 1).
- Produces: `POST /api/offers` body `{"get": [str], "partner": int, "mode": "winnow"|"longterm"}` → the `offers` dict; `ValueError` → 400; before setup → 409 (use `_ws()`).

- [ ] **Step 1: Failing tests** `test_offers_route(api)` (200, `"packages" in json`), `test_offers_route_bad_partner(api)` (partner 5 → 400), `test_offers_need_setup(setup_api)` (409).
- [ ] **Step 2: Run** `~/.local/bin/uv run pytest -q tests/test_web.py -k offers` — Expected: FAIL (404/405).
- [ ] **Step 3: Implement** the route (pydantic `OffersIn` like `TradeIn` without `give`). UI:
  - Drawer: for players not on my team, a **Find offers** button next to **+ get**; it does `addGet(pid, team)` then runs the finder.
  - Trade panel: **Find offers** button under "You get", enabled when `S.get.length && S.partner`.
  - Results in a new `<section id="offers">` in the trade panel: each package shows chips with headshots, value total, `why`, a "fills their need: RB" tag, and **Load** (sets `S.give` to the package ids, adds labels to `S.labels`, calls `tradeChanged()`). Show `note` when present. "Finding fair offers…" while loading.
  - Stale guard: an `offerSeq` counter; ignore responses if it changed or `S.get`/`S.partner` changed.
- [ ] **Step 4: Run** tests — PASS; full suite green. Browser check (`uv run abe --no-open` with the owner's saved league, or the fixture): open a player on another team → Find offers → Load fills "You give" and the verdict is not "pass"; change partner during loading → old results don't appear.
- [ ] **Step 5: Commit** `feat: Find offers in the drawer and trade panel`.

### Task 3: `Workspace.find_upgrades` — "I need a …"

**Files:**
- Modify: `src/dynasty/workspace.py`
- Test: `tests/test_workspace.py`

**Interfaces:**
- Consumes: `offers(..., n=1, sims=1000)` and `_benefit_of` (Task 1).
- Produces: `Workspace.find_upgrades(pos: str, mode: str = "winnow", n: int = 8) -> dict` returning `{"deals": [{"target": self._row(pid), "partner": int, "partner_name": str, "package": Package}], "note": str | None}`.

- [ ] **Step 1: Failing tests:** `test_upgrades_position_and_owner` (every target has `pos == "RB"`, `team_id != 5`, `partner == team_id`), `test_upgrades_packages_fair` (every package fair), `test_upgrades_sorted` (package benefit non-increasing), `test_upgrades_bad_pos` (`"K"` → `ValueError`), `test_upgrades_fast` (< 6 s), `test_upgrades_none_note` (monkeypatch `WINNOW_GOOD` to 1.0 → `deals == []`, note `"No fair upgrade at RB right now."`).
- [ ] **Step 2: Run** `~/.local/bin/uv run pytest -q tests/test_workspace.py -k upgrades` — Expected: FAIL.
- [ ] **Step 3: Implement.** pos must be in `{"QB","RB","WR","TE"}`. Candidates = other teams' players at `pos` that improve the owner per the spec's "improves your lineup" rule; order by improvement, take 12; for each, `offers([pid], owner, mode, n=1, sims=1000)`; keep those with a package; sort by package benefit; cut to `n`.
- [ ] **Step 4: Run** — PASS; full suite green.
- [ ] **Step 5: Commit** `feat: find upgrades at a position across the league`.

### Task 4: `/api/finder`, the "I need a …" UI, and docs

**Files:**
- Modify: `src/dynasty/web/app.py`, `app.js`, `index.html`, `app.css`, `docs/USAGE.md`, `docs/ROADMAP.md`
- Test: `tests/test_web.py`

**Interfaces:**
- Consumes: `find_upgrades` (Task 3).
- Produces: `GET /api/finder?pos=RB&mode=winnow` → the `find_upgrades` dict; bad pos → 400; before setup → 409.

- [ ] **Step 1: Failing tests** `test_finder_route`, `test_finder_bad_pos` (400), `test_finder_needs_setup` (409).
- [ ] **Step 2: Run** `~/.local/bin/uv run pytest -q tests/test_web.py -k finder` — Expected: FAIL.
- [ ] **Step 3: Implement** the route. UI: in the trade panel, "I need a [QB|RB|WR|TE] **Find**". Results list: target headshot, name, their team, the package, `why`, **Load** (calls `setPartner`, sets `S.get=[target]`, `S.give=package ids`, `tradeChanged()`). Same stale guard. Docs: a "Trade finder" section in USAGE.md; move milestone 2's "suggested packages" to Done in ROADMAP.md (keep "similar players" there if not built).
- [ ] **Step 4: Run** tests — PASS; full suite green. Browser check: Find RB → Load a deal → partner, chips and verdict update.
- [ ] **Step 5: Commit** `feat: "I need a…" trade finder UI and docs`.

Then: whole-branch review (fresh reviewer), fix Critical/Important with tests, privacy scan (`git diff main..HEAD` for the owner's league id, username, email), and ask the owner to merge and push.
