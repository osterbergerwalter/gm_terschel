"""Best starting lineup by projection."""

from __future__ import annotations

ELIGIBLE = {
    "FLEX": {"RB", "WR", "TE"},
    "SUPER_FLEX": {"QB", "RB", "WR", "TE"},
    "REC_FLEX": {"WR", "TE"},
    "WRRB_FLEX": {"WR", "RB"},
}


def _eligible(slot: str) -> set[str]:
    return ELIGIBLE.get(slot, {slot})


def optimal_lineup(players: list[tuple[str, str, float]], slots: list[str]) -> list[str | None]:
    """One player id (or None) per slot, in slot order.

    Slots are filled from most to least restrictive, each taking the best unused
    eligible player. Eligibility sets here are nested, so greedy is optimal.
    """
    ranked = sorted(players, key=lambda p: -p[2])
    used: set[str] = set()
    out: list[str | None] = [None] * len(slots)
    for i in sorted(range(len(slots)), key=lambda i: len(_eligible(slots[i]))):
        ok = _eligible(slots[i])
        pick = next((pid for pid, pos, _ in ranked if pid not in used and pos in ok), None)
        if pick is not None:
            used.add(pick)
            out[i] = pick
    return out
