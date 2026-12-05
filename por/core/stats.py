"""Bootstrap CIs (clustered by item/pair so repeated runs of the same item aren't treated as independent) and pass^k."""
from __future__ import annotations

import random
from collections import defaultdict


def cluster_bootstrap(rows: list[dict], value, cluster: str, *, B: int = 2000, seed: int = 0,
                      alpha: float = 0.05) -> tuple[float, float, float]:
    """Mean of value(row) with a percentile CI, resampling whole clusters (e.g. pair_id) with replacement."""
    groups = defaultdict(list)
    for r in rows:
        groups[r[cluster]].append(value(r))
    keys = list(groups)
    if not keys:
        return (float("nan"),) * 3
    flat = [v for k in keys for v in groups[k]]
    point = sum(flat) / len(flat)
    rng = random.Random(seed)
    stats = []
    for _ in range(B):
        s = n = 0
        for _k in range(len(keys)):
            g = groups[keys[rng.randrange(len(keys))]]
            s += sum(g)
            n += len(g)
        stats.append(s / n if n else 0.0)
    stats.sort()
    lo = stats[int((alpha / 2) * B)]
    hi = stats[min(B - 1, int((1 - alpha / 2) * B))]
    return point, lo, hi


def pass_hat_k(rows: list[dict], k: int, *, item: str, pass_field: str = "pass") -> float | None:
    """pass^k: share of items whose first k runs ALL pass (only items with >= k runs)."""
    by = defaultdict(list)
    for r in rows:
        by[r[item]].append(bool(r[pass_field]))
    elig = [v[:k] for v in by.values() if len(v) >= k]
    if not elig:
        return None
    return sum(all(v) for v in elig) / len(elig)


def fmt_ci(p, lo, hi, pct=True) -> str:
    if p != p:  # nan
        return "n/a"
    if pct:
        return f"{100 * p:.0f}% [{100 * lo:.0f}–{100 * hi:.0f}]"
    return f"{p:.3f} [{lo:.3f}–{hi:.3f}]"
