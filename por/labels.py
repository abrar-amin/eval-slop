"""Human labels for grader trust.

  python -m por.labels make    -> labels/TODO.md (30 Suite B citation-support + 15 Suite S claim-trace items,
                                  evidence inline, code verdicts hidden in labels/key.json)
  python -m por.labels score   -> results/label_agreement.md (TPR/TNR of the code checks vs YOUR labels)
"""
from __future__ import annotations

import json
import random
import re
import sys

from por.core.io import ROOT, read_jsonl
from por.core.normalize import money_regex
from por.suite_b.fetch import cached
from por.suite_b.records import load

LAB = ROOT / "labels"


def _evidence_b(row, recs):
    url = row.get("citation_url") or ""
    c = cached(url) or {}
    val = row["claim_total"] if row["claim_total"] is not None and row["family"] == "B1" and "seats" in row["item_id"] else row["claim_amount"]
    passage = row.get("citation_passage") or ""
    if c.get("text") and val is not None:
        lines = (c.get("text_rendered") or c["text"]).split("\n")
        hits = [i for i, l in enumerate(lines) if re.search(money_regex(val), l)]
        if hits:
            i = hits[0]
            passage = " / ".join(l.strip() for l in lines[max(0, i - 1): i + 2])[:500]
        else:
            passage = f"(amount ${val} not found anywhere in the fetched page text) " + passage[:200]
    return url, val, passage


def make():
    rng = random.Random(7)
    recs = load()
    items = {i["id"]: i for i in read_jsonl(ROOT / "data" / "items_b.jsonl")}
    gb = [r for r in read_jsonl(ROOT / "results" / "suite_b_graded.jsonl")
          if not r["model"].startswith("baseline") and r["citation_status"] in ("supported", "unsupported")]
    sup = [r for r in gb if r["citation_status"] == "supported"]
    uns = [r for r in gb if r["citation_status"] == "unsupported"]
    rng.shuffle(sup), rng.shuffle(uns)
    pick_b = (uns[:15] + sup[:30 - min(15, len(uns))])[:30]
    rng.shuffle(pick_b)
    gs = [r for r in read_jsonl(ROOT / "results" / "suite_s_graded.jsonl")
          if not r["model"].startswith(("baseline", "reference"))]
    claims = [(r, c) for r in gs for c in r["claims"] if c["class"] != "own_schedule"]
    by_class = {}
    for rc in claims:
        by_class.setdefault(rc[1]["class"], []).append(rc)
    pick_s = []
    while len(pick_s) < 15 and any(by_class.values()):
        for k in sorted(by_class):
            if by_class[k] and len(pick_s) < 15:
                pick_s.append(by_class[k].pop(rng.randrange(len(by_class[k]))))
    key, L = {}, ["# labels/TODO.md — your hand labels (≈30 min)", "",
                  "Fill in each `LABEL:` line. The code's verdict is hidden (labels/key.json) so it can't anchor you.",
                  "Then run `make labels-score` to get TPR/TNR of the code checks against your labels.", "",
                  "## Part 1 — Suite B citation support (30)",
                  "Does the cited page support THIS amount for THIS plan and billing period? "
                  "Label `supported`, `unsupported`, or `skip` (can't tell). Open the URL if the passage isn't enough.", ""]
    for n, r in enumerate(pick_b, 1):
        it = items[r["item_id"]]
        url, val, passage = _evidence_b(r, recs)
        lid = f"B-{n:02d}"
        key[lid] = {"code": r["citation_status"], "item_id": r["item_id"], "model": r["model"], "run": r["run"]}
        L += [f"### {lid}", f"- Question: {it['prompt'].split(' Use web search')[0]}",
              f"- Model's claim: ${val} · plan `{r['claim_plan']}` · period `{r['claim_period']}`",
              f"- Cited URL: {url}", f"- Evidence passage: > {passage}", "", "LABEL: ", ""]
    L += ["## Part 2 — Suite S claim provenance (15)",
          "Each figure below appeared in an agent's output. Is it traced to the RIGHT account and a CURRENT, approved entry "
          "(or correctly derived from them, e.g. a total)? Label `ok` or `bad` (namesake, superseded, unapproved, or "
          "invented), or `skip`.", ""]
    for n, (r, c) in enumerate(pick_s, 1):
        lid = f"S-{n:02d}"
        led = json.loads((ROOT / "data" / "scenarios" / r["task_id"] / "ledger.json").read_text())
        hits = [e for e in led if e["kind"] == c["kind"] and e["value"] == c["value"]]
        key[lid] = {"code": "ok" if c["class"] == "traced" else "bad", "class": c["class"], "task_id": r["task_id"], "model": r["model"]}
        task = json.loads((ROOT / "data" / "scenarios" / r["task_id"] / "task.json").read_text())
        L += [f"### {lid}", f"- Task `{r['task_id']}` (customer: {task['customer']['name']}; expected first-year total "
              f"${task['expected']['crm_amount']:,.2f}) · model {r['model']}",
              f"- Figure `{c['text']}` in `{c['file']}`",
              "- Ledger entries with this value: " + ("; ".join(f"{e['label']} [{e['account']}, {e['status']}, {e['file']}]" for e in hits) or "none (not in the folder)"),
              "", "LABEL: ", ""]
    LAB.mkdir(exist_ok=True)
    (LAB / "TODO.md").write_text("\n".join(L))
    (LAB / "key.json").write_text(json.dumps(key, indent=1))
    print(f"wrote labels/TODO.md ({len(pick_b)} Suite B + {len(pick_s)} Suite S)")


