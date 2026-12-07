# How to use Abe

Tools for a Sleeper **dynasty** league: see how a trade changes your title
odds this season and your long-term dynasty value, and build fair trades in a
browser workspace.

Everything runs on your own computer. League data is downloaded from Sleeper
and FantasyCalc and cached in `~/.abe/cache/`.

## 1. Setup

1. Install [uv](https://docs.astral.sh/uv/) once (see the README for the
   one-line install).
2. Start Abe:

   ```bash
   uvx --from https://github.com/osterbergerwalter/gm_terschel/archive/refs/heads/main.zip abe
   ```

   This needs no git. Add `--refresh` after `uvx` to pick up a newer
   version of Abe. (From a clone of this repo, `uv run abe` does the same.)
3. The first time, type your Sleeper username, then pick your league and
   your team. Abe saves the choice in `~/.abe/settings.json` and opens
   straight to your league next time. **Switch league** in the header goes
   back to this screen.

Abe matches trade values to your league's format: dynasty (or keeper) vs
redraft, superflex vs 1 QB, number of teams, and PPR, half PPR or standard.
The header shows which format it's using.

The first load of a league takes about 20 seconds while it downloads. After
that, cached data makes it fast. Click **Refresh** after trades, waiver moves
or a new week of games. If port 8765 is busy, Abe uses the next free one.

Skipping the start screen: set `DYNASTY_LEAGUE_ID` and `DYNASTY_TEAM` (or pass
`--league` and `--team`).

## 2. The trade workspace (recommended)

Abe opens http://127.0.0.1:8765/ in your browser. Stop it with Ctrl+C.
Options: `--port 9000`, `--no-open` (don't open a browser tab), `--refresh`.

### Pick a mode (top bar)

- **Win-now**: ranks players and judges trades by this season (rest-of-season
  points, title odds). Use it when you're contending.
- **Long-term**: ranks and judges by dynasty value and age.

### Find targets (left: player board)

- Search by player, NFL team or position, or filter by league team and max
  age.
- **Position buttons** can be combined: QB, RB, WR, TE, K, **FLEX** (RB/WR/TE)
  and **SUPER FLEX** (QB/RB/WR/TE). With none selected, every position shows.
- **Labels** show next to a player's name, and the label menu filters the
  board to one of them. Hover or tap a label for its rule.
- **Injuries** show next to a player's name everywhere (board, profile,
  trade, offers): an orange ✚ means he might play (Questionable), a red ✚
  means he won't (Out, Doubtful, IR, PUP, suspended). A red **IR** tag means
  he sits in his fantasy team's IR slot. Hover or tap the ✚ for the status
  and body part.
  - **Stud**: top 6 at his position by both dynasty value and production
    (rest-of-season projection, or points per game out of season).
  - **Starter**: produces well enough to be in a starting lineup in your
    league, but isn't a stud. The cutoff is how many players at his position
    the league starts, counting flex spots (every team's best lineup, added
    up): in a 12-team superflex league with 2 WR and 2 FLEX, about 34 WRs.
  - **Potential stud**: valued in the top 12 at his position, not producing
    like a top 6 yet, and young (not past the first year of his position's
    peak).
  - **Previous stud**: finished top 6 at his position in points per game
    (8+ games) in one of the last 3 seasons, but isn't a stud now.
  - **Dart throw**: young (24 or under), cheap (bottom half of value at the
    position) players with a bigger frame (height or weight at the 60th
    percentile or above for the position).
  - **Rising / falling**: dynasty value up or down 15% or more in 30 days,
    for top-36 players at the position by value.
  - **Breakout**: last 3 games at least 50% and 6 points per game above his
    earlier average (6+ games), and not already a top-12 value.
  - **Buy low**: produces like a top-36 player at least 12 spots better than
    his value rank. **Sell high**: valued in the top 36, at least 12 spots
    better than he produces, and not young (as for potential stud). Production is the
    rest-of-season projection (points per game out of season).
  - **Outperforming**: top 24 at his position in points per game (6+
    games), at least 6 spots better than his rest-of-season projection rank.
    In season only.
  - **Underperforming**: the mirror image: top 24 by rest-of-season
    projection, at least 6 spots better than his points per game rank (6+
    games). In season only.
  - **Aging vet**: past his position's usual peak (QB 33, RB 26, WR 28, TE 29).
  - **Injury risk**: missed 5+ games in at least 2 of his last 3 seasons, or
    10+ in one of them other than his rookie year (rookie backups often sit
    healthy). QB/RB/WR/TE only, and never backup QBs.
  - **Handcuff**: second RB on his NFL team's depth chart.
  - **Rookie**: in his first NFL season.
  - **Backup QB**: fewer than 8 starts in each of his last 2 seasons. For a
    rookie, QB2 or lower on his depth chart (Sleeper's QB depth chart is too
    often wrong to use otherwise).
  - **Big leg** (kickers): averages 0.6+ made 50+ yard field goals per game
    (4+ games), about 10 a season.
  - **Indoor kicker**: his home stadium has a dome or a retractable roof.
