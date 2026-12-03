# Pick Projections Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Value next season's picks by the odds of landing Early/Mid/Late (from the simulation, or the real bracket once known), show a likely slot range, and count picks 10% less per year in Abe's own Long-term judgment.

**Architecture:** Pure draft-order functions in `playoffs.py`. `simulate` records each team's slot per simulated season. `values.py` turns slot odds into a blended value. Bracket results for the playoffs and offseason come from Sleeper's `winners_bracket`. `Workspace` computes pick odds once at load and passes them everywhere `pick_value` is called. The Long-term discount applies only to the value change fed to `recommend` and `_benefit_of`.

**Tech Stack:** Python 3, numpy, FastAPI web app, vanilla JS, pytest with `FakeClient` fixtures.

**Spec:** `docs/superpowers/specs/2026-12-03-pick-projections-design.md`

## Global Constraints

- No league id, team names, usernames or ids in committed code or fixtures. New fixtures use the existing placeholder roster ids.
- Tiers: slot rank (0-based) `< n/3` is Early, `< 2n/3` Mid, else Late (the same rule as today's `values._tier`).
- Only picks with `season == state.season + 1` get odds. Later seasons keep the flat `"{season} {round}"` value.
- `PICK_YEAR_DISCOUNT = 0.10`, compounding: weight `0.9 ** (pick.season - state.season)`.
- Fairness, counter/lopsided fixes, displayed values, the league map and the share card stay at market (undiscounted) value.
- `nonplayoff_order` is `"record"` (default: fewest wins first, ties to lower points-for) or `"points"` (lowest points-for first). Env `DYNASTY_NONPLAYOFF_ORDER` overrides the saved setting.
- The likely range is the 10th–90th percentile of the slot distribution, written `round.slot` with two digits (`1.03–1.06`). A known slot is written `1.04`.

## Review Focus

- **No odds available** (preseason, no projections, bracket not out yet, non-6-team bracket): picks must fall back to today's record-based tier without errors. Test in Task 4.
- **A pick owned by a third team or already traded**: its odds follow `original_roster_id`, never the owner. Test in Task 4.
- **Ties in wins and points-for** between non-playoff teams: the order must be deterministic (fall back to roster id). Test in Task 1.
- **Unknown `nonplayoff_order` value** in settings or env: use `"record"` and don't crash. Test in Task 5.
- **Same trade, both sides with picks, Long-term**: the fairness numbers must equal today's market numbers while the verdict uses discounted ones. Test in Task 5.

---

### Task 1: Draft order from a finished season

**Files:**
- Modify: `src/dynasty/playoffs.py`
- Test: `tests/test_playoffs.py`

**Interfaces:**
- Produces:
  - `order_nonplayoff(rids: list[int], wins: dict[int, float], pf: dict[int, float], rule: str = "record") -> list[int]`: worst first. `"record"`: key `(wins, pf, rid)`. `"points"`: key `(pf, rid)`. Unknown rule → `"record"`.
  - `order_playoff(seeds: list[int], out_round: dict[int, int], champion: int) -> list[int]`: earliest pick first. `out_round[rid]` is the round a team lost in (1-based; the runner-up lost in the last round). Order: by `out_round` ascending, then worse seed first (higher index in `seeds`), champion last.
  - `draft_slots(nonplayoff: list[int], playoff: list[int]) -> dict[int, int]`: roster id → slot 1…n (non-playoff first).
  - `tier_of(slot: int, n: int) -> str`: `"Early" | "Mid" | "Late"` for 1-based slot.

- [ ] **Step 1: Write failing tests**

```python
def test_order_nonplayoff_record_then_points():
    wins = {1: 3, 2: 3, 3: 5}; pf = {1: 900, 2: 850, 3: 800}
    assert order_nonplayoff([1, 2, 3], wins, pf) == [2, 1, 3]
    assert order_nonplayoff([1, 2, 3], wins, pf, "points") == [3, 2, 1]
    assert order_nonplayoff([1, 2, 3], wins, pf, "bogus") == [2, 1, 3]

def test_order_nonplayoff_full_tie_is_deterministic():
    assert order_nonplayoff([5, 4], {4: 3, 5: 3}, {4: 800, 5: 800}) == [4, 5]

def test_order_playoff_champion_last_same_round_by_seed():
    seeds = [10, 20, 30, 40, 50, 60]          # seed 1 … 6
    out = {40: 1, 50: 1, 10: 2, 30: 2, 20: 3}  # 60 won it all
    assert order_playoff(seeds, out, champion=60) == [50, 40, 30, 10, 20, 60]

def test_draft_slots_and_tiers():
    assert draft_slots([7, 8], [9]) == {7: 1, 8: 2, 9: 3}
    assert [tier_of(s, 12) for s in (1, 4, 5, 8, 9, 12)] == ["Early", "Early", "Mid", "Mid", "Late", "Late"]
    assert [tier_of(s, 10) for s in (3, 4, 7, 8)] == ["Early", "Mid", "Mid", "Late"]
```

- [ ] **Step 2: Run** `uv run pytest tests/test_playoffs.py -q`. Expected: FAIL (import errors).
- [ ] **Step 3: Implement the four functions in `playoffs.py`** as specified above.
- [ ] **Step 4: Run** `uv run pytest tests/test_playoffs.py -q`. Expected: PASS.
- [ ] **Step 5: Commit** `feat: draft order from standings and playoff finish`

### Task 2: Slot odds from the simulation

**Files:**
- Modify: `src/dynasty/simulate.py`, `src/dynasty/league.py` (add `playoff_teams: int = 6` to `LeagueState`, read from `settings["playoff_teams"]`)
- Test: `tests/test_simulate.py`

**Interfaces:**
- Consumes: Task 1 functions.
- Produces: `Odds.draft_slots: tuple[float, ...]`, the probability of slot 1…n (length `state.n_teams`, sums to 1). `simulate(state, proj, sd, n=10_000, seed=2026, nonplayoff_rule: str = "record")`.

- [ ] **Step 1: Write failing tests**

```python
def test_draft_slot_odds_sum_to_one_and_respect_playoffs(state, full_proj, sd):
    odds = simulate(state, full_proj, sd, n=500)
    n = state.n_teams
    for o in odds.values():
        assert len(o.draft_slots) == n and abs(sum(o.draft_slots) - 1) < 1e-9
        if o.playoffs == 0:
            assert sum(o.draft_slots[n - state.playoff_teams:]) == 0
        if o.playoffs == 1:
            assert sum(o.draft_slots[:n - state.playoff_teams]) == 0

def test_champion_odds_match_last_slot(state, full_proj, sd):
    odds = simulate(state, full_proj, sd, n=500)
    for o in odds.values():
        assert o.draft_slots[-1] == pytest.approx(o.title)
```

Use the existing projection fixtures the other simulate tests use (match their fixture names).

- [ ] **Step 2: Run** `uv run pytest tests/test_simulate.py -q`. Expected: FAIL.
- [ ] **Step 3: Implement.** In the per-sample bracket loop, track the round each playoff team lost in (round 1: losers of 3v6 and 4v5; round 2: semifinal losers; round 3: runner-up), then `draft_slots(order_nonplayoff(non-seeded, wins[i], pf[i], rule), order_playoff(seeds, out_round, champ))` and count. Divide counts by `n`. Byes (seeds 1–2) can't lose in round 1.
- [ ] **Step 4: Run** `uv run pytest -q`. Expected: all PASS (existing callers of `vars(Odds)` still work).
- [ ] **Step 5: Commit** `feat: draft slot odds from the season simulation`

### Task 3: Known order from the real bracket

**Files:**
- Modify: `src/dynasty/league.py`
- Create: `tests/fixtures/winners_bracket.json` (Sleeper shape: list of `{"r", "m", "t1", "t2", "w", "l", "p"?}` with placeholder roster ids from `rosters.json`; round 1 finished, rounds 2–3 open)
- Test: `tests/test_league.py`

**Interfaces:**
- Consumes: Task 1 functions.
- Produces: `bracket_slot_odds(state: LeagueState, bracket: list[dict], rule: str = "record") -> dict[int, tuple[float, ...]]`, the same shape as `Odds.draft_slots`. Non-playoff teams get slots from final standings (exact). Playoff teams: a team's elimination round comes from the decided games (`w`/`l` set). A team whose finish is still open is spread evenly over the slots it can still take. If the bracket is empty, or doesn't have `state.playoff_teams` teams, return `{}`.
- Produces: `load_bracket(league_id: str, client) -> list[dict]` (GET `{SLEEPER}/league/{id}/winners_bracket`, `[]` on a non-list).

- [ ] **Step 1: Write failing tests**: with the fixture, every non-playoff team has one slot at 1.0; both round-1 losers sit in slots 7–8 with probability 1 between them (ordered by seed, each exact); each of the remaining four teams has probability 0.25 on each of slots 9–12; `bracket_slot_odds(state, [])` is `{}`.
- [ ] **Step 2: Run** `uv run pytest tests/test_league.py -q`. Expected: FAIL.
- [ ] **Step 3: Implement** both functions. Placement games (`p` set) are not used to order teams; same-round losers go by seed, per the spec.
- [ ] **Step 4: Run** `uv run pytest tests/test_league.py -q`. Expected: PASS.
- [ ] **Step 5: Commit** `feat: draft slots from the real playoff bracket`

### Task 4: Blended pick values and labels

**Files:**
- Modify: `src/dynasty/values.py`
- Test: `tests/test_values.py`

**Interfaces:**
- Consumes: `tier_of` (Task 1). Slot odds `dict[int, tuple[float, ...]]` (Tasks 2–3).
- Produces:
  - `PickOdds = dict[int, tuple[float, ...]]` (type alias: original roster id → slot probabilities).
  - `pick_value(pick, values, state, odds: PickOdds | None = None) -> tuple[float, str | None]`: for `season + 1` picks with odds for `original_roster_id`, the result is `Σ P(tier) · values["{name} ({tier})"]`. Without odds, or if any tier name is missing, it behaves exactly as today.
  - `pick_note(pick, state, odds: PickOdds | None) -> str | None`: `"likely 1.03–1.06"`, `"1.04"` when one slot has probability 1, `"by current standings"` for a `season + 1` pick without odds, `None` for later seasons.
  - `pick_blend(pick, values, state, odds) -> str | None`: hover text, e.g. `"55% Early, 45% Mid → 4,370"` (tiers at 0% left out).
  - `PICK_YEAR_DISCOUNT = 0.10`, `judged_value(asset_value: float, pick, state) -> float` (`asset_value * 0.9 ** (pick.season - state.season)`).

- [ ] **Step 1: Write failing tests**: blend of a synthetic `odds = {6: (0.55, 0, 0, 0, 0.45, 0, …)}` equals `0.55*Early + 0.45*Mid`; a pick traded to another team uses odds of its original team; no odds equals today's results (keep `test_pick_early_mid_late` green); a missing tier name falls back to the flat value with the existing warning; `pick_note` gives `"likely 1.03–1.06"` for a spread, `"1.04"` for a sure slot, `"by current standings"` with no odds, and `None` for 2028; `judged_value(1000, Pick(2028, 1, 5), state)` with `state.season == 2026` is `810`.
- [ ] **Step 2: Run** `uv run pytest tests/test_values.py -q`. Expected: FAIL.
- [ ] **Step 3: Implement.** Percentiles: the smallest slot where the cumulative probability reaches ≥ 0.10, and the smallest where it reaches ≥ 0.90.
- [ ] **Step 4: Run** `uv run pytest -q`. Expected: all PASS.
- [ ] **Step 5: Commit** `feat: odds-weighted pick values and likely-slot labels`

### Task 5: Workspace, setting and Long-term discount

**Files:**
- Modify: `src/dynasty/workspace.py`, `src/dynasty/settings.py`, `src/dynasty/cli.py`, `src/dynasty/insights.py`
- Test: `tests/test_workspace.py`, `tests/test_settings.py`, `tests/test_insights.py`

**Interfaces:**
- Consumes: Tasks 2–4.
- Produces:
  - `settings.nonplayoff_order(league_id: str) -> str`: env `DYNASTY_NONPLAYOFF_ORDER`, else `load_settings().get("nonplayoff_order", {}).get(league_id)`, else `"record"`. Invalid values → `"record"`.
  - `Workspace.load(league_id, my_team, client, nonplayoff_rule: str = "record")`. `cli.load_workspace` passes `nonplayoff_order(league_id)`.
  - `Workspace.pick_odds: PickOdds`: from `base_odds[rid].draft_slots` in season; else from `bracket_slot_odds(state, load_bracket(...), rule)` when `state.last_scored_week >= state.regular_season_end`; else `{}`.
  - Every `pick_value(...)` call in the workspace passes `self.pick_odds`. `Workspace.picks()` items gain `"note"` (`pick_note`) and `"blend"` (`pick_blend`). The `give`/`get` items in `evaluate` and the offers packages gain the same two keys for picks.
  - `Workspace._judged_delta(g, r) -> float`: Σ of `judged_value` for picks (plain value for players) over `r` minus over `g`. In Long-term, `evaluate` passes it to `recommend` as `value_delta`, and `_benefit_of` uses it as the score. The response's `"value_delta"` stays at market value.
  - `insights._benefit` takes `picks_discounted: bool = False`. When it's true and the deal helps, it appends `" (picks counted 10% less per year until they're drafted)"` to the reason. `recommend` passes it through.
  - `dynasty trade` (CLI) prints each pick with its note.

