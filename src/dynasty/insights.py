"""Trade fairness, recommendation and call-outs."""

from __future__ import annotations

from dataclasses import dataclass, field

FAIR_BAND = 0.10
WINNOW_GOOD = 0.01      # +1.0 percentage point of title odds
OFFSEASON_GOOD_PPG = 1.0  # starters' points per game, last season
LONGTERM_MAX_AGE_GAIN = 2.0


@dataclass(frozen=True)
class Fairness:
    give: float
    get: float
    diff: float
    fair: bool


def fairness(give_value: float, get_value: float) -> Fairness:
    top = max(give_value, get_value)
    diff = (get_value - give_value) / top if top else 0.0
    return Fairness(give_value, get_value, diff, bool(top) and abs(diff) <= FAIR_BAND)


@dataclass(frozen=True)
class Recommendation:
    verdict: str          # propose | counter | lopsided | pass
    reason: str
    fix: str | None = None


def _smallest_fix(fair: Fairness, assets: list[tuple[str, float]], to_get: bool) -> str | None:
    for label, v in sorted(assets, key=lambda a: a[1]):
        f = fairness(fair.give, fair.get + v) if to_get else fairness(fair.give + v, fair.get)
        if f.fair:
            return label
    return None


def _benefit(mode: str, title_delta: float | None, value_delta: float, age_delta: float | None,
             ppg_delta: float | None) -> tuple[bool, str]:
    """Does this deal help the owner in the chosen mode? Returns (good, why)."""
    if mode == "longterm":
        younger = age_delta is None or age_delta <= LONGTERM_MAX_AGE_GAIN
        if value_delta > 0 and younger:
            return True, f"gains {value_delta:,.0f} dynasty value without getting older"
        if value_delta <= 0:
            return False, "it loses dynasty value for a long-term build"
        return False, f"it adds {age_delta:.1f} years of age for a long-term build"
    if title_delta is None:
        if ppg_delta is not None and ppg_delta >= OFFSEASON_GOOD_PPG:
            return True, f"adds {ppg_delta:.1f} starter points/game based on last season"
        return False, "it doesn't add starter production based on last season"
    if title_delta >= WINNOW_GOOD:
        return True, f"adds {title_delta * 100:+.1f} pts of title odds"
    return False, f"it only moves your title odds {title_delta * 100:+.1f} pts"


def recommend(fair: Fairness, mode: str, title_delta: float | None, value_delta: float,
              age_delta: float | None, balancing_assets: list[tuple[str, float]],
              ppg_delta: float | None = None) -> Recommendation:
    """Helpfulness to the owner comes first; fairness only shapes how a helpful deal is pitched."""
    good, why = _benefit(mode, title_delta, value_delta, age_delta, ppg_delta)
    pct = f"{abs(fair.diff):.0%}"
    if not good:
        return Recommendation("pass", f"Doesn't help you: {why}.")
    if fair.diff < -FAIR_BAND:
        fix = _smallest_fix(fair, balancing_assets, to_get=True)
        ask = f"Ask them to add {fix}." if fix else "Ask for more from their side or take something off yours."
        return Recommendation("counter", f"It {why}, but you're overpaying by {pct} in dynasty value. {ask}", fix)
    if fair.diff > FAIR_BAND:
        fix = _smallest_fix(fair, balancing_assets, to_get=False)
        add = f"Add {fix} to make it fair." if fix else "Add something from your side to make it fair."
        return Recommendation("lopsided", f"It {why}, but they'd give {pct} more value than they get and will likely decline. {add}", fix)
    return Recommendation("propose", f"Fair on value ({fair.diff:+.0%}) and it {why}.")

TOUGH_SOS_RANK = 11        # hardest third of 32 defenses
INJURY_GAMES = 4
MARKET_MOVE = 0.05


@dataclass(frozen=True)
class Callout:
    kind: str   # schedule | byes | overlap | injury | market | needs
    text: str


@dataclass
class CalloutContext:
    incoming: list[str]
    outgoing: list[str]
    my_starters_after: list[str]
    my_starter_byes: dict[str, list[int]]
    player_team: dict[str, str]
    player_pos: dict[str, str]
    player_name: dict[str, str]
    sos: dict[str, int | None]
    byes: dict[str, list[int]]
    remaining_weeks: list[int]
    games_missed: dict[str, dict[int, int]]
    injury: dict[str, str | None]
    value: dict[str, float]
    trend: dict[str, float]
    partner_weak_positions: list[str]
    playoff_sos: dict[str, int | None] = field(default_factory=dict)
    playoff_weeks: list[int] = field(default_factory=list)


def callouts(c: CalloutContext) -> list[Callout]:
    out: list[Callout] = []
    name = lambda pid: c.player_name.get(pid, pid)  # noqa: E731
    remaining = set(c.remaining_weeks)

    for pid in c.incoming:
        rank = c.sos.get(pid)
        if rank is not None and rank <= TOUGH_SOS_RANK:
            out.append(Callout("schedule", f"Tough schedule: {name(pid)}'s remaining opponents rank {rank} of 32 "
                                           f"against {c.player_pos.get(pid, '')}s (1 = hardest)."))
        po_rank = c.playoff_sos.get(pid)
        if po_rank is not None and po_rank <= TOUGH_SOS_RANK and c.playoff_weeks:
            out.append(Callout("schedule", f"Tough playoff schedule: {name(pid)}'s opponents in weeks "
                                           f"{c.playoff_weeks[0]}–{c.playoff_weeks[-1]} rank {po_rank} of 32 "
                                           f"against {c.player_pos.get(pid, '')}s (1 = hardest)."))
        their_byes = set(c.byes.get(c.player_team.get(pid, ""), [])) & remaining
        clash = sorted({w for s, ws in c.my_starter_byes.items() if s != pid for w in ws} & their_byes)
        if clash:
            out.append(Callout("byes", f"Overlapping bye: {name(pid)} is off in week {', '.join(map(str, clash))}, "
                                       "same as one of your starters."))
        if pid not in c.my_starters_after:
            out.append(Callout("overlap", f"Roster overlap: {name(pid)} wouldn't crack your starting lineup by projection."))
        t = c.trend.get(pid, 0.0)
        if t <= -MARKET_MOVE:
            out.append(Callout("market", f"Market: {name(pid)}'s value is down {abs(t):.0%} in 30 days, so you're buying low."))
        elif t >= MARKET_MOVE:
            out.append(Callout("market", f"Market: {name(pid)}'s value is up {t:.0%} in 30 days, so you're buying high."))

    for pid in c.outgoing:
        t = c.trend.get(pid, 0.0)
        if t >= MARKET_MOVE:
            out.append(Callout("market", f"Market: {name(pid)}'s value is up {t:.0%} in 30 days, so you're selling high."))
        elif t <= -MARKET_MOVE:
            out.append(Callout("market", f"Market: {name(pid)}'s value is down {abs(t):.0%} in 30 days, so you're selling low."))

    for pid in c.incoming + c.outgoing:
        missed = {s: m for s, m in c.games_missed.get(pid, {}).items() if m >= INJURY_GAMES}
        status = c.injury.get(pid)
        if missed or status:
            parts = [f"missed {m} games in {s}" for s, m in sorted(missed.items(), reverse=True)]
            if status:
                parts.insert(0, f"currently {status}")
            out.append(Callout("injury", f"Injury history: {name(pid)} {'; '.join(parts)}."))

    if c.partner_weak_positions:
        out.append(Callout("needs", f"Their needs: they're thin at {', '.join(c.partner_weak_positions)} — "
                                    "a player there may matter more to them than a pick."))
    return out