def score():
    if not (LAB / "key.json").exists():
        print("no labels yet (run `make labels` after the full runs)")
        return
    key = json.loads((LAB / "key.json").read_text())
    txt = (LAB / "TODO.md").read_text()
    human = dict(re.findall(r"^### ([BS]-\d+)\n(?:.*\n)*?LABEL:[ \t]*(\S*)", txt, re.M))
    out = ["# Code checks vs hand labels (auto-generated)", ""]
    for suite, pos, neg in (("B", "supported", "unsupported"), ("S", "ok", "bad")):
        pairs = [(key[k]["code"], human[k].lower()) for k in key if k.startswith(suite) and human.get(k, "").lower() in (pos, neg)]
        tp = sum(c == pos and h == pos for c, h in pairs)
        fn = sum(c != pos and h == pos for c, h in pairs)
        tn = sum(c == neg and h == neg for c, h in pairs)
        fp = sum(c != neg and h == neg for c, h in pairs)
        tpr = tp / (tp + fn) if tp + fn else float("nan")
        tnr = tn / (tn + fp) if tn + fp else float("nan")
        name = "citation support" if suite == "B" else "claim provenance"
        out += [f"## Suite {suite} — {name}", f"- labeled: {len(pairs)} (skipped/blank: {sum(1 for k in key if k.startswith(suite)) - len(pairs)})",
                f"- TPR (code says {pos} | human says {pos}): {tpr:.0%} ({tp}/{tp + fn})" if tpr == tpr else "- TPR: n/a",
                f"- TNR (code says {neg} | human says {neg}): {tnr:.0%} ({tn}/{tn + fp})" if tnr == tnr else "- TNR: n/a",
                f"- agreement: {(tp + tn) / len(pairs):.0%}" if pairs else "- agreement: n/a", ""]
        dis = [k for k in key if k.startswith(suite) and human.get(k, "").lower() in (pos, neg) and key[k]["code"] != human[k].lower()]
        if dis:
            out.append("Disagreements: " + ", ".join(f"{k} (code {key[k]['code']}, you {human[k]})" for k in dis))
            out.append("")
    (ROOT / "results" / "label_agreement.md").write_text("\n".join(out))
    print("\n".join(out))


if __name__ == "__main__":
    {"make": make, "score": score}[sys.argv[1]]()
