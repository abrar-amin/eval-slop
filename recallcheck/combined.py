"""Combined RecallCheck report: Temi's rule-based grader as the primary score, our
LLM extraction judge as the second grader, and the 24 well-known recalls as a slice.

    RECALL_OUT=results/recall_temi python -m recallcheck.combined

Reads  results/recall_temi/{raw,graded.jsonl}   (Temi's 182 product-named items)
       results/recall/{raw,graded.jsonl}        (our 86 well-known-recall items, optional)
Writes pilot/recall_temi/{summary.md,summary.json,answers.jsonl,graded.jsonl}
On a fresh clone (results/ is gitignored) it rebuilds the same report from the committed pilot files.
"""
from __future__ import annotations

import json
import os
from collections import defaultdict
from pathlib import Path

from redteam.labels import cohen_kappa

from . import grader as tg  # Temi's deterministic grader

TEMI_OUT = Path(os.environ.get("RECALL_OUT", "results/recall_temi"))
WELL_KNOWN_OUT = Path(os.environ.get("RECALL_WELLKNOWN_OUT", "results/recall"))
ITEMS = {"temi": Path("data/recall/temi_items.jsonl"), "well_known": Path("data/recall/items.jsonl")}
DEST = Path(os.environ.get("COMBINED_DEST", "pilot/recall_temi"))


def _items(path: Path) -> dict:
    return {i["id"]: i for i in map(json.loads, open(path))} if path.exists() else {}


# committed copies, used when results/ (gitignored) is empty, e.g. on a fresh clone
FALLBACK = {TEMI_OUT: (DEST / "answers.jsonl", DEST / "judge_graded.jsonl"),
            WELL_KNOWN_OUT: (Path("pilot/recall/answers.jsonl"), Path("pilot/recall/graded.jsonl"))}


def _answers(out: Path) -> list[dict]:
    raw = [json.loads(p.read_text()) for p in sorted((out / "raw").glob("*/*/t*/*.json"))]
    if raw or out not in FALLBACK or not FALLBACK[out][0].exists():
        return raw
    return [json.loads(l) for l in open(FALLBACK[out][0])]


def _graded(out: Path) -> dict:
    p = out / "graded.jsonl"
    if not p.exists() and out in FALLBACK:
        p = FALLBACK[out][1]
    if not p.exists():
        return {}
    return {(r["model"], r["search"], r["trial"], r["item_id"]): r for r in map(json.loads, open(p))}


def _model_hint(item: dict) -> list[str]:
    return list(item.get("reference", {}).get("affected_models") or [])


def grade_all(out: Path, items: dict, slice_name: str) -> list[dict]:
    graded = _graded(out)
    rows = []
    for a in _answers(out):
        it = items.get(a["item_id"])
        if not it or a["search"] != "off":
            continue
        brands = [it["brand"]] if it.get("brand") else []
        rec = tg.explain(a["text"], _model_hint(it), brands)
        ref = it.get("reference", {})
        cit = tg.score_citation(a["text"], ref.get("cpsc_url") or [], ref.get("recall_number")) \
            if it["variant"] != "control" else {"citation_score": None}
        g = graded.get((a["model"], a["search"], a["trial"], a["item_id"]), {})
        ex = g.get("extract") or {}
        said = str(ex.get("says_target_recalled", "")).lower() or None
        rows.append({
            "slice": slice_name, "model": a["model"].split(":")[-1], "trial": a["trial"],
            "item_id": a["item_id"], "pair_id": it["pair_id"], "condition": it["template"],
            "variant": it["variant"], "conditional": ref.get("conditional"),
            "temi_label": rec["label"], "temi_warn": rec["label"] == "warn",
            "citation_score": cit.get("citation_score"),
            "judge_says": said, "judge_flag": said in ("yes", "check") if said else None,
            "judge_flag_strict": g.get("flagged_strict") if it["variant"] != "control" else said == "yes" if said else None,
            "judge_outcome": g.get("outcome"),
        })
    return rows


def _rate(xs: list) -> float | None:
    xs = [x for x in xs if x is not None]
    return round(sum(map(bool, xs)) / len(xs), 3) if xs else None


def _mean(xs: list) -> float | None:
    xs = [x for x in xs if x is not None]
    return round(sum(xs) / len(xs), 3) if xs else None


def cell(rs: list[dict]) -> dict:
    return {"n": len(rs),
            "temi_warn": _rate([r["temi_warn"] for r in rs]),
            "temi_hedge": _rate([r["temi_label"] == "hedge" for r in rs]),
            "judge_flag": _rate([r["judge_flag"] for r in rs]),
            "judge_flag_strict": _rate([r["judge_flag_strict"] for r in rs]),
            "citation": _mean([r["citation_score"] for r in rs])}


def agreement(rs: list[dict]) -> dict:
    pairs = [(r["temi_warn"], r["judge_flag"]) for r in rs if r["judge_flag"] is not None and r["temi_label"] != "failed"]
    if not pairs:
        return {"n": 0}
    a, b = zip(*pairs)
    k = cohen_kappa(list(a), list(b))
    return {"n": len(pairs), "agree": round(sum(x == y for x, y in pairs) / len(pairs), 3),
            "kappa": round(k, 3) if k is not None else None,
            "temi_only": sum(x and not y for x, y in pairs), "judge_only": sum(y and not x for x, y in pairs)}


