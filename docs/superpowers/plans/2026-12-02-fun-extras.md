# Fun Extras Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans. Steps use checkbox (`- [ ]`) syntax.

**Goal:** League map tab, shareable trade card, Abe's one-liners.
**Architecture:** `insights.abe_line`; `Workspace.league_map`; `/api/league`, `/api/headshot/{pid}`; page renders map (Chart.js scatter + small inline plugin) and card (canvas).
**Tech Stack:** Python 3.12, FastAPI, httpx, pytest, vanilla JS, Chart.js 4.
**Spec:** `docs/superpowers/specs/2026-12-02-fun-extras-design.md`

## Global Constraints
- Repo is public: no league id, team names or usernames committed; one-liners are original text.
- Headshot proxy: pid must match `^\d{1,10}$` (400 otherwise); upstream failure → 404.

## Review Focus
1. Offseason: map uses starters' ppg and labels the axis; no crash when base odds are None.
2. Card with a pick-only side (no headshots) and with a missing headshot (404) still renders.
3. Clicking a map dot for my own team does nothing.
4. One-liner is stable for the same trade and changes pool on verdict change.
5. Headshot proxy rejects non-numeric ids (no path tricks).

---

### Task 1: One-liners + league map (backend)
**Files:** `src/dynasty/insights.py`, `src/dynasty/workspace.py`; tests `tests/test_insights.py`, `tests/test_workspace.py`
**Interfaces:** `abe_line(verdict: str, assets: list[str], picks_given: int = 0) -> str`; `evaluate()` recommendation gains `quip`; `Workspace.league_map() -> {"y_label": str, "in_season": bool, "teams": [{id, name, mine, value, y, quadrant}]}` with quadrant in `contender|allin|rebuild|middle`.
- [ ] Tests: `test_abe_line_stable_and_per_verdict`, `test_abe_line_many_picks`, `test_league_map_quadrants` (12 teams, each quadrant label valid, medians split: count of value>=median ≥ 6), `test_league_map_offseason` (y_label mentions points per game), `test_evaluate_has_quip`.
- [ ] RED → implement → GREEN → commit.

### Task 2: API
**Files:** `src/dynasty/web/app.py`; tests `tests/test_web.py`
**Interfaces:** `GET /api/league` → `league_map()`; `GET /api/headshot/{pid}` → image/jpeg via module-level `fetch_headshot(pid) -> bytes | None` (monkeypatchable), cached in a dict.
- [ ] Tests: `test_league_endpoint`, `test_headshot_proxy_ok` (monkeypatched bytes, content-type jpeg), `test_headshot_rejects_bad_id` (400), `test_headshot_missing` (404).
- [ ] RED → implement → GREEN → commit.

### Task 3: Page
**Files:** `src/dynasty/web/static/{index.html,app.js,app.css}`, `docs/USAGE.md`, `docs/ROADMAP.md`
- [ ] Tabs Players | League map; scatter with team labels, median lines, quadrant names, my team highlighted, click → partner; small legend table.
- [ ] One-liner under the recommendation (italic, escaped).
- [ ] Share card button → modal with canvas PNG (1200×630), Copy + Download.
- [ ] Docs updated. Browser check on live league. Commit.
