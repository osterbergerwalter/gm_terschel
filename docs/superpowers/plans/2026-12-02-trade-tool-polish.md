# Trade Tool Polish Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Trade-tool label + TE-premium tag, multi-select position filter with FLEX/SUPER FLEX, usage percentiles, equal-value players, and playoff-weeks column, opponents and call-out.

**Architecture:** New pure helpers in `playerstats.py` / `insights.py`; `Workspace` exposes new fields on board rows, the profile and `/api/meta`; the page renders them. No changes to simulation.

**Tech Stack:** Python 3.12, FastAPI, pytest, vanilla JS.

**Spec:** `docs/superpowers/specs/2026-12-02-trade-tool-polish-design.md`

## Global Constraints

- Percentile pool: rostered players at the same position with gp ≥ 3 this season.
- Playoff weeks: `state.playoff_start` … `playoff_start + 2` (those in `remaining_weeks`).
- Tough playoff schedule threshold: `TOUGH_SOS_RANK` (11).
- Equal-value lists: 5 same-position, 5 other-position, nearest by |value − his value|, value > 0, excluding him.
- Repo is public: no league id, team names or usernames in code, fixtures or docs.

## Review Focus

1. Out of season (no projections): `playoff_ppg`, playoff opponents and the playoff call-out are null/absent, not errors.
2. Player with < 3 games: percentiles are None and the page shows only the raw stat.
3. Player with value 0 opening the profile: equal-value lists still return (nearest to 0 among valued players is fine).
4. No position buttons selected shows every player; FLEX + QB together behaves as SUPER FLEX.
5. League without TE premium: no tag, `te_premium` = 0.

---

### Task 1: Usage percentiles

**Files:** Modify `src/dynasty/playerstats.py`; Test `tests/test_playerstats.py`

**Interfaces:** Produces `usage_percentiles(stats: dict[str, SeasonStats], state: LeagueState, min_gp: int = 3) -> dict[str, dict[str, float | None]]` with keys `snap_share`, `carries_pg`, `targets_pg` (reuse `_pct`; a None stat or gp < min_gp → None; players outside the pool get all-None).

- [ ] Test `test_usage_percentiles_within_position`: three RBs with gp 5 and carries_pg 10/15/20 → the 20 one is 83.3 (`_pct` with half-ties), a QB with carries 30 doesn't affect RBs; an RB with gp 2 → all None.
- [ ] Run, expect fail; implement; run, expect pass; commit `feat: usage percentiles`.

### Task 2: Playoff weeks and equal-value players in the workspace

**Files:** Modify `src/dynasty/workspace.py`, `src/dynasty/insights.py`; Test `tests/test_workspace.py`, `tests/test_insights.py`

**Interfaces:**
- Board rows gain `playoff_ppg: float | None`.
- Profile `season` gains `usage_pct` (Task 1 dict for him) and `playoff_ppg`; `schedule` gains `playoff_opponents: list[{"week": int, "opp": str | None}]` (None = bye); profile gains `equal_value: {"same_pos": [row], "other_pos": [row]}`, row = `{id, name, pos, team_id, team_name, mine, value}`.
- `CalloutContext` gains `playoff_sos: dict[str, int | None]` (default empty); `callouts()` adds `Callout("schedule", "Tough playoff schedule: {name}'s opponents in weeks {a}–{b} rank {rank} of 32 against {pos}s (1 = hardest).")` for incoming players at rank ≤ TOUGH_SOS_RANK. Weeks text comes from a new `playoff_weeks: list[int]` context field.

- [ ] Tests: `test_playoff_callout_fires` / `test_playoff_callout_quiet_when_easy` (insights); `test_board_has_playoff_ppg`, `test_profile_equal_value` (5 + 5, same-pos all share his pos, other-pos none do, himself absent, sorted by closeness), `test_profile_playoff_opponents` (3 entries, weeks = playoff weeks), `test_profile_usage_pct` (workspace); extend `test_offseason_nulls` to assert `playoff_ppg is None` and `playoff_opponents == []`.
- [ ] Run, expect fail; implement; run full suite, expect pass; commit `feat: playoff weeks, equal-value players, usage percentiles in profile`.

### Task 3: API meta and page

**Files:** Modify `src/dynasty/web/app.py`, `src/dynasty/web/static/{index.html,app.js,app.css}`, `docs/USAGE.md`, `docs/ROADMAP.md`; Test `tests/test_web.py`

**Interfaces:** `/api/meta` gains `te_premium: float` (`scoring.get("bonus_rec_te", 0)`).

- [ ] Test `test_meta_te_premium` (fixture league → 0.5); run fail → implement → pass.
- [ ] Page: title "Dynasty GM · Trade Tool"; TE-premium tag from meta; replace `#f-pos` select with toggle buttons (QB RB WR TE K FLEX SUPER FLEX; union of covered positions; none = all); `PO/g` column after ROS/g; drawer shows "62% · 81st pct" for the three usage stats, playoff opponents row, and an "Equal value" section (two lists, + get / + give via existing handlers). Escape every server string with `esc()`.
- [ ] Docs: USAGE (new filter, PO/g, percentiles, equal value, TE premium note that values aren't TEP-adjusted); ROADMAP (TE-premium value source; kicker value, since FantasyCalc gives kickers 0, e.g. derived from points over replacement; mark playoff call-out done).
- [ ] Browser check on the live league: toggles, FLEX+QB, column sort, drawer sections, playoff call-out on a trade, no console errors. Commit `feat: trade tool page polish`.
