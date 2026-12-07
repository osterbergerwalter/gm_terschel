"""Everything the web workspace needs, loaded once and queried per click."""

from __future__ import annotations

from dataclasses import dataclass, field
from itertools import combinations
from statistics import mean, median

from dynasty.categories import AGE_CURVES, player_labels
from dynasty.client import Client, DataError
from dynasty.insights import FAIR_BAND, CalloutContext, _benefit, abe_line, callouts, fairness, recommend, share_line
from dynasty.league import SLEEPER, LeagueState, Pick, Player, bracket_slot_odds, load_bracket, load_league_state
from dynasty.kickers import (MIN_GP, SCHEDULE_URL, expected_ppg, indoor_share, kicker_labels, kicker_profile, kicker_stats,
                             kicker_values, league_baseline, team_kicking, venues)
from dynasty.lineup import optimal_lineup
from dynasty.playoffs import Lottery
from dynasty.playerstats import (games_played, games_started, is_dart_throw, past_top_finishes, physical_percentiles, position_ranks, season_stats,
                                 usage_percentiles)
from dynasty.projections import (PAST_MAX_AGE, PROJ_URL, SEASON_STATS_URL, STATS_URL, NoProjections, _rows, fit_residual_sd,
                                 last_season_ppg, weekly_projections)
from dynasty.schedule import bye_weeks, nfl_schedule, points_allowed, sos_rank
from dynasty.simulate import in_season, remaining_weeks, simulate
from dynasty.trade import Trade, apply_trade
from dynasty.values import (PickOdds, judged_value, load_market, load_values, pick_blend, pick_name, pick_note, pick_value,
                            roster_value)

SIMS = 3_000
SEASON_GAMES = 17
HISTORY_SEASONS = 3
WEAK_RANK = 9  # of 12: bottom third
MODES = ("winnow", "longterm")
OFFER_MAX_PIECES = 3
# An asset worth more than this share of the target can't be in a fair package; below the low end it's noise.
OFFER_POOL_BAND = (0.05, 1 / (1 - FAIR_BAND))
OFFER_SIMULATED = 20  # Win-now: closest-to-even fair packages that get a full benefit check (each copies the league)
FINDER_POSITIONS = ("QB", "RB", "WR", "TE")
FINDER_TARGETS = 12  # most-improving targets scored per search
FINDER_SIMS = 1_000
FINDER_RECHECK = 3  # quick-simulation packages per target re-checked at the full simulation
LONGTERM_YOUNGER = 2.0  # years younger that makes a slightly cheaper player an upgrade for a long-term build
LONGTERM_YOUNGER_VALUE = 0.8


def pick_id(p: Pick) -> str:
    return f"{p.season}-{p.round}-{p.original_roster_id}"


# Sleeper statuses where a player will (almost surely) sit; anything else, like Questionable, might play.
SITTING = {"Out", "IR", "PUP", "Doubtful", "Sus", "Suspended", "NFI", "NA", "COV"}


def hurt_marker(status: str | None, body_part: str | None, ir: bool) -> dict | None:
    """Injury marker for the page: None when healthy and not in an IR slot.

    level is "out" (won't play), "maybe" (might play) or None (in an IR slot with no injury listed).
    """
    if not status and not ir:
        return None
    level = None if not status else "out" if status in SITTING else "maybe"
    return {"status": status, "body_part": body_part, "ir": ir, "level": level}


def _parse_pick(asset: str) -> Pick | None:
    parts = asset.split("-")
    if len(parts) == 3 and all(x.isdigit() for x in parts):
        return Pick(int(parts[0]), int(parts[1]), int(parts[2]))
    return None


def starter_points(state: LeagueState, rid: int, pts: dict[str, float]) -> tuple[float, list[str]]:
    team = state.teams[rid]
    cands = [(p, state.players[p].pos, pts.get(p, 0.0)) for p in team.players
             if p in state.players and p not in team.taxi]
    starters = [p for p in optimal_lineup(cands, state.slots) if p]
    return sum(pts.get(p, 0.0) for p in starters), starters


