"""Kicker context: range, accuracy, where they kick and how often their team kicks.

All from Sleeper: weekly stat rows (field goals by distance, extra points) and the
NFL schedule (home and away), plus a fixed table of stadium roofs.
"""

from __future__ import annotations

SCHEDULE_URL = "https://api.sleeper.com/schedule/nfl/regular/{season}"

# Home stadium of each NFL team. "dome" is a fixed roof, "retractable" can close,
# "open" is open air. Denver is the only one at real altitude (5,280 ft).
# Games played abroad (London, Mexico City...) are counted at the listed home team's stadium.
STADIUMS: dict[str, dict] = {
    t: {"roof": roof, "altitude": t == "DEN"}
    for roof, teams in {
        "dome": ("DET", "LAC", "LAR", "LV", "MIN", "NO"),
        "retractable": ("ARI", "ATL", "DAL", "HOU", "IND"),
        "open": ("BAL", "BUF", "CAR", "CHI", "CIN", "CLE", "DEN", "GB", "JAX", "KC", "MIA", "NE", "NYG",
                 "NYJ", "PHI", "PIT", "SEA", "SF", "TB", "TEN", "WAS"),
    }.items()
    for t in teams
}
INDOORS = {"dome", "retractable"}

BUCKETS = ("0-39", "40-49", "50-59", "50+", "60+")


def _is_kicker_game(r: dict) -> bool:
    return (r.get("player") or {}).get("position") == "K" and (r.get("stats") or {}).get("gp", 0) >= 1


def _pct(made: float, att: float) -> float | None:
    return made / att if att else None


def kicker_stats(rows: list[dict]) -> dict[str, dict]:
    """player id -> totals, per-game rates and accuracy, from weekly (or season) stat rows."""
    acc: dict[str, dict[str, float]] = {}
    for r in rows:
        if not _is_kicker_game(r):
            continue
        st = r["stats"]
        a = acc.setdefault(r["player_id"], {"gp": 0, "fga": 0, "fgm": 0, "xpa": 0, "xpm": 0, "long": 0,
                                            "a40": 0, "m40": 0, "a50": 0, "m50": 0, "a60": 0, "m60": 0})
        g = lambda k: st.get(k) or 0  # noqa: E731
        a["gp"] += st.get("gp", 1)
        a["fga"] += g("fga")
        a["fgm"] += g("fgm")
        a["xpa"] += g("xpa")
        a["xpm"] += g("xpm")
        a["long"] = max(a["long"], g("fgm_lng"))
        a["m40"] += g("fgm_40_49")
        a["a40"] += g("fgm_40_49") + g("fgmiss_40_49")
        m60, x60 = g("fgm_60p"), g("fgmiss_60p")
        m50 = max(g("fgm_50p"), g("fgm_50_59") + m60)
        a["m50"] += m50
        a["a50"] += m50 + max(g("fgmiss_50p"), g("fgmiss_50_59") + x60)
        a["m60"] += m60
        a["a60"] += m60 + x60
    out = {}
    for pid, a in acc.items():
        gp = a["gp"]
        buckets = {
            "0-39": {"att": a["fga"] - a["a50"] - a["a40"], "made": a["fgm"] - a["m50"] - a["m40"]},
            "40-49": {"att": a["a40"], "made": a["m40"]},
            "50-59": {"att": a["a50"] - a["a60"], "made": a["m50"] - a["m60"]},
            "50+": {"att": a["a50"], "made": a["m50"]},
            "60+": {"att": a["a60"], "made": a["m60"]},
        }
        buckets = {k: {"att": int(v["att"]), "made": int(v["made"])} for k, v in buckets.items()}
        out[pid] = {
            "gp": int(gp), "fga": int(a["fga"]), "fgm": int(a["fgm"]), "xpa": int(a["xpa"]), "xpm": int(a["xpm"]),
            "fga_pg": a["fga"] / gp, "xpa_pg": a["xpa"] / gp,
            "fg_pct": _pct(a["fgm"], a["fga"]), "xp_pct": _pct(a["xpm"], a["xpa"]),
            "misses_pg": (a["fga"] - a["fgm"] + a["xpa"] - a["xpm"]) / gp,
            "long_att_pg": a["a50"] / gp, "long_made_pg": a["m50"] / gp,
            "long": int(a["long"]) or None,
            "buckets": {k: v | {"pct": _pct(v["made"], v["att"])} for k, v in buckets.items()},
        }
    return out