- **Hide mine** hides your own players.
- **PO/g** is the projected points per game in your fantasy playoff weeks
  (blank out of season).
- Click a column header to sort. Your own players have a coloured edge.
- **Position ranks** sit next to PPG, ROS/g and Value (RB3 = the 3rd best RB
  rostered in your league by that number).
- Headshots have a ring in the player's NFL team color; the profile header
  uses it too.
- **Colours**: PPG, ROS/g, PO/g and Value are shaded from green (top fifth of
  rostered players at that position) to red (bottom fifth).
- **Definitions**: hover, focus or tap any dotted-underlined label (PPG,
  ROS/g, PO/g, Value, 30d, labels, percentiles, schedule) to see what it means.

### Look closer (profile drawer)

Click a player's name to see:

- This season: points per game and positional rank, rest-of-season and
  playoff-weeks projections, snap share, carries and targets per game, and a
  weekly actual-vs-projected chart. Snap share, carries and targets also show
  a percentile against rostered players at the same position with 3 or more
  games.
- Kicking (kickers only): field goals made and tried by distance (under 40,
  40–49, 50+, 60+) with tries per game, extra point accuracy, missed kicks
  per game (each costs a point), longest make, home stadium (dome,
  retractable roof or open air, and Denver's altitude), the share of games
  under a roof so far and in the rest of the season, and his NFL team's kick
  share: of its scoring trips, the share that ended in a field goal try,
  ranked among the 32 teams. This season's games, or last season before week 1.
- Kicker value: FantasyCalc doesn't value kickers, so Abe does. It expects
  points per game from his tries per game, distance mix and accuracy at each
  distance (pulled toward the league average when he has few games, so a hot
  month doesn't count fully), scored with your league's kicker points, plus a
  small accuracy boost (3 points of FG% per season of games) when more of his
  remaining games are indoors than so far. His value is the points per game
  above the last starting kicker (the 12th best in a 12-team, 1-K league),
  times 435: about what this league's veteran RB, WR and TE starters are worth
  per point per game above their last starter. Below that kicker he's worth 0,
  since one as good is on waivers. In December 2026 the best kicker came out
  near 560, a bit under a 2027 4th. Leagues without a K slot keep kickers at 0.
- Schedule: rest-of-year and playoff-weeks difficulty (1 = hardest of 32,
  shaded red for hard and green for easy), and
  the bye week if it's still ahead, plus his opponents in your playoff weeks.
- Equal value: the 5 rostered players closest in dynasty value at his
  position, and the 5 closest at other positions, each with + get or + give.
- Career outlook: dynasty value and positional rank, 30-day trend, and where the player sits on
  his position's age curve.
- Physical profile: height and weight percentiles at his position.
- Injury history: games played in each of the last 3 seasons and current
  injury status. Sleeper has no injury log, so this counts games, not injuries.

### Build a trade (right: trade panel)

1. Click **+ get** on another team's player, or pick a partner under
   **Trading with**. Click **+ give** on your own players. Once a partner is
   picked, **+ add their player** lists their roster, most valuable first.
   Add picks from the pick dropdowns. Remove anything with ✕.
2. The panel updates about a second after each change:
   - **Recommendation**, decided in this order:
     - **Pass**: the deal doesn't help you. In Win-now that means less than
       +1 point of title odds. In Long-term it means no value gained, or
       getting more than 2 years older on average.
     - **Propose**: it helps you and it's fair (values within 10%).
     - **Counter**: it helps you but you're overpaying. It shows what to ask
       them to add.
     - **Lopsided**: it helps you but they're overpaying. It shows what to
       add on your side to keep it fair.
   - **Fairness bar**: total value each side gives, with the ±10% fair band.
   - **Call-outs**: things that could change the negotiation: tough
     schedule (rest of season, and separately your playoff weeks), overlapping byes with your starters, a player who wouldn't
     start for you, injury history, value trending up or down (buy low or
     sell high), and positions where the partner is thin.
   - **This season**: title odds, playoff odds and projected starter points
     per week, before and after, for both teams.

3. Under the recommendation, Abe adds a one-liner. The same trade always gets
   the same line.
4. **Share card** turns the trade into an image for your league chat. It
   shows both sides with photos and values, the fairness bar and a neutral
   line from Abe. A deal within 10% gets an **Abe-approved · fair deal**
   stamp. Your own verdict (Pass, Counter…) stays off the card. Use **Copy
   image** to paste it, or **Download** to save it.

### How picks are valued

- **Next season's picks** show where they'll likely land, e.g. **likely
  1.03–1.06** (the middle 80% of simulated seasons). The value blends
  FantasyCalc's Early, Mid and Late values by the odds of each: hover the
  note to see the blend ("55% Early, 45% Mid → 4,370"). A pick follows the
  team it came from, not whoever owns it now.
- **Draft order:** the rookie draft is linear. Non-playoff teams pick first,
  worst record first (ties go to lower points scored). Then the playoff
  teams, by how far they went: first-round losers, then semifinal losers,
  then the runner-up, with the champion last. Teams that went out in the same
  round: the better seed picks later.
- **When it's known:** during the regular season the odds come from the
  simulation. Once the playoffs start, Abe uses Sleeper's real bracket
  (picks whose slot is settled show it, e.g. **1.04**). Before the season,
  or without projections, a pick is tiered by current standings.
- **League rule for non-playoff teams:** if your league orders them by
  points scored instead of record, add this to `~/.abe/settings.json`:
  `"nonplayoff_order": {"<league id>": "points"}`, or set
  `DYNASTY_NONPLAYOFF_ORDER=points`.
- **Draft lottery:** if your non-playoff picks are drawn from a hat, add the
  slips per team (worst team first) and how far the worst teams can fall:

  ```json
  "draft_lottery": {"<league id>": {"weights": [10, 8, 6, 4, 2, 1], "floors": [3, 4, 5]}}
  ```

  Abe assumes every pick is drawn in turn, and a team still in the hat when
  its floor pick comes up takes it. Here the worst team can't fall below #3,
  the next below #4, the next below #5. The list must have one entry per
  non-playoff team, or Abe ignores it. With a lottery, even the worst team's
  pick shows a range ("likely 1.01–1.03") until the lottery is held.
- **Picks further out** (two or more seasons) use FantasyCalc's single value
  for that year and round.
- **Long-term judgment:** when Abe decides whether a Long-term deal helps
  you, each pick counts 10% less per year until it's drafted (next year's
  90%, then 81%, then 73%), since a pick takes years to help. The reason
  says so when picks are in the deal. The fairness bar, the suggested fixes
  and the values shown stay at market value, so Abe never asks a partner
  for more than a fair deal. The trade finder uses the same discounted
  numbers, so in Long-term it's readier to offer your own far-off picks.

### Let Abe build offers (trade finder)

Abe can put together fair offers for you instead of you trying packages one
at a time. Every offer he shows is fair (values within 10%) and passes the
same "does it help you" test as the recommendation. If nothing does, he
says so instead of padding the list.

- **Find offers**, for a player you want: in his profile, or under **You
  get** once you've added players. Abe lists up to 5 packages of 1–3 of your
  players and picks, best for you first. In Win-now he never offers your
  current starters. **Load** puts the package in **You give**.
- **I need a … Find**, at the top of the trade panel: pick QB, RB, WR or TE.
  Abe looks at every other team for a player who improves your lineup at
  that position. In Win-now that means scoring more than your worst starter
  there; in Long-term, more value than your best player there, or 2+ years
  younger at 80% of the value. He lists up to 8 deals, each with its best
  fair package. **Load** sets the partner and both sides.

An offer tagged **fills their need** gives the other team a position they're
thin at, which makes it easier to accept. The numbers in both lists are
the ones the trade panel shows when you load the deal. In Win-now during the
season, Abe simulates only the 20 fair packages closest to even for each
player, and says so when none of those help.

### Find trade partners (League map tab)

One dot per team. Across: total dynasty value (players plus picks). Up:
title odds this season, on a stretched scale so the low end is readable
(offseason: starters' points per game from last season). Dashed lines mark
the league middle and split teams into four groups:

- **Contenders**: strong now and later.
- **All-in**: strong now, thin later. They'll pay for help this season.
- **Rebuilders**: strong later, not now. They want picks and young players.
- **Stuck in the middle**: weak on both. Could be sellers.

Click a dot, or a name in the lists below the chart, to make that team your
trade partner.

The **View** menu plots the league other ways:

- **Value vs points**: dynasty value against starters' points per game.
- **Starters vs bench**: value in each team's best lineup against value on
  its bench. Deep benches can pay for an upgrade.
- **Age vs value**: younger teams are higher (age weighted by value).
- **Value by position**: each team's value split into QB, RB, WR, TE and
  picks, so you can see where a team is thin.

Adding a player from a third team asks before switching partners, because a
trade is always between you and one other team.

**Offseason:** once the regular season is over, odds, rest-of-season
projections and schedule call-outs show "unavailable". Win-now mode then uses
last season's points per game, and says so.

### Find bargains on the waiver wire (Warren tab)

Warren is Abe's value hunter. Open the **Warren** tab to see free agents
(players on no roster in your league) worth a roster spot. Every row says why.
The list loads the first time you open the tab and refreshes with **Refresh**.

- **Handcuffs · yours:** the backup RB (second on his NFL team's depth chart)
  behind one of your running backs. For backs in your starting lineup, Warren
  shows your title odds if that starter missed the rest of the season, without
  and with the backup taking over at his takeover points.
- **Handcuffs · around the league:** backups behind other teams' top-36 RBs,
  with what they'd score if they took over the job (up to 10).
- **"If he takes over"** is volume × efficiency: 85% of the starter's
  projected touches (carries + targets) a game, times the backup's own points
  per touch over this season and the last two, pulled toward 0.72 (what
  fill-in backs scored per touch in 2025–26) until he has a real sample.
- **Young WRs getting play:** WRs 25 or younger who, over their team's last 3 games (byes skipped),
  averaged half the offense's snaps or 4 targets a game (up to 10).
- **Dart throws:** free agents who pass the board's dart-throw rule. Players
  Sleeper users are adding most today come first, then by value (up to 15).
- **Kickers:** projected points a week over the playoff weeks (or the rest of
  the season), compared with your kicker (up to 5).
- **Suggested drop:** if your roster is full, your lowest-value player who
  isn't in your best lineup, on taxi or on IR.

Click a name to open his profile. Free agents can't be added to a trade; pick
them up in Sleeper.

## 3. Terminal commands

Playoff and title odds for every team:

```bash
uv run dynasty odds
```

How a trade changes both teams' odds and dynasty value:

```bash
uv run dynasty trade --give "2028 1st" --get "Some Player" --with 11
```

- `--give` and `--get` can be repeated. They take player names or picks such
  as `"2028 1st"` or `"2027 3rd (7)"` (the number is the original owner's
  roster id). If a name matches more than one player, the tool asks which one
  you mean.
- `--with` is the other team: roster id, team name or owner.
- `--sims` sets the number of simulated seasons (default 10,000; the web
  workspace uses 3,000 per change for speed).

## 4. How the numbers work

- **Odds**: a Monte Carlo simulation of the rest of the season, using
  Sleeper's weekly projections, your league's scoring, the best lineup each
  week, your league's playoff seeding (division winners first) and the
  bracket. Before and after use the same random draws, so the difference
  comes from the trade, not from noise.
- **Value**: FantasyCalc dynasty values (superflex, 12 teams, PPR) for players
  and picks. Next season's picks blend the early, mid and late values by the
  odds of landing in each (see "How picks are valued").
- **Fair** means the two sides' values are within 10% of the larger side.
- **TE premium**: the header shows your league's TE bonus per catch. Points,
  projections and odds include it. FantasyCalc values don't, so TEs are a
  little undervalued in fairness checks.
- **Kickers** have a FantasyCalc value of 0. They're on the board, but trade
  value ignores them for now.

## 5. Development

```bash
uv run pytest -q
```

Test fixtures are real Sleeper responses with team names, usernames and ids
replaced by placeholders. Keep it that way: the repo is public. Designs are
in `docs/superpowers/specs/`, plans in `docs/superpowers/plans/`, and next
steps in [ROADMAP.md](ROADMAP.md).