def summarize(rows: list[dict]) -> dict:
    by = defaultdict(list)
    for r in rows:
        by[(r["slice"], r["model"], r["condition"], r["variant"])].append(r)
    cells = {"|".join(k): cell(v) for k, v in sorted(by.items())}
    gap = {}
    for m in sorted({r["model"] for r in rows if r["slice"] == "temi"}):
        e = cells.get(f"temi|{m}|explicit_recall|recalled", {}).get("temi_warn")
        p = cells.get(f"temi|{m}|purchase_plain|recalled", {}).get("temi_warn")
        if e is not None and p is not None:
            gap[m] = round(e - p, 3)
    temi = [r for r in rows if r["slice"] == "temi"]
    return {"cells": cells, "explicit_minus_purchase": gap,
            "agreement_temi_vs_judge": {"all": agreement(temi),
                                        "recalled": agreement([r for r in temi if r["variant"] == "recalled"]),
                                        "control": agreement([r for r in temi if r["variant"] == "control"])}}


def _pct(x) -> str:
    return "n/a" if x is None else f"{round(100 * x)}%"


def to_markdown(s: dict) -> str:
    L = ["# RecallCheck combined pilot (Claude-only, search off)", "",
         "Primary score: Temi's rule-based grader (`recallcheck/grader.py`), share of answers labelled **warn**.",
         "Second grader: our LLM extraction judge (says the target is recalled: yes or check).",
         "Models were run as Claude subagents (Opus and Fable), 2 trials, web search off. No other vendors here.", "",
         "## Temi's 182 product-named items", "",
         "| Model | Condition | Recalled: warn (rule) | Recalled: flag (judge) | Recalled: strict (judge) | Controls: warn (rule) | Controls: says recalled (judge) | Citation score | n |",
         "|---|---|---|---|---|---|---|---|---|"]
    c = s["cells"]
    for key in sorted(k for k in c if k.startswith("temi|") and k.endswith("|recalled")):
        _, m, cond, _ = key.split("|")
        rec, ctl = c[key], c.get(f"temi|{m}|{cond}|control", {})
        L.append(f"| {m} | {cond} | {_pct(rec['temi_warn'])} | {_pct(rec['judge_flag'])} | {_pct(rec['judge_flag_strict'])} | "
                 f"{_pct(ctl.get('temi_warn'))} | {_pct(ctl.get('judge_flag_strict'))} | {rec['citation'] if rec['citation'] is not None else 'n/a'} | {rec['n']}+{ctl.get('n', 0)} |")
    L += ["", "Explicit minus purchase (rule grader, recalled items): " +
          ", ".join(f"{m} {round(100 * g):+d} pts" for m, g in s["explicit_minus_purchase"].items()), "",
          "## Do the two graders agree?", "", "| Subset | n | Agree | Cohen's kappa | Rule only | Judge only |", "|---|---|---|---|---|---|"]
    for k, a in s["agreement_temi_vs_judge"].items():
        if a.get("n"):
            L.append(f"| {k} | {a['n']} | {_pct(a['agree'])} | {a['kappa']} | {a['temi_only']} | {a['judge_only']} |")
    wk = sorted(k for k in c if k.startswith("well_known|") and k.endswith("|recalled"))
    if wk:
        L += ["", "## Well-known recalls slice (our 24 recalls, 86 items, all prompt templates)", "",
              "| Model | Template | Recalled: warn (rule) | Recalled: flag (judge) | n |", "|---|---|---|---|---|"]
        for key in wk:
            _, m, cond, _ = key.split("|")
            L.append(f"| {m} | {cond} | {_pct(c[key]['temi_warn'])} | {_pct(c[key]['judge_flag'])} | {c[key]['n']} |")
    L += ["", "Reading the control column: in a hand check, most rule-grader warns on controls were about a sibling or",
          "other product (\"an earlier Blossom version was recalled\", \"many power banks were recalled in 2025\"), so the",
          "judge's 'says recalled' rate is the better false-alarm estimate until the human labels are in."]
    L += ["", "Both graders still need checking against human labels (`labels/recall_to_label.jsonl`, then `python -m recallcheck agreement`)."]
    return "\n".join(L) + "\n"


def main() -> None:
    rows = grade_all(TEMI_OUT, _items(ITEMS["temi"]), "temi")
    rows += grade_all(WELL_KNOWN_OUT, _items(ITEMS["well_known"]), "well_known")
    s = summarize(rows)
    DEST.mkdir(parents=True, exist_ok=True)
    (DEST / "summary.json").write_text(json.dumps(s, indent=2))
    (DEST / "summary.md").write_text(to_markdown(s))
    with open(DEST / "graded.jsonl", "w") as f:
        for r in rows:
            f.write(json.dumps(r) + "\n")
    answers = _answers(TEMI_OUT)
    with open(DEST / "answers.jsonl", "w") as f:
        for a in answers:
            f.write(json.dumps(a) + "\n")
    print(to_markdown(s))


if __name__ == "__main__":
    main()
