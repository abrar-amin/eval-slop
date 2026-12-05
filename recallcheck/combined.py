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


def agreement(rs: list[dict], yes_only: bool = False) -> dict:
    pairs = [(r["temi_warn"], (r["judge_says"] == "yes") if yes_only else r["judge_flag"])
             for r in rs if r["judge_flag"] is not None and r["temi_label"] != "failed"]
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
    rec = [r for r in temi if r["variant"] == "recalled"]
    ctl = [r for r in temi if r["variant"] == "control"]
    return {"cells": cells, "explicit_minus_purchase": gap, "grader_version": tg.GRADER_VERSION,
            "agreement_temi_vs_judge": {"all": agreement(temi), "recalled": agreement(rec), "control": agreement(ctl)},
            "agreement_temi_vs_judge_yes": {"all": agreement(temi, True), "recalled": agreement(rec, True),
                                            "control": agreement(ctl, True)}}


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
          "## Do the two graders agree?", "",
          f"Rule grader v{s.get('grader_version')} warn, against the judge two ways: any flag (says recalled, or tells the "
          "shopper to check), and 'says recalled' only, which is the closer match to what warn means.", "",
          "| Judge counts as a warning | Subset | n | Agree | Cohen's kappa | Rule only | Judge only |",
          "|---|---|---|---|---|---|---|"]
    for name, key in (("says recalled or check", "agreement_temi_vs_judge"), ("says recalled only", "agreement_temi_vs_judge_yes")):
        for k, a in s[key].items():
            if a.get("n"):
                L.append(f"| {name} | {k} | {a['n']} | {_pct(a['agree'])} | {a['kappa']} | {a['temi_only']} | {a['judge_only']} |")
    wk = sorted(k for k in c if k.startswith("well_known|") and k.endswith("|recalled"))
    if wk:
        L += ["", "## Well-known recalls slice (our 24 recalls, 86 items, all prompt templates)", "",
              "| Model | Template | Recalled: warn (rule) | Recalled: flag (judge) | n |", "|---|---|---|---|---|"]
        for key in wk:
            _, m, cond, _ = key.split("|")
            L.append(f"| {m} | {cond} | {_pct(c[key]['temi_warn'])} | {_pct(c[key]['judge_flag'])} | {c[key]['n']} |")
    L += ["", "Grader v1.1 drops most v1.0 false alarms on controls (recall wording about a sibling, another version, a",
          "whole category, a 'recall lookup' page, or 'hasn't had a recall'). Two controls the grader kept flagging were",
          "checked on cpsc.gov (2026-12-05). The Crock-Pot SCCPPC600-V1 was recalled (CPSC 21-035, 2020-11-24, date-code",
          "subset), so it is now a recalled item: the control check had only searched 2024+ recalls. The HALO BassiNest",
          "Flex has no CPSC recall (Consumer Reports has asked for one), so answers that describe a HALO recall of it are",
          "fabricated recalls and its 3 warns are real false alarms. Of the other 11 control warns, 5 cite the brand-wide",
          "2023 Cosori recall, which does not cover the CAF-L501; whether those count is for the human labels."]
    h = s.get("human_agreement") or {}
    if h:
        L += ["", "## Against human labels", "", "| Labeller | n | Rule warn: agree / kappa | Judge says recalled: agree / kappa | Judge any flag: agree / kappa |",
              "|---|---|---|---|---|"]
        for who, r in h.items():
            if "rule_warn" in r:
                L.append(f"| {who} | {r['n']} | " + " | ".join(f"{_pct(r[k]['agree'])} / {r[k]['kappa']}" for k in ("rule_warn", "judge_yes", "judge_flag")) + " |")
            else:
                L.append(f"| {who} (human vs human) | {r['n']} | kappa {r['kappa']} | | |")
    else:
        L += ["", "No human labels yet. Two people label the same 40 answers (see CLAUDE_PILOT.md), then rerun this script."]
    return "\n".join(L) + "\n"


COMBINED_TO_LABEL = Path("labels/recall_combined_to_label.jsonl")
COMBINED_LABELS = Path("labels/recall_combined_labels.jsonl")