- [ ] **Step 1: Write failing tests**
  - `test_nonplayoff_order_env_settings_and_invalid`: env wins over settings, `"points"` from settings, `"bogus"` → `"record"`.
  - `test_pick_odds_follow_simulation(ws)`: `ws.pick_odds[rid] == ws.base_odds[rid].draft_slots` for every team, and `ws.picks(rid)` items for 2027 have a `note` starting `"likely"` or a known slot.
  - `test_longterm_far_pick_is_pass_but_fairness_unchanged(ws)`: pick a player of yours whose value is just below a partner's 2029 1st (within 10%). Giving the player for that pick gives `fairness` equal to the market numbers and `value_delta > 0`, but the verdict is `"pass"`.
  - `test_benefit_reason_mentions_discount`: `_benefit("longterm", None, 300, 0, None, picks_discounted=True)[1]` ends with `"(picks counted 10% less per year until they're drafted)"`.
- [ ] **Step 2: Run** `uv run pytest tests/test_workspace.py tests/test_settings.py tests/test_insights.py -q`. Expected: FAIL.
- [ ] **Step 3: Implement** as specified.
- [ ] **Step 4: Run** `uv run pytest -q`. Expected: all PASS.
- [ ] **Step 5: Commit** `feat: pick odds in the workspace and a Long-term pick discount`

