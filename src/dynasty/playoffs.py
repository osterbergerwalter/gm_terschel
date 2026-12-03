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
