"""Trade fairness, recommendation and call-outs."""

from __future__ import annotations

from dataclasses import dataclass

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


def recommend(fair: Fairness, mode: str, title_delta: float | None, value_delta: float,
              age_delta: float | None, balancing_assets: list[tuple[str, float]],
              ppg_delta: float | None = None) -> Recommendation:
    pct = f"{abs(fair.diff):.0%}"
    if fair.diff < -FAIR_BAND:
        fix = _smallest_fix(fair, balancing_assets, to_get=True)
        ask = f"Ask them to add {fix}." if fix else "Ask for more from their side or take something off yours."
        return Recommendation("counter", f"You're overpaying by {pct} in dynasty value. {ask}", fix)
    if fair.diff > FAIR_BAND:
        fix = _smallest_fix(fair, balancing_assets, to_get=False)
        add = f"Add {fix} to make it fair." if fix else "Add something from your side to make it fair."
        return Recommendation("lopsided", f"They'd be giving {pct} more value than they get; they'll likely decline. {add}", fix)

    if mode == "longterm":
        younger = age_delta is None or age_delta <= LONGTERM_MAX_AGE_GAIN
        if value_delta > 0 and younger:
            return Recommendation("propose", f"Fair, gains {value_delta:,.0f} dynasty value without getting older.")
        why = "loses dynasty value" if value_delta <= 0 else f"adds {age_delta:.1f} years of age"
        return Recommendation("pass", f"Fair, but it {why} for a long-term build.")

    if title_delta is None:
        if ppg_delta is not None and ppg_delta >= OFFSEASON_GOOD_PPG:
            return Recommendation("propose", f"Fair, and adds {ppg_delta:.1f} starter points/game based on last season.")
        return Recommendation("pass", "Fair, but doesn't add starter production based on last season.")
    if title_delta >= WINNOW_GOOD:
        return Recommendation("propose", f"Fair on value ({fair.diff:+.0%}) and adds {title_delta * 100:+.1f} pts of title odds.")
    return Recommendation("pass", f"Fair, but it changes your title odds by only {title_delta * 100:+.1f} pts.")
