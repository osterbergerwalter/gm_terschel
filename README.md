# Abe

*Honest trades for your dynasty league.*

Abe is a trade tool for a Sleeper dynasty league. He shows how a proposed
trade changes your playoff and title odds this season (via Monte Carlo
simulation) next to the change in dynasty value (FantasyCalc), and only calls
a deal worth proposing when it helps you and is fair to the other team.

## Share Abe with friends

Abe runs on each person's own computer and works with any Sleeper league
(dynasty, keeper or redraft; superflex or 1 QB; any size; PPR, half or
standard). Send your friends these two steps.

**1. Install uv** (one time). On a Mac, open Terminal and paste:

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
```

On Windows, open PowerShell and paste:

```powershell
powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
```

Then close the window and open a new one.

**2. Start Abe** (every time):

```bash
uvx --from https://github.com/osterbergerwalter/gm_terschel/archive/refs/heads/main.zip abe
```

To get the newest version of Abe, add `--refresh` once:
`uvx --refresh --from https://github.com/osterbergerwalter/gm_terschel/archive/refs/heads/main.zip abe`.

Your browser opens. The first time, type your Sleeper username, pick your
league and your team. Abe remembers them. **Switch league** in the header
changes it later. To stop Abe, press Ctrl+C in the terminal window.

Abe keeps its files in a `.abe` folder in your home folder (your league
choice and downloaded data). Delete that folder to start fresh.

## For developers

```bash
uv run abe              # same as above, from a clone of this repo
uv run dynasty odds
uv run dynasty trade --give "2028 1st" --get "Some Player" --with 11
uv run pytest -q
```

Set `DYNASTY_LEAGUE_ID` and `DYNASTY_TEAM` to skip the start screen.

The web workspace has a player board (search, filters, dart-throw flag), a
player profile drawer (season stats, rest-of-season projection, schedule,
size percentiles, games-missed history, value trend) and a live trade panel
(fairness within ±10%, recommendation, call-outs, title/playoff odds). The
**Warren** tab finds free agents worth a roster spot: handcuffs, young WRs
getting play, dart throws and kickers.

Test fixtures are real Sleeper API responses with team names, usernames and
ids replaced by placeholders.

**How to use it:** [docs/USAGE.md](docs/USAGE.md). **What's next:** [docs/ROADMAP.md](docs/ROADMAP.md).

Design: `docs/superpowers/specs/`. Plan: `docs/superpowers/plans/`.
