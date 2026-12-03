"""Playoff seeding and the fixed 6-team bracket."""

from __future__ import annotations

# Seed numbers (1-based). Round 1: 4v5 and 3v6; round 2: 1 v W(4v5), 2 v W(3v6); then final.
ROUND1 = [(4, 5), (3, 6)]


def seed_playoffs(wins: dict[int, float], pf: dict[int, float], division: dict[int, int],
                  n_seeds: int = 6) -> list[int]:
    """Division winners first (by wins, then points-for), then best remaining."""
    key = lambda rid: (-wins[rid], -pf[rid])  # noqa: E731
    winners = [min((r for r in wins if division[r] == d), key=key) for d in sorted(set(division.values()))]
    seeds = sorted(winners, key=key)
    rest = sorted((r for r in wins if r not in winners), key=key)
    return (seeds + rest)[:n_seeds]


def order_nonplayoff(rids: list[int], wins: dict[int, float], pf: dict[int, float],
                     rule: str = "record") -> list[int]:
    """Non-playoff teams in draft order, worst first. "record": fewest wins, ties to lower points-for;
    "points": lowest points-for. Unknown rules fall back to "record"."""
    if rule == "points":
        return sorted(rids, key=lambda r: (pf[r], r))
    return sorted(rids, key=lambda r: (wins[r], pf[r], r))


def order_playoff(seeds: list[int], out_round: dict[int, int], champion: int) -> list[int]:
    """Playoff teams in draft order: earlier exits pick first, same-round exits worse seed first,
    champion last."""
    out = sorted(out_round, key=lambda r: (out_round[r], -seeds.index(r)))
    return out + [champion]


def draft_slots(nonplayoff: list[int], playoff: list[int]) -> dict[int, int]:
    """Roster id -> draft slot (1-based); non-playoff teams first."""
    return {rid: i + 1 for i, rid in enumerate(nonplayoff + playoff)}


def tier_of(slot: int, n: int) -> str:
    """FantasyCalc tier for a 1-based slot in an n-team draft."""
    rank = slot - 1
    return "Early" if rank < n / 3 else "Mid" if rank < 2 * n / 3 else "Late"
