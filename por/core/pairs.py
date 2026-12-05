"""Twin (minimal-pair) logic shared by both suites.

A pair passes only if BOTH twins pass in the SAME run/trial. We also report:
  asymmetry  |pA - pB|   (does the model do much better on one side of the flip?)
  baseline   pA * pB     (pair pass rate expected if the two twins were independent coin flips)
Pair pass well below pA*pB means failures concentrate on pairs (the model ignores the flipped fact).
"""
from __future__ import annotations

from collections import defaultdict
from typing import Iterable


def pair_results(rows: Iterable[dict], *, key=("model", "run"), pass_field="pass") -> list[dict]:
    """rows need: pair_id, twin ('A'|'B'), the key fields, and pass_field. Returns one row per (key..., pair_id)."""
    groups: dict[tuple, dict] = defaultdict(dict)
    for r in rows:
        if not r.get("pair_id"):
            continue
        k = tuple(r.get(f) for f in key) + (r["pair_id"],)
        groups[k][r["twin"]] = r
    out = []
    for k, tw in groups.items():
        a, b = tw.get("A"), tw.get("B")
        complete = a is not None and b is not None
        rec = {f: v for f, v in zip(key, k[:-1])}
        rec.update(pair_id=k[-1], complete=complete,
                   pass_A=bool(a and a.get(pass_field)), pass_B=bool(b and b.get(pass_field)))
        rec["pair_pass"] = complete and rec["pass_A"] and rec["pass_B"]
        out.append(rec)
    return out


def pair_summary(pairs: list[dict]) -> dict:
    pairs = [p for p in pairs if p["complete"]]
    n = len(pairs)
    if not n:
        return {"n_pairs": 0}
    pa = sum(p["pass_A"] for p in pairs) / n
    pb = sum(p["pass_B"] for p in pairs) / n
    pp = sum(p["pair_pass"] for p in pairs) / n
    single = (pa + pb) / 2
    return {"n_pairs": n, "pA": pa, "pB": pb, "single_pass": single, "pair_pass": pp,
            "asymmetry": abs(pa - pb), "independence_baseline": pa * pb,
            "one_side_only": sum(p["pass_A"] != p["pass_B"] for p in pairs) / n}


def twin_diff(a: dict, b: dict, *, flipped: set[str], side_effects: set[str] = frozenset(),
              whitelist: set[str] = frozenset({"id", "twin"})) -> list[str]:
    """Return the fields where twins differ OTHER than the flipped fact, its declared side effects and whitelisted
    swaps. Empty list == a valid minimal pair. Nested dicts are compared by dotted path."""
    bad = []

    def walk(x, y, path):
        if isinstance(x, dict) and isinstance(y, dict):
            for kk in set(x) | set(y):
                walk(x.get(kk), y.get(kk), f"{path}.{kk}" if path else kk)
            return
        if x != y:
            top = path.split(".")[0]
            if path in flipped or top in flipped or path in side_effects or top in side_effects or top in whitelist:
                return
            bad.append(path)

    walk(a, b, "")
    return sorted(bad)