### Task 6: Page and docs

**Files:**
- Modify: `src/dynasty/web/static/app.js`, `docs/USAGE.md`, `docs/ROADMAP.md`
- Test: `tests/test_web.py`

**Interfaces:**
- Consumes: the `note` and `blend` keys from Task 5.

- [ ] **Step 1: Write a failing test**: `GET /api/picks/{rid}` returns items with `note` and `blend` keys.
- [ ] **Step 2: Run** `uv run pytest tests/test_web.py -q`. Expected: FAIL only if the route filters keys; otherwise it passes, so go straight to Step 3.
- [ ] **Step 3: UI.** The pick dropdown option reads `"{label} · {note} · {value}"` (the note is left out when it's null). Trade chips and offer pieces for picks show the note as muted text, with `blend` as the `title`. Escape everything with `esc`.
- [ ] **Step 4: Docs.** In USAGE.md, add to "Build a trade" how picks are valued, the likely range, the `nonplayoff_order` setting and env var, and the Long-term pick discount. In ROADMAP.md, move pick projections under "Done so far".
- [ ] **Step 5: Run** `uv run pytest -q`, then start `uv run abe`, open a pick dropdown and confirm the notes show. Expected: tests pass and notes show.
- [ ] **Step 6: Commit** `feat: show likely pick slots on the page; docs`