@dataclass
class Workspace:
    state: LeagueState
    my_team: int
    values: dict[str, float]
    market: dict[str, dict]
    pct: dict[str, tuple[float | None, float | None]]
    stats: dict
    history: dict[str, dict[int, int]]
    proj: dict[int, dict[str, float]] | None = None
    sd: dict[str, float] | None = None
    base_odds: dict | None = None
    pick_odds: PickOdds = field(default_factory=dict)
    ros_ppg: dict[str, float | None] = field(default_factory=dict)
    usage: dict[str, dict] = field(default_factory=dict)
    last_ppg: dict[str, float] = field(default_factory=dict)
    past_top: dict[str, list[int]] = field(default_factory=dict)  # past seasons finished top 6 at the position
    starts: dict[int, dict[str, int]] = field(default_factory=dict)  # season -> player -> games started
    schedule: dict = field(default_factory=dict)
    byes: dict = field(default_factory=dict)
    allowed: dict = field(default_factory=dict)
    kickers: dict = field(default_factory=dict)  # kicker id -> range and accuracy (kickers.kicker_stats)
    team_kicks: dict = field(default_factory=dict)  # NFL team -> how often it kicks (kickers.team_kicking)
    venues: dict = field(default_factory=dict)  # NFL team -> week -> home team of that game
    kicker_value: dict = field(default_factory=dict)  # kicker id -> expected points, replacement, value
    _base_odds_by_n: dict = field(default_factory=dict, repr=False)
    client: Client | None = field(default=None, repr=False)
    free_agent_players: dict[str, Player] = field(default_factory=dict, repr=False)  # filled by warren()
    _warren: dict | None = field(default=None, repr=False)

    # ---------- loading ----------
    @classmethod
    def load(cls, league_id: str, my_team: int, client: Client, nonplayoff_rule: str = "record",
             lottery: Lottery | None = None) -> "Workspace":
        state = load_league_state(league_id, client)
        raw = client.get_json(f"{SLEEPER}/players/nfl", max_age_s=86400)
        scored = list(range(1, state.last_scored_week + 1))
        ws = cls(
            state=state, my_team=my_team,
            values=load_values(client, state), market=load_market(client, state),
            pct=physical_percentiles(raw),
            stats=season_stats(state, client, scored),
            history=games_played(client, list(range(state.season - HISTORY_SEASONS, state.season))),
            client=client,
        )
        past = list(range(state.season - HISTORY_SEASONS, state.season))
        ws.past_top = past_top_finishes(client, past, state)
        ws.starts = games_started(client, past)
        stat_rows = {w: _rows(client, STATS_URL.format(season=state.season, week=w), PAST_MAX_AGE) for w in scored}
        ws.allowed = points_allowed(stat_rows, state)
        ws.usage = usage_percentiles(ws.stats, state)
        # Kickers: this season's games, or last season's totals before week 1 is scored.
        k_rows = [r for rows in stat_rows.values() for r in rows] or \
            _rows(client, SEASON_STATS_URL.format(season=state.season - 1), PAST_MAX_AGE)
        ws.kickers, ws.team_kicks = kicker_stats(k_rows), team_kicking(k_rows)
        try:
            ws.venues = venues(client.get_json(SCHEDULE_URL.format(season=state.season), max_age_s=86400))
        except DataError:
            ws.venues = {}  # no schedule yet: kicker profiles skip the indoor share
        ws._value_kickers()
        if in_season(state):
            weeks = remaining_weeks(state)
            try:
                ws.proj = weekly_projections(state, weeks, client)
            except NoProjections:
                ws.proj = None
            if ws.proj:
                proj_rows = {w: _rows(client, PROJ_URL.format(season=state.season, week=w)) for w in weeks}
                ws.schedule = nfl_schedule(stat_rows | proj_rows)
                ws.byes = bye_weeks(ws.schedule)
                ws.sd = fit_residual_sd(state, scored, client)
                ws.base_odds = simulate(state, ws.proj, ws.sd, n=SIMS, nonplayoff_rule=nonplayoff_rule, lottery=lottery)
                ws.pick_odds = {rid: o.draft_slots for rid, o in ws.base_odds.items()}
                for pid in {p for t in state.teams.values() for p in t.players}:
                    games = [ws.proj[w][pid] for w in weeks if ws.proj[w].get(pid, 0) > 0]
                    ws.ros_ppg[pid] = mean(games) if games else None
        if ws.proj is None:
            ws.last_ppg = last_season_ppg(state, client)
        if not ws.pick_odds and state.last_scored_week >= state.regular_season_end:
            ws.pick_odds = bracket_slot_odds(state, load_bracket(league_id, client), nonplayoff_rule, lottery)
        return ws

    # ---------- helpers ----------
    def _kick_weeks(self) -> tuple[list[int], list[int]]:
        return list(range(1, self.state.last_scored_week + 1)), remaining_weeks(self.state) if in_season(self.state) else []

    def _value_kickers(self) -> None:
        """FantasyCalc doesn't value kickers: give each one points above the league's last
        starting kicker (kickers.kicker_values). Leagues without a K slot leave them at 0."""
        starters = self.state.n_teams * sum(s == "K" for s in self.state.slots)
        if not starters or not self.kickers:
            return
        league, (played, left) = league_baseline(self.kickers), self._kick_weeks()

        def shift(pid: str) -> float:
            team = self.state.players[pid].team if pid in self.state.players else None
            a, b = (indoor_share(team, played, self.venues), indoor_share(team, left, self.venues)) if team else (None, None)
            return b - a if a is not None and b is not None else 0.0

        ppg = {pid: expected_ppg(k, league, self.state.scoring, shift(pid)) for pid, k in self.kickers.items()}
        pool = {pid for pid, k in self.kickers.items() if k["gp"] >= MIN_GP}
        self.kicker_value = kicker_values(ppg, starters, pool)
        for pid, kv in self.kicker_value.items():
            if not self.values.get(pid):
                self.values[pid] = kv["value"]

    def _ros(self, pid: str) -> float | None:
        return self.ros_ppg.get(pid) if self.proj else None

    def _trend_pct(self, pid: str) -> float:
        v = self.values.get(pid)
        return self.market.get(pid, {}).get("trend30", 0.0) / v if v else 0.0

    def _owner(self, pid: str) -> int | None:
        return next((rid for rid, t in self.state.teams.items() if pid in t.players), None)

    def _rank_pts(self) -> dict[str, float]:
        """Per-player points used for lineups: ROS projection in season, last season's ppg otherwise."""
        if self.proj:
            return {k: v for k, v in self.ros_ppg.items() if v is not None}
        return self.last_ppg

    def _remaining(self) -> list[int]:
        return remaining_weeks(self.state) if self.proj else []

    def _playoff_weeks(self) -> list[int]:
        return [w for w in self._remaining() if w >= self.state.playoff_start]

    def _playoff_ppg(self, pid: str) -> float | None:
        games = [self.proj[w][pid] for w in self._playoff_weeks() if self.proj[w].get(pid, 0) > 0]
        return mean(games) if games else None

    def _player(self, pid: str) -> Player:
        """A rostered player, else a free agent Warren has loaded; KeyError otherwise."""
        if pid in self.state.players:
            return self.state.players[pid]
        return self.free_agent_players[pid]

    def _hurt(self, pid: str, rid: int | None) -> dict | None:
        p = self._player(pid)
        return hurt_marker(p.injury, p.injury_part, rid is not None and pid in self.state.teams[rid].reserve)

    def _row(self, pid: str) -> dict:
        p, rid = self.state.players[pid], self._owner(pid)
        return {"id": pid, "name": p.name, "pos": p.pos, "team_id": rid,
                "team_name": self.state.teams[rid].name if rid else None,
                "mine": rid == self.my_team, "value": self.values.get(pid, 0.0), "hurt": self._hurt(pid, rid)}

    def equal_value(self, pid: str, n: int = 5) -> dict[str, list[dict]]:
        """Rostered players nearest in dynasty value: same position and other positions."""
        me, pos = self.values.get(pid, 0.0), self._player(pid).pos
        cands = sorted((q for t in self.state.teams.values() for q in t.players
                        if q != pid and q in self.state.players and self.values.get(q, 0) > 0),
                       key=lambda q: abs(self.values[q] - me))
        same = [q for q in cands if self.state.players[q].pos == pos][:n]
        other = [q for q in cands if self.state.players[q].pos != pos][:n]
        return {"same_pos": [self._row(q) for q in same], "other_pos": [self._row(q) for q in other]}

    # ---------- queries ----------
    def _ranks(self) -> dict[str, dict[str, int]]:
        """Position ranks (1 = best) for points per game, rest-of-season projection and dynasty value."""
        return {
            "ppg": position_ranks({k: s.ppg for k, s in self.stats.items()}, self.state),
            "ros": position_ranks({k: self._ros(k) for k in self.stats}, self.state) if self.proj else {},
            "value": position_ranks({k: self.values[k] for k in self.stats if self.values.get(k, 0) > 0}, self.state),
            "started": self._started_by_pos(),
        }

    def _started_by_pos(self) -> dict[str, int]:
        """How many players at each position the league starts: every team's best lineup, added up."""
        pts, out = self._rank_pts(), {}
        for rid in self.state.teams:
            for pid in starter_points(self.state, rid, pts)[1]:
                pos = self.state.players[pid].pos
                out[pos] = out.get(pos, 0) + 1
        return out

    def _labels(self, pid: str, ranks: dict[str, dict[str, int]]) -> list[str]:
        p = self._player(pid)
        st = self.stats.get(pid)
        out = ["dart"] if is_dart_throw(pid, self.state, self.values, self.pct, player=p) else []
        return out + kicker_labels(self.kickers.get(pid), p.team) + player_labels(
            pos=p.pos, age=p.age, depth=p.depth, trend_pct=self._trend_pct(pid),
            weekly=st.weekly if st else [], value_rank=ranks["value"].get(pid),
            prod_rank=(ranks["ros"] if self.proj else ranks["ppg"]).get(pid),
            games=self.history.get(pid), years_exp=p.years_exp, season=self.state.season,
            past_top=self.past_top.get(pid), starters=ranks["started"].get(p.pos),
            ppg_rank=ranks["ppg"].get(pid), ros_rank=ranks["ros"].get(pid),
            starts={yr: by_pid.get(pid, 0) for yr, by_pid in self.starts.items()})

    def board(self, mode: str = "winnow") -> list[dict]:
        rows = []
        ranks = self._ranks()
        for rid, team in self.state.teams.items():
            for pid in team.players:
                p = self.state.players.get(pid)
                if p is None:
                    continue
                st = self.stats.get(pid)
                rows.append({
                    "id": pid, "name": p.name, "pos": p.pos, "nfl_team": p.team,
                    "team_id": rid, "team_name": team.name, "mine": rid == self.my_team,
                    "age": p.age, "ppg": st.ppg if st else None, "ros_ppg": self._ros(pid),
                    "playoff_ppg": self._playoff_ppg(pid),
                    "value": self.values.get(pid, 0.0), "trend_pct": self._trend_pct(pid),
                    "dart": is_dart_throw(pid, self.state, self.values, self.pct),
                    "ppg_rank": ranks["ppg"].get(pid), "ros_rank": ranks["ros"].get(pid),
                    "value_rank": ranks["value"].get(pid), "labels": self._labels(pid, ranks),
                    "hurt": self._hurt(pid, rid),
                })
        if mode == "longterm":
            rows.sort(key=lambda r: -r["value"])
        else:
            key = "ros_ppg" if self.proj else "ppg"
            rows.sort(key=lambda r: -(r[key] if r[key] is not None else self.last_ppg.get(r["id"], -1)))
        return rows

    def profile(self, pid: str) -> dict:
        p = self._player(pid)  # KeyError for an unknown id
        if pid not in self.stats:  # a free agent: his season, fetched on first look
            weeks = list(range(1, self.state.last_scored_week + 1))
            self.stats |= season_stats(self.state, self.client, weeks, pids={pid})
        st = self.stats[pid]
        rid = self._owner(pid)
        ranks = self._ranks()
        ppg_rank, ros_rank = ranks["ppg"].get(pid), ranks["ros"].get(pid)
        rem = self._remaining()
        playoff = self._playoff_weeks()
        h, w = self.pct.get(pid, (None, None))
        m = self.market.get(pid, {})
        return {
            "id": pid, "name": p.name, "pos": p.pos, "nfl_team": p.team, "free_agent": pid not in self.state.players,
            "team_id": rid, "team_name": self.state.teams[rid].name if rid else None, "mine": rid == self.my_team,
            "labels": self._labels(pid, ranks), "hurt": self._hurt(pid, rid),
            "season": {"gp": st.gp, "ppg": st.ppg, "ppg_rank": ppg_rank, "ros_ppg": self._ros(pid), "ros_rank": ros_rank,
                       "snap_share": st.snap_share, "carries_pg": st.carries_pg, "targets_pg": st.targets_pg,
                       "usage_pct": self.usage.get(pid, {}), "playoff_ppg": self._playoff_ppg(pid),
                       "weekly": [{"week": wk, "actual": a, "proj": pr} for wk, a, pr in st.weekly]},
            "career": {"age": p.age, "years_exp": p.years_exp, "draft_year": m.get("draft_year"),
                       "draft_round": m.get("draft_round"), "value": self.values.get(pid, 0.0),
                       "value_rank": ranks["value"].get(pid), "trend_pct": self._trend_pct(pid), "peak": AGE_CURVES.get(p.pos)},
            "physical": {"height": p.height, "weight": p.weight, "height_pct": h, "weight_pct": w},
            "injury": {"status": p.injury, "body_part": p.injury_part, "games": self.history.get(pid, {})},
            "schedule": {
                "sos_rank": sos_rank(p.team, p.pos, rem, self.schedule, self.allowed) if rem and p.team else None,
                "playoff_sos_rank": sos_rank(p.team, p.pos, playoff, self.schedule, self.allowed) if playoff and p.team else None,
                "byes": [b for b in self.byes.get(p.team, []) if b in rem],
                "playoff_opponents": [{"week": wk, "opp": self.schedule.get(p.team, {}).get(wk)} for wk in playoff] if p.team else [],
            },
            "equal_value": self.equal_value(pid),
            "kicking": self._kicking(pid) if p.pos == "K" else None,
        }

    def _kicking(self, pid: str) -> dict | None:
        played, left = self._kick_weeks()
        k = kicker_profile(pid, self._player(pid).team, self.kickers, self.team_kicks, self.venues, played, left)
        return k | {"value": self.kicker_value.get(pid)} if k else None

    def league_map(self) -> dict:
        """Every team's dynasty value vs this season's strength, split at the league medians."""
        in_season = bool(self.base_odds)
        pts = self._rank_pts()
        teams = []
        for rid, t in sorted(self.state.teams.items()):
            y = self.base_odds[rid].title if in_season else starter_points(self.state, rid, pts)[0]
            ppg, starters = starter_points(self.state, rid, pts)
            val = {q: self.values.get(q, 0.0) for q in t.players}
            start_val = sum(val[q] for q in starters)
            pos_of = {q: self.state.players[q].pos if q in self.state.players else None for q in val}
            by_pos = {pos: sum(v for q, v in val.items() if pos_of[q] == pos) for pos in ("QB", "RB", "WR", "TE")}
            aged = [(self.state.players[q].age, v) for q, v in val.items() if v > 0 and pos_of[q] and self.state.players[q].age]
            total = roster_value(rid, self.state, self.values, self.pick_odds)
            teams.append({"id": rid, "name": t.name, "mine": rid == self.my_team, "value": total, "y": y,
                          "starter_ppg": ppg, "starters_value": start_val, "bench_value": sum(val.values()) - start_val,
                          # value-weighted, so a team's stars count more than its deep bench
                          "age": sum(a * v for a, v in aged) / sum(v for _, v in aged) if aged else None,
                          "by_pos": by_pos | {"Other": sum(val.values()) - sum(by_pos.values()),
                                              "Picks": sum(pick_value(pk, self.values, self.state, self.pick_odds)[0] for pk in self.state.picks[rid])}})
        mx, my = median(t["value"] for t in teams), median(t["y"] for t in teams)
        for t in teams:
            hv, hy = t["value"] >= mx, t["y"] >= my
            t["quadrant"] = ("contender" if hy else "rebuild") if hv else ("allin" if hy else "middle")
        return {"in_season": in_season, "median_value": mx, "median_y": my, "teams": teams,
                "y_label": "Title odds this season" if in_season else "Starters' points per game (last season)",
                "ppg_label": "Starters' projected points per game" if self.proj else "Starters' points per game (last season)"}

    def picks(self, roster_id: int) -> list[dict]:
        return [{"id": pick_id(pk), "label": pick_name(pk) + ("" if pk.original_roster_id == roster_id
                                                             else f" (from {self.state.teams[pk.original_roster_id].name})"),
                 "value": pick_value(pk, self.values, self.state, self.pick_odds)[0]} | self._pick_extra(pk)
                for pk in self.state.picks[roster_id]]

    def _pick_extra(self, a) -> dict:
        """Likely slot and blend text for a pick; {} for players."""
        if not isinstance(a, Pick):
            return {}
        return {"note": pick_note(a, self.state, self.pick_odds),
                "blend": pick_blend(a, self.values, self.state, self.pick_odds)}

    def _asset(self, asset: str, owner: int):
        pk = _parse_pick(asset)
        if pk is not None:
            if pk not in self.state.picks.get(owner, []):
                raise ValueError(f"{self.state.teams[owner].name} doesn't own the {pick_name(pk)} pick")
            return pk
        if asset not in self.state.teams[owner].players:
            raise ValueError("Everything you get must come from one other team, and everything you give from yours.")
        return asset

    def _asset_value(self, a) -> float:
        return pick_value(a, self.values, self.state, self.pick_odds)[0] if isinstance(a, Pick) else self.values.get(a, 0.0)

    def _judged_delta(self, g: list, r: list) -> float:
        """Value change in the owner's own Long-term judgment: picks count 10% less per year until drafted."""
        def judged(a):
            v = self._asset_value(a)
            return judged_value(v, a, self.state) if isinstance(a, Pick) else v
        return sum(map(judged, r)) - sum(map(judged, g))

    def _label(self, a) -> str:
        return pick_name(a) if isinstance(a, Pick) else self.state.players[a].name

    def _weak_positions(self, rid: int) -> list[str]:
        pts = self._rank_pts()
        by_pos: dict[str, dict[int, float]] = {}
        for team_id in self.state.teams:
            _, starters = starter_points(self.state, team_id, pts)
            for pos in ("QB", "RB", "WR", "TE"):
                by_pos.setdefault(pos, {})[team_id] = sum(pts.get(s, 0) for s in starters if self.state.players[s].pos == pos)
        weak = []
        for pos, totals in by_pos.items():
            order = sorted(totals, key=lambda t: -totals[t])
            if order.index(rid) + 1 >= WEAK_RANK:
                weak.append(pos)
        return weak

    def evaluate(self, give: list[str], get: list[str], partner: int, mode: str = "winnow") -> dict:
        if partner == self.my_team or partner not in self.state.teams:
            raise ValueError("Pick one other team to trade with.")
        g = [self._asset(a, self.my_team) for a in give]
        r = [self._asset(a, partner) for a in get]
        after = apply_trade(self.state, Trade(self.my_team, partner, g, r))

        give_v, get_v = sum(map(self._asset_value, g)), sum(map(self._asset_value, r))
        fair = fairness(give_v, get_v)
        value_delta = get_v - give_v  # a trade moves assets but changes no asset's value
        has_picks = any(isinstance(a, Pick) for a in g + r)
        judged_delta = self._judged_delta(g, r) if mode == "longterm" else value_delta

        odds = None
        title_delta = ppg_delta = None
        if self.proj:
            after_odds = simulate(after, self.proj, self.sd, n=SIMS)
            odds = {
                side: {"before": vars(self.base_odds[rid]), "after": vars(after_odds[rid])}
                for side, rid in (("me", self.my_team), ("partner", partner))
            }
            title_delta = after_odds[self.my_team].title - self.base_odds[self.my_team].title
        else:
            ppg_delta = (starter_points(after, self.my_team, self.last_ppg)[0]
                         - starter_points(self.state, self.my_team, self.last_ppg)[0])

        ages_in = [self.state.players[a].age for a in r if isinstance(a, str) and self.state.players[a].age]
        ages_out = [self.state.players[a].age for a in g if isinstance(a, str) and self.state.players[a].age]
        age_delta = mean(ages_in) - mean(ages_out) if ages_in and ages_out else None

        if fair.diff < 0:  # I'm overpaying: fixes come from their side
            pool = [(self._label(a), self._asset_value(a)) for a in self.state.teams[partner].players
                    if a not in r and a in self.state.players] + \
                   [(pick_name(pk), self._asset_value(pk)) for pk in self.state.picks[partner] if pk not in r]
        else:
            pool = [(self._label(a), self._asset_value(a)) for a in self.state.teams[self.my_team].players
                    if a not in g and a in self.state.players] + \
                   [(pick_name(pk), self._asset_value(pk)) for pk in self.state.picks[self.my_team] if pk not in g]
        rec = recommend(fair, mode, title_delta, judged_delta, age_delta, pool, ppg_delta=ppg_delta,
                        picks_discounted=mode == "longterm" and has_picks)

        pts = self._rank_pts()
        _, starters_after = starter_points(after, self.my_team, pts)
        players_in = [a for a in r if isinstance(a, str)]
        players_out = [a for a in g if isinstance(a, str)]
        involved = players_in + players_out + starters_after
        rem = self._remaining()
        ctx = CalloutContext(
            incoming=players_in, outgoing=players_out, my_starters_after=starters_after,
            my_starter_byes={s: self.byes.get(self.state.players[s].team, []) for s in starters_after},
            player_team={p: self.state.players[p].team for p in involved},
            player_pos={p: self.state.players[p].pos for p in involved},
            player_name={p: self.state.players[p].name for p in involved},
            sos={p: sos_rank(self.state.players[p].team, self.state.players[p].pos, rem, self.schedule, self.allowed)
                 if rem else None for p in players_in},
            byes=self.byes, remaining_weeks=rem,
            games_missed={p: {s: max(0, SEASON_GAMES - gp) for s, gp in self.history.get(p, {}).items()}
                          for p in players_in + players_out},
            injury={p: self.state.players[p].injury for p in players_in + players_out},
            value=self.values, trend={p: self._trend_pct(p) for p in players_in + players_out},
            partner_weak_positions=self._weak_positions(partner),
            playoff_sos={p: sos_rank(self.state.players[p].team, self.state.players[p].pos, self._playoff_weeks(),
                                     self.schedule, self.allowed) if self._playoff_weeks() else None
                         for p in players_in},
            playoff_weeks=self._playoff_weeks(),
        )
        return {
            "give": [{"id": a if isinstance(a, str) else pick_id(a), "label": self._label(a), "value": self._asset_value(a)}
                     | self._pick_extra(a) for a in g],
            "get": [{"id": a if isinstance(a, str) else pick_id(a), "label": self._label(a), "value": self._asset_value(a)}
                    | self._pick_extra(a) for a in r],
            "fairness": vars(fair),
            "recommendation": vars(rec) | {"quip": abe_line(rec.verdict, give + get,
                                                             picks_given=sum(isinstance(a, Pick) for a in g))},
            "share_quip": share_line(fair.fair, give + get),
            "callouts": [vars(c) for c in callouts(ctx)],
            "odds": odds,
            "value_delta": value_delta,
            "ppg_delta": ppg_delta,
        }

    # ---------- Warren ----------
    def warren(self) -> dict:
        """Free agents worth a roster spot; built on first call, then cached until Refresh builds a new workspace."""
        if self._warren is None:
            from dynasty.warren import build

            self._warren = build(self)
        return self._warren

    # ---------- trade finder ----------
    def _base_title(self, sims: int) -> float:
        """The owner's title odds before any trade, simulated with the same number of seasons as the
        trade being scored, so both sides use the same random draws."""
        if sims == SIMS and self.base_odds:
            return self.base_odds[self.my_team].title
        if sims not in self._base_odds_by_n:
            self._base_odds_by_n[sims] = simulate(self.state, self.proj, self.sd, n=sims)
        return self._base_odds_by_n[sims][self.my_team].title

    def _benefit_of(self, mode: str, g: list, r: list, partner: int, sims: int = SIMS) -> tuple[bool, float, str]:
        """Does the owner gain from giving g for r? Returns (good, score, why); score is title-odds change
        (Win-now, in season), starter ppg change (Win-now, offseason) or dynasty value change (Long-term)."""
        title_delta = ppg_delta = age_delta = None
        # A trade moves assets but changes no asset's value (pick values depend on the original team), so the
        # change in roster value is what you get minus what you give, with no need to copy the league.
        value_delta = sum(map(self._asset_value, r)) - sum(map(self._asset_value, g))
        picks_discounted = False
        if mode == "longterm":
            value_delta = self._judged_delta(g, r)
            picks_discounted = any(isinstance(a, Pick) for a in g + r)
            ages_in = [self.state.players[a].age for a in r if isinstance(a, str) and self.state.players[a].age]
            ages_out = [self.state.players[a].age for a in g if isinstance(a, str) and self.state.players[a].age]
            age_delta = mean(ages_in) - mean(ages_out) if ages_in and ages_out else None
            score = value_delta
        else:
            after = apply_trade(self.state, Trade(self.my_team, partner, g, r))
            if self.proj:
                title_delta = simulate(after, self.proj, self.sd, n=sims)[self.my_team].title - self._base_title(sims)
                score = title_delta
            else:
                ppg_delta = (starter_points(after, self.my_team, self.last_ppg)[0]
                             - starter_points(self.state, self.my_team, self.last_ppg)[0])
                score = ppg_delta
        good, why = _benefit(mode, title_delta, value_delta, age_delta, ppg_delta, picks_discounted)
        return good, score, why

    def offers(self, get: list[str], partner: int, mode: str = "winnow", n: int = 5, sims: int = SIMS) -> dict:
        """Up to n packages of 1-3 of the owner's assets that are fair for `get` and help the owner."""
        if mode not in MODES:
            raise ValueError(f"Unknown mode {mode!r}.")
        if partner == self.my_team or partner not in self.state.teams:
            raise ValueError("Pick one other team to trade with.")
        if not get:
            raise ValueError("Pick at least one player to get.")
        if len(set(get)) != len(get):
            raise ValueError("The same player or pick is in the trade twice.")
        r = [self._asset(a, partner) for a in get]
        target = sum(map(self._asset_value, r))
        if target <= 0:
            names = " and ".join(self._label(a) for a in r)
            return {"packages": [], "note": f"Abe has no trade value for {names}, so it can't size an offer."}

        keep = set(starter_points(self.state, self.my_team, self._rank_pts())[1]) if mode == "winnow" else set()
        lo, hi = OFFER_POOL_BAND[0] * target, OFFER_POOL_BAND[1] * target
        candidates = [p for p in self.state.teams[self.my_team].players if p in self.state.players and p not in keep]
        candidates += list(self.state.picks[self.my_team])
        pool = [(a, v) for a in candidates if (v := self._asset_value(a)) > 0 and lo <= v <= hi]

        fair = []
        for k in range(1, OFFER_MAX_PIECES + 1):
            for combo in combinations(pool, k):
                f = fairness(sum(v for _, v in combo), target)
                if f.fair:
                    fair.append((abs(f.diff), k, combo, f))
        if not fair:
            return {"packages": [], "note": "No fair package from your roster."}
        fair.sort(key=lambda x: (x[0], x[1]))

        # Long-term scoring is arithmetic, so every fair package is checked. Win-now copies the league (and
        # simulates in season) per package, so only the closest to even are checked.
        checked = fair if mode == "longterm" else fair[:OFFER_SIMULATED]
        weak = set(self._weak_positions(partner))
        packages = []
        for _, _, combo, f in checked:
            g = [a for a, _ in combo]
            good, score, why = self._benefit_of(mode, g, r, partner, sims)
            if not good:
                continue
            fills = sorted({self.state.players[a].pos for a in g if isinstance(a, str)} & weak)
            packages.append({
                "give": [{"id": a if isinstance(a, str) else pick_id(a), "label": self._label(a), "value": v}
                         | self._pick_extra(a) for a, v in combo],
                "give_value": f.give, "get_value": f.get, "fairness": vars(f),
                "benefit": score, "why": why, "fills_need": fills,
            })
        packages.sort(key=lambda p: (-p["benefit"], len(p["give"]), not p["fills_need"]))
        if not packages:
            if len(checked) < len(fair):
                return {"packages": [], "note": f"None of the {len(checked)} fair packages closest to even helps you."}
            return {"packages": [], "note": "No fair package from your roster helps you here."}
        return {"packages": packages[:n], "note": None}

    def _upgrade_margin(self, pid: str, pos: str, mode: str, mine: list[str]) -> float | None:
        """How much `pid` improves the owner at `pos` (the spec's "improves your lineup"), or None."""
        p = self.state.players[pid]
        if mode == "winnow":
            pts = self._rank_pts()
            ppg = pts.get(pid)
            if not ppg:
                return None
            _, starters = starter_points(self.state, self.my_team, pts)
            at_pos = [pts.get(s, 0.0) for s in starters if self.state.players[s].pos == pos]
            worst = min(at_pos) if at_pos else 0.0
            return ppg - worst if ppg > worst else None
        value = self.values.get(pid, 0.0)
        if not value:
            return None
        if not mine:
            return value
        best = max(mine, key=lambda m: self.values.get(m, 0.0))
        best_v, best_age = self.values.get(best, 0.0), self.state.players[best].age
        if value > best_v:
            return value - best_v
        if (p.age and best_age and best_age - p.age >= LONGTERM_YOUNGER
                and value >= LONGTERM_YOUNGER_VALUE * best_v):
            return value - best_v  # negative: ranks after true value upgrades
        return None

    def find_upgrades(self, pos: str, mode: str = "winnow", n: int = 8) -> dict:
        """Up to n deals, across every other team, for a player at `pos` who improves the owner,
        each paired with its best fair package."""
        if pos not in FINDER_POSITIONS:
            raise ValueError(f"Pick one of {', '.join(FINDER_POSITIONS)}.")
        if mode not in MODES:
            raise ValueError(f"Unknown mode {mode!r}.")
        mine = [m for m in self.state.teams[self.my_team].players
                if m in self.state.players and self.state.players[m].pos == pos]
        targets = []
        for rid, team in self.state.teams.items():
            if rid == self.my_team:
                continue
            for pid in team.players:
                if pid in self.state.players and self.state.players[pid].pos == pos:
                    margin = self._upgrade_margin(pid, pos, mode, mine)
                    if margin is not None:
                        targets.append((margin, pid, rid))
        targets.sort(key=lambda t: -t[0])

        deals = []
        for _, pid, rid in targets[:FINDER_TARGETS]:
            # A quick simulation picks each target's best few packages; the first that still helps at the
            # full simulation is shown, with the numbers the trade evaluation will give when it's loaded.
            res = self.offers([pid], rid, mode, n=FINDER_RECHECK, sims=FINDER_SIMS)
            for pkg in res["packages"]:
                g = [self._asset(a["id"], self.my_team) for a in pkg["give"]]
                good, score, why = self._benefit_of(mode, g, [pid], rid, SIMS)
                if good:
                    deals.append({"target": self._row(pid), "partner": rid, "partner_name": self.state.teams[rid].name,
                                  "package": pkg | {"benefit": score, "why": why}})
                    break
        deals.sort(key=lambda d: -d["package"]["benefit"])
        if not deals:
            return {"deals": [], "note": f"No fair upgrade at {pos} right now."}
        return {"deals": deals[:n], "note": None}
