"""Playoff seeding and the fixed 6-team bracket."""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache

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


@dataclass(frozen=True)
class Lottery:
    """A weighted draft lottery among the non-playoff teams, worst team first: `weights` are each team's
    slips in the hat, `floors` the lowest pick each of the worst teams can fall to. Every pick is drawn;
    a team still in the hat when its floor pick comes up takes it."""
    weights: tuple[int, ...]
    floors: tuple[int, ...] = ()

    @classmethod
    def from_setting(cls, raw) -> "Lottery | None":
        """From settings.json ({"weights": [...], "floors": [...]}); None when missing or malformed."""
        if not isinstance(raw, dict):
            return None
        w, f = raw.get("weights"), raw.get("floors") or []
        ok = (isinstance(w, list) and w and all(isinstance(x, int) and x > 0 for x in w)
              and isinstance(f, list) and len(f) <= len(w) and all(isinstance(x, int) and 1 <= x <= len(w) for x in f))
        return cls(tuple(w), tuple(f)) if ok else None


@lru_cache(maxsize=16)
def lottery_odds(lottery: Lottery) -> list[list[float]]:
    """[place][pick - 1]: the chance the place-th worst non-playoff team gets each lottery pick."""
    m = len(lottery.weights)
    floors = dict(enumerate(lottery.floors))
    out = [[0.0] * m for _ in range(m)]
    # Who is still in the hat is all that matters for the next draw, so merge draw orders that leave the
    # same teams: about 2^m states instead of m! orders.
    states: dict[frozenset[int], float] = {frozenset(range(m)): 1.0}
    for pick in range(m):
        nxt: dict[frozenset[int], float] = {}
        for left, p in states.items():
            due = sorted(t for t in left if floors.get(t, m + 1) <= pick + 1)  # must go now (worst first)
            if due:
                takes = [(due[0], p)]
            else:
                total = sum(lottery.weights[t] for t in left)
                takes = [(t, p * lottery.weights[t] / total) for t in left]
            for t, q in takes:
                out[t][pick] += q
                rest = left - {t}
                nxt[rest] = nxt.get(rest, 0.0) + q
        states = nxt
    return out


def nonplayoff_slot_odds(order: list[int], lottery: Lottery | None) -> dict[int, list[float]]:
    """Each non-playoff team's odds over the first len(order) picks, from their order (worst first):
    the lottery's odds when it fits this many teams, otherwise exactly their place."""
    m = len(order)
    if lottery is not None and len(lottery.weights) == m:
        table = lottery_odds(lottery)
        return {rid: list(table[i]) for i, rid in enumerate(order)}
    return {rid: [1.0 if s == i else 0.0 for s in range(m)] for i, rid in enumerate(order)}
