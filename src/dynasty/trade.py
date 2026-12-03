"""Parsing trade assets and applying a trade to a copy of the league."""

from __future__ import annotations

import copy
import difflib
import re
from dataclasses import dataclass

from dynasty.league import LeagueState, Pick

_PICK_RE = re.compile(r"^\s*(\d{4})\s+(?:r(?:ound)?\s*)?(\d)(?:st|nd|rd|th)?\s*(?:\((\d+)\))?\s*$", re.I)


class AmbiguousName(ValueError):
    def __init__(self, text: str, candidates: list[str], ids: list[str] | None = None):
        self.text = text
        self.candidates = candidates
        self.ids = ids or []
        hint = f"; did you mean: {', '.join(candidates)}" if candidates else ""
        super().__init__(f"can't tell which player '{text}' means{hint}")


Asset = str | Pick


@dataclass
class Trade:
    team_a: int
    team_b: int
    a_gives: list[Asset]
    b_gives: list[Asset]


def parse_asset(text: str, owner: int, state: LeagueState) -> Asset:
    m = _PICK_RE.match(text)
    if m:
        season, rnd = int(m.group(1)), int(m.group(2))
        original = int(m.group(3)) if m.group(3) else owner
        pick = Pick(season, rnd, original)
        if pick not in state.picks.get(owner, []):
            raise ValueError(f"{state.teams[owner].name} doesn't own the {text.strip()} pick")
        return pick

    roster = {pid: state.players[pid].name for pid in state.teams[owner].players if pid in state.players}
    q = text.strip().lower()
    exact = [pid for pid, n in roster.items() if n.lower() == q]
    if len(exact) == 1:
        return exact[0]
    hits = [pid for pid, n in roster.items() if q in n.lower()]
    if not hits:
        close = set(difflib.get_close_matches(q, [n.lower() for n in roster.values()], n=5, cutoff=0.6))
        hits = [pid for pid, n in roster.items() if n.lower() in close]
    if len(hits) == 1:
        return hits[0]
    hits.sort(key=lambda pid: roster[pid])
    raise AmbiguousName(text, [roster[pid] for pid in hits], hits)


def find_team(text: str, state: LeagueState) -> int:
    q = text.strip().lower()
    if q.isdigit() and int(q) in state.teams:
        return int(q)
    for t in state.teams.values():
        if q in (t.owner.lower(), t.name.lower()):
            return t.roster_id
    hits = [t.roster_id for t in state.teams.values() if q in t.name.lower() or q in t.owner.lower()]
    if len(hits) == 1:
        return hits[0]
    raise ValueError(f"can't find a single team matching '{text}'")


def _move(state: LeagueState, asset: Asset, src: int, dst: int) -> None:
    if isinstance(asset, Pick):
        state.picks[src].remove(asset)
        state.picks[dst].append(asset)
        return
    s, d = state.teams[src], state.teams[dst]
    s.players.remove(asset)
    s.taxi.discard(asset)
    s.reserve.discard(asset)
    d.players.append(asset)


def apply_trade(state: LeagueState, trade: Trade) -> LeagueState:
    new = copy.deepcopy(state)
    for a in trade.a_gives:
        _move(new, a, trade.team_a, trade.team_b)
    for a in trade.b_gives:
        _move(new, a, trade.team_b, trade.team_a)
    return new