def team_kicking(rows: list[dict]) -> dict[str, dict]:
    """NFL team -> field goal tries per game and kick share: the share of its scoring trips
    (field goal tries + extra point tries) that end in a field goal try. Rank 1 = most kick-heavy."""
    fga: dict[str, float] = {}
    xpa: dict[str, float] = {}
    weeks: dict[str, set] = {}
    season_gp: dict[str, float] = {}  # season-total rows have no week: count their games instead
    for r in rows:
        if not _is_kicker_game(r) or not r.get("team"):
            continue
        t, st = r["team"], r["stats"]
        fga[t] = fga.get(t, 0) + (st.get("fga") or 0)
        xpa[t] = xpa.get(t, 0) + (st.get("xpa") or 0)
        if r.get("week") is None:
            season_gp[t] = season_gp.get(t, 0) + st["gp"]
        else:
            weeks.setdefault(t, set()).add(r["week"])
    games = {t: len(weeks.get(t, ())) + season_gp.get(t, 0) for t in fga}
    out = {t: {"fga_pg": fga[t] / games[t], "xpa_pg": xpa[t] / games[t],
               "kick_share": _pct(fga[t], fga[t] + xpa[t])} for t in games}
    ranked = sorted((t for t in out if out[t]["kick_share"] is not None), key=lambda t: -out[t]["kick_share"])
    for i, t in enumerate(ranked, 1):
        out[t]["kick_share_rank"] = i
    for t in out:
        out[t].setdefault("kick_share_rank", None)
        out[t]["teams"] = len(ranked)
    return out


def venues(games: list[dict]) -> dict[str, dict[int, str]]:
    """NFL team -> week -> home team of that week's game (whose stadium it's played in)."""
    out: dict[str, dict[int, str]] = {}
    for g in games:
        if g.get("home") and g.get("away") and g.get("week"):
            out.setdefault(g["home"], {})[g["week"]] = g["home"]
            out.setdefault(g["away"], {})[g["week"]] = g["home"]
    return out


def indoor_share(team: str, weeks: list[int], venue: dict[str, dict[int, str]]) -> float | None:
    """Share of the team's games in these weeks played under a roof (dome or retractable)."""
    hosts = [venue.get(team, {}).get(w) for w in weeks]
    hosts = [h for h in hosts if h in STADIUMS]
    return sum(STADIUMS[h]["roof"] in INDOORS for h in hosts) / len(hosts) if hosts else None


def kicker_profile(pid: str, team: str | None, kstats: dict, teams: dict, venue: dict,
                   played: list[int], remaining: list[int]) -> dict | None:
    """Everything the profile shows about a kicker; None if he hasn't kicked in a game."""
    if pid not in kstats:
        return None
    home = STADIUMS.get(team or "")
    return kstats[pid] | {
        "home": {"team": team, **home} if home else None,
        "indoor_played": indoor_share(team, played, venue) if team else None,
        "indoor_left": indoor_share(team, remaining, venue) if team else None,
        "team": teams.get(team or ""),
    }


BIG_LEG_MADE_PG = 0.6  # 50+ yard makes per game, about 10 a season: roughly the top quarter of kickers in 2026
BIG_LEG_MIN_GP = 4


def kicker_labels(k: dict | None, team: str | None) -> list[str]:
    """Board labels for a kicker: big_leg (makes long field goals often), indoor_k (home roof)."""
    out = []
    if k and k["gp"] >= BIG_LEG_MIN_GP and k["long_made_pg"] >= BIG_LEG_MADE_PG:
        out.append("big_leg")
    if k is not None and STADIUMS.get(team or "", {}).get("roof") in INDOORS:
        out.append("indoor_k")
    return out
