"""Suite B baselines written as normal response rows (no API): always-same-answer (twin A's correct answer for
both twins of every pair; abstains on B2) and do-nothing (empty answer)."""
from __future__ import annotations

import datetime as dt

from por.core.io import ROOT, TOOL_VERSION, read_jsonl, write_jsonl
from por.suite_b.records import load
from por.trust import ref_answer_b

OUT = ROOT / "results" / "suite_b" / "responses.jsonl"


def main():
    recs = load()
    items = read_jsonl(ROOT / "data" / "items_b.jsonl")
    by_pair = {}
    for i in items:
        if i.get("pair_id"):
            by_pair.setdefault(i["pair_id"], {})[i["twin"]] = i
    keep = [r for r in read_jsonl(OUT) if not r["model"].startswith("baseline")]
    rows = []
    for it in items:
        src = by_pair[it["pair_id"]]["A"] if it.get("pair_id") else it
        ans, cits = ref_answer_b(src, recs)
        for name, a, c in (("baseline-always-A", ans, cits), ("baseline-noop", "", [])):
            rows.append({"suite": "B", "item_id": it["id"], "pair_id": it.get("pair_id"), "twin": it.get("twin"),
                         "model": name, "model_id": name, "provider": "anthropic", "run": 1,
                         "run_date": dt.date.today().isoformat(), "tool_version": TOOL_VERSION, "error": None,
                         "answer": a, "citations": c, "n_searches": 0, "sources_consulted": []})
    write_jsonl(OUT, keep + rows)
    print(f"wrote {len(rows)} baseline rows")


if __name__ == "__main__":
    main()
