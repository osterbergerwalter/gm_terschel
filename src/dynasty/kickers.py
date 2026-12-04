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


# ---------- value ----------
# Expected points per game come from three things that hold up better than a season's
# points: tries per game, how far they are (distance mix) and how often he makes them.
# Each is pulled toward the league's average by a prior worth this many games or tries,
# so a kicker with few games doesn't look great or awful off a handful of kicks.
DIST = ("0-39", "40-49", "50-59", "60+")
TYPICAL_YDS = {"0-39": 30, "40-49": 45, "50-59": 54, "60+": 62}  # for leagues that score per yard
MIN_GP = 4
PRIOR_GAMES = 6  # tries per game
PRIOR_TRIES = 30  # distance mix and extra point accuracy
PRIOR_ACC = 15  # field goal accuracy at each distance
INDOOR_FG_BONUS = 0.03  # make rate gain under a roof vs open air (about 2-4 points of FG% in recent seasons)
# Dynasty value per point per game above the last starting kicker: what this league's veteran
# (28+) RB, WR and TE starters get per point per game above their position's last starter,
# measured from FantasyCalc in December 2026 (RB 460, WR 417, TE 432).
VALUE_PER_PPG = 435


def bucket_points(scoring: dict[str, float]) -> dict[str, float]:
    """Points for a make at each distance, a miss, and an extra point made or missed, in this league."""
    g = lambda k: float(scoring.get(k, 0) or 0)  # noqa: E731
    flat, per_yd, over30 = g("fgm"), g("fgm_yds"), g("fgm_yds_over_30")
    base = {"0-39": (g("fgm_0_19") + g("fgm_20_29") + g("fgm_30_39")) / 3,
            "40-49": g("fgm_40_49"),
            "50-59": g("fgm_50_59") + g("fgm_50p"),
            "60+": g("fgm_60p") + g("fgm_50p")}
    out = {b: base[b] + flat + per_yd * TYPICAL_YDS[b] + over30 * max(0, TYPICAL_YDS[b] - 30) for b in DIST}
    return out | {"miss": g("fgmiss"), "xp": g("xpm"), "xp_miss": g("xpmiss")}


def league_baseline(kstats: dict[str, dict]) -> dict:
    """League averages the expected points are pulled toward: kickers with MIN_GP+ games."""
    ks = [k for k in kstats.values() if k["gp"] >= MIN_GP] or list(kstats.values())
    total = lambda f: sum(f(k) for k in ks)  # noqa: E731
    gp, fga, xpa = total(lambda k: k["gp"]), total(lambda k: k["fga"]), total(lambda k: k["xpa"])
    att = {b: total(lambda k: k["buckets"][b]["att"]) for b in DIST}
    made = {b: total(lambda k: k["buckets"][b]["made"]) for b in DIST}
    return {"fga_pg": fga / gp if gp else 0.0, "xpa_pg": xpa / gp if gp else 0.0,
            "mix": {b: att[b] / fga if fga else 0.25 for b in DIST},
            "acc": {b: made[b] / att[b] if att[b] else 0.0 for b in DIST},
            "xp_pct": total(lambda k: k["xpm"]) / xpa if xpa else 0.95}


def _shrink(total: float, n: float, prior: float, weight: float) -> float:
    return (total + prior * weight) / (n + weight)


def expected_ppg(k: dict, league: dict, scoring: dict[str, float], indoor_shift: float = 0.0) -> float:
    """Points per game to expect from here. indoor_shift is the change in his share of games
    under a roof (rest of the season minus so far), from -1 to 1."""
    pts = bucket_points(scoring)
    gp = k["gp"]
    fga = _shrink(k["fga"], gp, league["fga_pg"], PRIOR_GAMES)
    xpa = _shrink(k["xpa"], gp, league["xpa_pg"], PRIOR_GAMES)
    per_try = 0.0
    for b in DIST:
        bk = k["buckets"][b]
        share = _shrink(bk["att"], k["fga"], league["mix"][b], PRIOR_TRIES)
        acc = _shrink(bk["made"], bk["att"], league["acc"][b], PRIOR_ACC) + INDOOR_FG_BONUS * indoor_shift
        acc = min(1.0, max(0.0, acc))
        per_try += share * (acc * pts[b] + (1 - acc) * pts["miss"])
    xp = _shrink(k["xpm"], k["xpa"], league["xp_pct"], PRIOR_TRIES)
    return fga * per_try + xpa * (xp * pts["xp"] + (1 - xp) * pts["xp_miss"])


def kicker_values(ppg: dict[str, float], starters: int, pool: set[str] | None = None) -> dict[str, dict]:
    """Dynasty value: expected points per game above the last starting kicker (the
    (starters+1)th best of the pool, default everyone), at VALUE_PER_PPG per point. Below him is worth 0."""
    ranked = sorted((e for pid, e in ppg.items() if pool is None or pid in pool), reverse=True)
    if not ranked:
        return {}
    repl = ranked[min(starters, len(ranked) - 1)]
    return {pid: {"expected_ppg": e, "replacement": repl, "value": max(0.0, e - repl) * VALUE_PER_PPG}
            for pid, e in ppg.items()}
