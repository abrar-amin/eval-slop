"""Run Suite B items against the assistants. Saves raw API JSON + one normalized response row per call.

  python -m por.suite_b.run --models claude-opus-5-5,gpt-6.2-astra --items pilot --runs 1
  python -m por.suite_b.run                      # all items, all enabled models, runs per models.yaml tier
"""
from __future__ import annotations

import argparse
import concurrent.futures as cf
import datetime as dt
import json
import threading
import traceback

from por.core.io import ROOT, TOOL_VERSION, dumps, now_iso, read_jsonl
from por.suite_b.assistants import ask
from por.suite_s.harness import load_models

ITEMS = ROOT / "data" / "items_b.jsonl"
OUT = ROOT / "results" / "suite_b"
LOCK = threading.Lock()
PILOT = ["b1-a-bitwarden-premium-families", "b1-a-nordvpn-basic-period", "b1-b-asana-starter-period",
         "b1-b-calendly-teams-seats", "b1-b-slack-pro-period", "b1-a-spotify-premiumindividual-premiumfamily"]
PILOT_SINGLE = ["b2-gong", "b2-decagon", "b2-ctl-freshdeskgrowth", "b2-ctl-crowdstrikefalconfalcongo", "b3-03", "b3-06"]


def select(items, which):
    if which == "all":
        return items
    if which == "pilot":
        return [i for i in items if i.get("pair_id") in PILOT or i["id"] in PILOT_SINGLE]
    ids = set(which.split(","))
    return [i for i in items if i["id"] in ids or i.get("pair_id") in ids]


def done_keys():
    return {(r["model"], r["item_id"], r["run"]) for r in read_jsonl(OUT / "responses.jsonl")}


def one(item, m, run):
    raw_path = OUT / "raw" / m["name"] / f"run{run}" / f"{item['id']}.json"
    try:
        rec, raw = ask(m, item["prompt"])
        err = None
    except Exception as e:  # keep going; the failure is recorded and graded as a failed item
        rec, raw, err = {"answer": "", "citations": [], "n_searches": 0, "sources_consulted": []}, None, \
                        f"{type(e).__name__}: {str(e)[:500]}"
    raw_path.parent.mkdir(parents=True, exist_ok=True)
    raw_path.write_text(dumps(raw, indent=1) if raw is not None else "null")
    row = {"suite": "B", "item_id": item["id"], "pair_id": item.get("pair_id"), "twin": item.get("twin"),
           "model": m["name"], "model_id": m["id"], "provider": m["provider"], "run": run,
           "run_date": dt.date.today().isoformat(), "timestamp": now_iso(), "tool_version": TOOL_VERSION,
           "web_search_tool": {"openai": "responses:web_search", "anthropic": "web_search_20250305",
                               "gemini": "google_search"}[m["provider"]],
           "error": err, "raw_path": str(raw_path.relative_to(ROOT)), **rec}
    with LOCK:
        with (OUT / "responses.jsonl").open("a") as f:
            f.write(dumps(row) + "\n")
    return item["id"], m["name"], run, err


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--models", default="")
    ap.add_argument("--items", default="all")
    ap.add_argument("--runs", type=int, default=0)
    ap.add_argument("--workers", type=int, default=8)
    a = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    items = select(read_jsonl(ITEMS), a.items)
    models = load_models([x for x in a.models.split(",") if x] or None)
    done = done_keys()
    jobs = [(i, m, r) for m in models for r in range(1, (a.runs or m["trials"]) + 1) for i in items
            if (m["name"], i["id"], r) not in done]
    print(f"{len(jobs)} calls ({len(items)} items x {[m['name'] for m in models]}); {len(done)} already saved")
    with cf.ThreadPoolExecutor(a.workers) as ex:
        for f in cf.as_completed([ex.submit(one, *j) for j in jobs]):
            iid, mn, r, err = f.result()
            print(f"  {mn:18s} run{r} {iid}: {'ERROR ' + err[:160] if err else 'ok'}")


if __name__ == "__main__":
    main()
