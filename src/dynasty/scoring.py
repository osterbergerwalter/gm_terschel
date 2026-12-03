"""Fantasy points from a stat line under the league's scoring settings."""


def score(stats: dict[str, float], scoring: dict[str, float]) -> float:
    return float(sum(v * scoring[k] for k, v in stats.items() if k in scoring and v))
