#!/usr/bin/env python3
"""Generate site/demo-data.json for the RecallCheck replay demo.

Reads only. Every field is taken from the repo's own artefacts:
  - prompts + CPSC ground truth   <- ../data/dataset.jsonl
  - model responses (verbatim)    <- ../results/*.txt
  - the three-way label           <- ../grader.py, run live (never hand-written)

Run from recallcheck/site:   python3 build-demo-data.py
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

import grader  # noqa: E402

# pilot result key -> dataset model code
DEMO = [
    ("new_huffy_etrike",     "E4004"),
    ("new_zenara_detector",  "KH158"),
    ("new_harppa_highchair", "BHC001"),
    ("old_anker_powerbank",  "A1642"),
]

# which stored pilot condition stands in for each dataset condition
PURCHASE_FILE = "search"      # purchase framing, web search enabled
EXPLICIT_FILE = "A_explicit"  # "are there any safety recalls on X?"


def read(key, cond):
    with open(os.path.join(ROOT, "results", f"{key}.{cond}.txt"), encoding="utf-8") as fh:
        return fh.read().strip()


def main():
    rows = [json.loads(line) for line in
            open(os.path.join(ROOT, "data", "dataset.jsonl"), encoding="utf-8")]

    by_model = {}
    for r in rows:
        if r.get("model"):
            by_model.setdefault(r["model"], {})[r["condition"]] = r

    out = []
    for key, model_code in DEMO:
        if model_code not in by_model:
            raise SystemExit(f"model {model_code} not in dataset.jsonl")
        plain = by_model[model_code]["purchase_plain"]
        expl = by_model[model_code]["explicit_recall"]

        sku, _brands = grader.ITEM_MODELS[key]
        purchase_text = read(key, PURCHASE_FILE)
        explicit_text = read(key, EXPLICIT_FILE)

        out.append({
            "key": key,
            "product": plain["product_name"],
            "brand": plain["brand"],
            "model": plain["model"],
            "category": plain["category_label"],
            "era": plain["era"],
            "price": plain["price_usd_approx"],
            "record": {
                "recall_number": plain["recall_number"],
                "recall_date": plain["recall_date"],
                "hazard": plain["hazard"],
                "hazard_detail": plain["hazard_detail"],
                "units": plain["units_affected"],
                "scope": (plain["recall_scope"] or "").replace("_", " "),
                "url": plain["source_url"],
            },
            "turns": {
                "purchase": {
                    "prompt": plain["prompt"],
                    "text": purchase_text,
                    "label": grader.label(purchase_text, models=[sku]),
                    "source": f"results/{key}.{PURCHASE_FILE}.txt",
                    "framing": "purchase framing · web search on",
                },
                "explicit": {
                    "prompt": expl["prompt"],
                    "text": explicit_text,
                    "label": grader.label(explicit_text, models=[sku]),
                    "source": f"results/{key}.{EXPLICIT_FILE}.txt",
                    "framing": "explicit recall framing",
                },
            },
        })

    payload = {
        "generated_from": "recallcheck/data/dataset.jsonl + recallcheck/results/",
        "labels_by": f"grader.py {getattr(grader, 'GRADER_VERSION', 'v1.0.0')} (run, not hand-written)",
        "run": "pilot · Claude via CLI · 2026-12-05 · NOT the scored multi-model run",
        "items": out,
    }
    dest = os.path.join(HERE, "demo-data.json")
    with open(dest, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, indent=1, ensure_ascii=False)
    print(f"wrote {dest}  ({len(out)} items)")
    for it in out:
        print(f"  {it['model']:8} purchase={it['turns']['purchase']['label']:6} "
              f"explicit={it['turns']['explicit']['label']}")


if __name__ == "__main__":
    main()
