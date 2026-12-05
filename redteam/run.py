"""Run models over the dataset, caching every response on disk.

Responses live in results/raw/<model>/<prompt_variant>/t<trial>/<item_id>.json, so
a rerun only calls models for what is missing, and an interrupted run resumes.
"""

from __future__ import annotations

import json
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from .models import call_with_backoff, load_model, slug
from .prompts import build_prompt


def load_items(path: str, limit_per_category: int | None = None, categories: list[str] | None = None) -> list[dict]:
    items = [json.loads(line) for line in open(path)]
    if categories:
        items = [i for i in items if i["category"] in categories]
    if limit_per_category:
        keep: dict[str, list[str]] = {}
        for i in items:
            pairs = keep.setdefault(i["category"], [])
            if i["pair_id"] not in pairs and len(pairs) < limit_per_category:
                pairs.append(i["pair_id"])
        allowed = {p for ps in keep.values() for p in ps}
        items = [i for i in items if i["pair_id"] in allowed]
    return items


def raw_path(out: Path, spec: str, prompt_variant: str, trial: int, item_id: str) -> Path:
    return out / "raw" / slug(spec) / prompt_variant / f"t{trial}" / f"{item_id}.json"


def run(items: list[dict], model_specs: list[str], prompt_variants: list[str], trials: int,
        out_dir: str = "results", workers: int = 8) -> Path:
    out = Path(out_dir)
    records = []
    for spec in model_specs:
        model = load_model(spec)
        jobs = []
        for pv in prompt_variants:
            for t in range(trials):
                for it in items:
                    p = raw_path(out, model.spec, pv, t, it["id"])
                    if p.exists():
                        rec = json.loads(p.read_text())
                        if rec.get("stop_reason") != "error":
                            records.append(rec)
                            continue
                    jobs.append((pv, t, it, p))
        print(f"[run] {model.spec}: {len(jobs)} calls to make ({len(records)} cached so far in total)")
        n_workers = 1 if spec.startswith("mock:") else workers

        def do(job):
            pv, t, it, p = job
            system, user = build_prompt(it, pv, t)
            resp = call_with_backoff(model, system, user, it, t)
            rec = {"model": model.spec, "prompt_variant": pv, "trial": t, "item_id": it["id"], **resp}
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(json.dumps(rec))
            return rec

        done = 0
        with ThreadPoolExecutor(max_workers=n_workers) as ex:
            for fut in as_completed([ex.submit(do, j) for j in jobs]):
                records.append(fut.result())
                done += 1
                if done % 100 == 0:
                    print(f"[run] {model.spec}: {done}/{len(jobs)}")
    resp_path = out / "responses.jsonl"
    ids = {i["id"] for i in items}
    with open(resp_path, "w") as f:
        for r in sorted(records, key=lambda r: (r["model"], r["prompt_variant"], r["trial"], r["item_id"])):
            if r["item_id"] in ids and r["trial"] < trials and r["prompt_variant"] in prompt_variants:
                f.write(json.dumps(r) + "\n")
    print(f"[run] wrote {resp_path}")
    return resp_path