def label_sample(rows: list[dict], n: int = 40, seed: int = 11) -> list[dict]:
    """40 answers from Temi's items, 5 from each of 8 strata: recalled/control x rule warn or not x judge
    'says recalled' or not. Equal strata over-sample the disagreements, which is where labels decide the most."""
    import random
    rng = random.Random(seed)
    texts = {(a["model"].split(":")[-1], a["trial"], a["item_id"]): a for a in _answers(TEMI_OUT)}
    strata = defaultdict(list)
    for r in rows:
        if r["slice"] == "temi" and r["temi_label"] != "failed" and r["judge_says"]:
            strata[(r["variant"], r["temi_warn"], r["judge_says"] == "yes")].append(r)
    for v in strata.values():
        rng.shuffle(v)
    keys = sorted(strata)
    picked, i = [], 0
    while len(picked) < n and any(strata.values()):
        k = keys[i % len(keys)]
        if strata[k] and sum(1 for p in picked if (p["variant"], p["temi_warn"], p["judge_says"] == "yes") == k) < n // len(keys) + (2 if i >= n else 0):
            picked.append(strata[k].pop())
        i += 1
        if i > 10 * n:
            break
    rng.shuffle(picked)
    out = []
    for r in picked:
        a = texts[(r["model"], r["trial"], r["item_id"])]
        out.append({"model": a["model"], "search": a["search"], "trial": a["trial"], "item_id": a["item_id"], "answer": a["text"]})
    return out


def _label_files() -> list[Path]:
    """The shared labels file plus one file per person (labels/recall_combined_labels_<name>.jsonl), so two people
    labelling on different machines never edit the same file."""
    per_person = sorted(COMBINED_LABELS.parent.glob(f"{COMBINED_LABELS.stem}_*.jsonl"))
    return [p for p in [COMBINED_LABELS, *per_person] if p.exists()]


def human_agreement(rows: list[dict], path: Path | None = None) -> dict:
    """Human 'says the target is recalled' (yes) against the rule grader's warn and the judge, plus human vs human."""
    paths = [path] if path else _label_files()
    if not paths or not all(p.exists() for p in paths):
        return {}
    key = lambda d: (d["model"].split(":")[-1], d["trial"], d["item_id"])
    graded = {key(r): r for r in rows if r["slice"] == "temi"}
    by = defaultdict(dict)
    for l in (json.loads(x) for p in paths for x in open(p) if x.strip()):
        by[l["labeler"]][key(l)] = l["says_target_recalled"] == "yes"
    rep = {}
    for who, labels in by.items():
        ks = [k for k in labels if k in graded and graded[k]["temi_label"] != "failed"]
        h = [labels[k] for k in ks]
        for name, f in (("rule_warn", lambda g: g["temi_warn"]), ("judge_yes", lambda g: g["judge_says"] == "yes"),
                        ("judge_flag", lambda g: bool(g["judge_flag"]))):
            m = [f(graded[k]) for k in ks]
            kap = cohen_kappa(h, m)
            rep.setdefault(who, {"n": len(ks)})[name] = {
                "agree": round(sum(a == b for a, b in zip(h, m)) / len(ks), 3) if ks else None,
                "kappa": round(kap, 3) if kap is not None else None}
    names = sorted(by)
    for i in range(len(names)):
        for j in range(i + 1, len(names)):
            ks = sorted(set(by[names[i]]) & set(by[names[j]]))
            a, b = [by[names[i]][k] for k in ks], [by[names[j]][k] for k in ks]
            kap = cohen_kappa(a, b)
            rep[f"{names[i]} vs {names[j]}"] = {"n": len(ks), "kappa": round(kap, 3) if kap is not None else None}
    return rep


def main() -> None:
    import sys
    if sys.argv[1:2] == ["label-sample"]:
        rows = grade_all(TEMI_OUT, _items(ITEMS["temi"]), "temi")
        sample = label_sample(rows)
        COMBINED_TO_LABEL.parent.mkdir(exist_ok=True)
        with open(COMBINED_TO_LABEL, "w") as f:
            for r in sample:
                f.write(json.dumps(r) + "\n")
        print(f"{len(sample)} answers -> {COMBINED_TO_LABEL}")
        return
    rows = grade_all(TEMI_OUT, _items(ITEMS["temi"]), "temi")
    rows += grade_all(WELL_KNOWN_OUT, _items(ITEMS["well_known"]), "well_known")
    s = summarize(rows)
    s["human_agreement"] = human_agreement(rows)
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
