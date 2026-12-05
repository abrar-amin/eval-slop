"""Measured API spend from saved usage (Suite B raw responses, Suite S transcripts). Prices: $/MTok, from the
providers' model pages checked 2026-12-05 (research/api_reference.md). Cached input billed at 10%, cache writes 125%.

  python -m por.cost
"""
from __future__ import annotations

import json
from collections import defaultdict

from por.core.io import ROOT, read_jsonl

PRICE = {"gpt-6.2-astra": (8, 40), "gpt-6.2-sol": (2, 10), "gpt-6-luna": (0.10, 0.50), "claude-opus-5-5": (4, 20),
         "claude-sonnet-5-5": (2, 10), "claude-haiku-5-5": (0.10, 0.50), "gemini-4-argon": (4, 20)}
SEARCH = 0.010  # $ per web search call


def usage_cost(model_id, u):
    pin, pout = PRICE.get(model_id, (0, 0))
    if not u:
        return 0.0
    if "input_tokens_details" in u or "output_tokens_details" in u:  # OpenAI Responses
        cached = (u.get("input_tokens_details") or {}).get("cached_tokens", 0)
        return ((u.get("input_tokens", 0) - cached) * pin + cached * pin * 0.1 + u.get("output_tokens", 0) * pout) / 1e6
    return ((u.get("input_tokens", 0) * pin + u.get("cache_read_input_tokens", 0) * pin * 0.1 +
             u.get("cache_creation_input_tokens", 0) * pin * 1.25 + u.get("output_tokens", 0) * pout) / 1e6)


def main():
    tot = defaultdict(float)
    n = defaultdict(int)
    for r in read_jsonl(ROOT / "results" / "suite_b" / "responses.jsonl"):
        if r["model"].startswith("baseline") or not r.get("raw_path"):
            continue
        raw = json.loads((ROOT / r["raw_path"]).read_text()) if (ROOT / r["raw_path"]).exists() else None
        us = [x.get("usage") for x in (raw.get("responses") if isinstance(raw, dict) and "responses" in raw else [raw])] if raw else []
        tot[("B", r["model"])] += sum(usage_cost(r["model_id"], u) for u in us) + SEARCH * (r.get("n_searches") or 0)
        n[("B", r["model"])] += 1
    for tj in (ROOT / "results" / "suite_s" / "runs").rglob("transcript.json"):
        run = json.loads((tj.parent / "run.json").read_text())
        if run["provider"] == "baseline":
            continue
        for e in json.loads(tj.read_text()):
            if e.get("role") == "assistant":
                tot[("S", run["model"])] += usage_cost(run["model_id"], e.get("usage"))
        n[("S", run["model"])] += 1
    print(f"{'suite':5s} {'model':20s} {'calls/trials':>12s} {'$ total':>9s} {'$ each':>8s}")
    for k in sorted(tot):
        print(f"{k[0]:5s} {k[1]:20s} {n[k]:12d} {tot[k]:9.2f} {tot[k] / max(1, n[k]):8.3f}")
    print(f"TOTAL ${sum(tot.values()):.2f}")


if __name__ == "__main__":
    main()
