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


PICK_DISCOUNT_NOTE = " (picks counted 10% less per year until they're drafted)"


def _benefit(mode: str, title_delta: float | None, value_delta: float, age_delta: float | None,
             ppg_delta: float | None, picks_discounted: bool = False) -> tuple[bool, str]:
    """Does this deal help the owner in the chosen mode? Returns (good, why). In Long-term, value_delta
    counts picks at their discounted (judged) value; picks_discounted says so in the reason."""
    if mode == "longterm":
        younger = age_delta is None or age_delta <= LONGTERM_MAX_AGE_GAIN
        note = PICK_DISCOUNT_NOTE if picks_discounted else ""
        if value_delta > 0 and younger:
            return True, f"gains {value_delta:,.0f} dynasty value without getting older{note}"
        if value_delta <= 0 and picks_discounted:
            return False, f"it loses dynasty value for a long-term build{note}"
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
              ppg_delta: float | None = None, picks_discounted: bool = False) -> Recommendation:
    """Helpfulness to the owner comes first; fairness only shapes how a helpful deal is pitched."""
    good, why = _benefit(mode, title_delta, value_delta, age_delta, ppg_delta, picks_discounted)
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


# ---------- Abe's one-liners (original, Lincoln-flavoured) ----------
ABE_LINES: dict[str, list[str]] = {
    "propose": [
        "With malice toward none, and fairness to all. Send it.",
        "A fair deal, honestly struck. Abe would sign this one.",
        "Both sides walk away whole. That's how a league stays united.",
        "Honest value for honest value. Propose it with a clear conscience.",
    ],
    "counter": [
        "You're paying more than a fair price. Even Abe haggled for a good deal.",
        "Close, but the ledger leans their way. Ask for a little more.",
        "A fair price is a fair price. Counter, politely.",
        "You're giving too much for what you get. Ask them to even it out.",
    ],
    "lopsided": [
        "You can fool some of the managers some of the time... but not on Abe's watch.",
        "This one robs them blind. Add something, honest Abe.",
        "A win this big would cost you trust in this league. Even it out.",
        "Too good to be fair. Give them a reason to say yes and still like you.",
    ],
    "pass": [
        "A house divided cannot stand, and neither can this roster.",
        "This one doesn't move the needle. Keep your powder dry.",
        "Fair or not, it doesn't help you. Abe says pass.",
        "Better to keep what you have than trade for nothing.",
    ],
    # For the shareable card: about the deal, not either side's private read.
    "share_fair": [
        "With malice toward none, and fairness to all.",
        "Honest value for honest value. Both sides walk away whole.",
        "A fair deal, honestly struck.",
    ],
    "share_uneven": [
        "Not quite even yet. A fair middle is out there.",
        "Close, but the scales still tip. Let's find a fair middle.",
        "A little lopsided for now. Keep talking.",
    ],
    "picks": [
        "Four score and seven picks ago... is that a whole draft class you're sending?",
        "That's a lot of future for the present. Make sure the title is worth it.",
        "Spending picks like it's the last season ever. Is it?",
    ],
}


def abe_line(verdict: str, assets: list[str], picks_given: int = 0) -> str:
    """One-liner for a recommendation; the same trade always gets the same line."""
    import hashlib

    pool = ABE_LINES["picks"] if picks_given >= 3 else ABE_LINES.get(verdict, ABE_LINES["pass"])
    h = int(hashlib.sha1("|".join(sorted(assets)).encode()).hexdigest(), 16)
    return pool[h % len(pool)]


def share_line(fair: bool, assets: list[str]) -> str:
    """Neutral one-liner for the shareable trade card."""
    return abe_line("share_fair" if fair else "share_uneven", assets)


# ---------- Warren's one-liners (original, value-investor flavoured) ----------
WARREN_LINES: list[str] = [
    "Buy the backup before the starter's ankle makes headlines.",
    "Cheap today, pricey on Monday. That's the whole game.",
    "Nobody rings a bell at the bottom. Warren just checks the wire.",
    "Be greedy when your leaguemates are asleep on the waiver wire.",
    "A roster spot is capital. Spend it where the upside is.",
    "The best bargains are the ones nobody else bothered to read about.",
]


def warren_line(seed: str) -> str:
    """Warren's one-liner; the same page always gets the same line."""
    import hashlib

    return WARREN_LINES[int(hashlib.sha1(seed.encode()).hexdigest(), 16) % len(WARREN_LINES)]
