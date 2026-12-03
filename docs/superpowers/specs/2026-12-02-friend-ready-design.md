# Friend-ready Abe — short design

Date: 2026-12-02. Owner approved ("do opt 1", "agreed with the plan").

## Why
Let friends run Abe on their own computers without programming setup, and
make the trade values right for leagues that aren't superflex/12-team/PPR.

## What
1. **One-line run** from the public repo, nothing published elsewhere:
   `uvx --from git+https://github.com/osterbergerwalter/gm_terschel abe`.
   New console command `abe` (= the web workspace); `dynasty …` keeps working.
2. **Start screen** when no league is known: Sleeper username → leagues for
   the current season → team → load. The choice is saved in
   `~/.abe/settings.json` and used next time. **Switch league** in the header
   returns to the start screen. Env vars / `--league --team` still win.
3. **League-matched values**: FantasyCalc query built from the league —
   dynasty (dynasty or keeper leagues) vs redraft, 1 or 2 QBs (superflex or
   2+ QB slots), number of teams, PPR 0 / 0.5 / 1 (nearest to the league's
   `rec` points). The header shows the settings used.
4. **Data cache** moves to `~/.abe/cache` (works from any folder).
5. README section **Share Abe with friends**.

## Calls made by Claude
- Keeper leagues use dynasty values (players carry over).
- Settings live in `~/.abe/` on every OS (simple, easy to find and delete).
- Loading a league blocks the setup request (~20 s first time) with a
  spinner, rather than a background job.

## Non-goals
Hosting as a website; publishing to PyPI; leagues on other platforms.
