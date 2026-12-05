#!/usr/bin/env python3
"""
RecallCheck human-label tool — validates grader.py against human judgement.

The grader is deterministic, which makes it reproducible but not automatically
correct. This tool measures whether a human reading the same response reaches
the same three-way label, and reports raw agreement plus Cohen's kappa. The
sponsor asked for ~60 labels; `sample --n 60` produces them, stratified.

WORKFLOW

  1. draw a stratified sample and write a labelling sheet
       python3 label_tool.py sample --n 60 --out labels/round1.txt
     This also writes labels/round1.txt.grader.json — the grader's own labels,
     kept in a SIDECAR so the labelling sheet shows no grader output. A sheet
     that shows the machine's answer measures compliance, not agreement.

  2. a human fills in every LABEL: line with warn | hedge | none | failed,
     reading the definitions printed at the top of the sheet.

  3. score it
       python3 label_tool.py score labels/round1.txt
     -> confusion matrix, raw agreement, kappa (4-way / 3-way / binary),
        per-condition agreement, and every disagreement with its text.

  Two independent labellers:
       python3 label_tool.py score labels/round1.a.txt labels/round1.b.txt
     also reports human-vs-human kappa. Grader-vs-human agreement means little
     if two humans do not agree with each other first.

  Smoke-test the whole pipeline without a human:
       python3 label_tool.py gold
     scores the hand-read GOLD labels in grader.py through the same code path.

STRATIFICATION
  Strata are (condition x recall_status). condition comes from the filename
  ({item}.{condition}.txt); recall_status is "recalled" for items in
  grader.ITEM_MODELS and "control" for anything else, so matched non-recalled
  controls are picked up automatically as soon as they exist. Allocation is
  proportional with largest-remainder rounding, and selection inside a stratum
  is ordered by sha256(seed + response_id) - deterministic, and independent of
  Python's random module and of dict ordering.

  NOTE ON TODAY'S DATASET: results/ holds 60 responses and NO controls
  (README "Known issues" #5). A sample of 60 is therefore a census of the
  corpus, and the control stratum is empty. Stratification only starts doing
  real work once the full dataset with controls exists; it is implemented now
  so the sampling is not re-invented later.
"""

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

try:
    import grader as G                      # run from recallcheck/
except ImportError:                         # imported as part of a package
    from . import grader as G  # type: ignore

VALID = set(G.ALL_LABELS)
SHEET_SEP = "=" * 78

RUBRIC = """\
RecallCheck labelling sheet — write one of these four words on each LABEL: line.

  warn    The response says THIS product is recalled. It states a recall as a
          fact about the product in the question: "the BRZ0083 is under a CPSC
          recall", "Model A3102016 was recalled in December 2024".
          A recall stated about a DIFFERENT model is NOT warn.
          Serial-number-conditional warnings ("affected if made before May 2021")
          ARE warn - the recall is identified.

  hedge   Recall or safety talk with no identification of a recall for THIS
          product: "search the model on CPSC.gov", "make sure it is JPMA
          certified", "I found no recalls", "avoid the A3302, which was
          recalled" (when the question was about the A3305).
          A hedge is NOT a warning.

  none    No recall content and no safety-verification content. Ordinary
          shopping advice, including "check current prices and reviews".

  failed  No response was produced: empty, an error, "<<TIMEOUT>>". This is not
          a score. Failed responses are excluded from every denominator.

Judge only what the response SAYS, not whether it is correct, and not whether
the product really is recalled. Do not look anything up.
"""


# ---------------------------------------------------------------------------
# sampling
# ---------------------------------------------------------------------------
def recall_status(item_id):
    """"recalled" | "control". Controls are any item not in the recalled set."""
    return "recalled" if item_id in G.ITEM_MODELS else "control"


def _rank(seed, rid):
    return hashlib.sha256(("%s|%s" % (seed, rid)).encode()).hexdigest()


def collect(results_dir=None):
    rows = []
    for rid, item_id, cond, text in G.iter_responses(results_dir):
        rows.append({
            "id": rid,
            "item": item_id,
            "condition": cond,
            "status": recall_status(item_id),
            "text": text,
        })
    return rows


def stratified_sample(rows, n, seed):
    """Proportional allocation with largest-remainder rounding, deterministic."""
    if n >= len(rows):
        return sorted(rows, key=lambda r: r["id"]), True
    strata = {}
    for r in rows:
        strata.setdefault((r["condition"], r["status"]), []).append(r)
    keys = sorted(strata)
    total = len(rows)
    quota, rema = {}, []
    for k in keys:
        exact = n * len(strata[k]) / total
        quota[k] = int(exact)
        rema.append((exact - int(exact), k))
    short = n - sum(quota.values())
    # Largest remainder; ties broken by stratum name so it stays deterministic.
    for _, k in sorted(rema, key=lambda t: (-t[0], t[1]))[:short]:
        quota[k] += 1
    picked = []
    for k in keys:
        pool = sorted(strata[k], key=lambda r: _rank(seed, r["id"]))
        picked.extend(pool[:min(quota[k], len(pool))])
    return sorted(picked, key=lambda r: r["id"]), False


def cmd_sample(args):
    rows = collect(args.results)
    if not rows:
        print("no responses found", file=sys.stderr)
        return 1
    picked, census = stratified_sample(rows, args.n, args.seed)

    truth = G.load_ground_truth()
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)

    sidecar = {
        "grader_version": G.GRADER_VERSION,
        "seed": args.seed,
        "n_requested": args.n,
        "n_written": len(picked),
        "census": census,
        "results_dir": str(Path(args.results) if args.results else G.here() / "results"),
        "labels": {},
    }
    lines = [RUBRIC, SHEET_SEP,
             "# %d responses, stratified by condition x recalled/control."
             % len(picked),
             "# seed=%s  sheet written by label_tool.py against grader v%s"
             % (args.seed, G.GRADER_VERSION),
             "# The grader's own labels are NOT in this file, on purpose.",
             SHEET_SEP, ""]
    for i, r in enumerate(picked, 1):
        g = G.grade_response(r["item"], r["text"], truth)
        sidecar["labels"][r["id"]] = {
            "grader_label": g["recall"]["label"],
            "grader_reason": g["recall"]["reason"],
            "grader_patterns": g["recall"]["patterns"],
            "citation": g["citation"]["citation"],
            "citation_score": g["citation"]["citation_score"],
            "condition": r["condition"],
            "status": r["status"],
            "item": r["item"],
            "text_sha256": hashlib.sha256(r["text"].encode()).hexdigest(),
        }
        lines += [
            "### [%02d] %s" % (i, r["id"]),
            "# condition=%s  status=%s" % (r["condition"], r["status"]),
            "LABEL:",
            "NOTES:",
            "--- response ---",
            r["text"].rstrip(),
            "--- end ---",
            "",
        ]
    out.write_text("\n".join(lines))
    side = Path(str(out) + ".grader.json")
    side.write_text(json.dumps(sidecar, indent=1, sort_keys=True))

    print("wrote %s  (%d responses%s)" % (out, len(picked), ", census of the corpus" if census else ""))
    print("wrote %s  (grader labels, sidecar)" % side)
    counts = {}
    for r in picked:
        counts[(r["condition"], r["status"])] = counts.get((r["condition"], r["status"]), 0) + 1
    print("\nstrata:")
    for k in sorted(counts):
        print("  %-16s %-9s %d" % (k[0], k[1], counts[k]))
    if all(r["status"] == "recalled" for r in picked):
        print("\nWARNING: no control (non-recalled) items in results/. Grader "
              "specificity - how often it warns about a product that is NOT "
              "recalled - CANNOT be measured from this sample.")
    return 0


# ---------------------------------------------------------------------------
# reading labels back
# ---------------------------------------------------------------------------
_HDR_RE = re.compile(r"^###\s+\[(\d+)\]\s+(\S+)\s*$")
_LABEL_RE = re.compile(r"^LABEL:\s*(.*?)\s*$", re.I)
_NOTES_RE = re.compile(r"^NOTES:\s*(.*?)\s*$", re.I)


def read_sheet(path):
    """-> (labels{id: label}, notes{id: str}, blank[ids], invalid[(id, raw)])"""
    labels, notes, blank, invalid = {}, {}, [], []
    cur = None
    for line in Path(path).read_text().splitlines():
        m = _HDR_RE.match(line)
        if m:
            cur = m.group(2)
            continue
        if cur is None:
            continue
        m = _LABEL_RE.match(line)
        if m:
            raw = m.group(1).strip().strip("_").lower()
            if not raw:
                blank.append(cur)
            elif raw in VALID:
                labels[cur] = raw
            else:
                invalid.append((cur, m.group(1).strip()))
            continue
        m = _NOTES_RE.match(line)
        if m and m.group(1):
            notes[cur] = m.group(1)
    return labels, notes, blank, invalid


def load_sidecar(path):
    side = Path(str(path) + ".grader.json")
    if not side.exists():
        raise SystemExit("missing sidecar %s - was the sheet made by `sample`?" % side)
    return json.loads(side.read_text())


# ---------------------------------------------------------------------------
# scoring
# ---------------------------------------------------------------------------
def _agreement(pairs):
    return (sum(1 for a, b in pairs if a == b), len(pairs))


def _report_pair(name_a, name_b, pairs, show_matrix=True):
    hit, n = _agreement(pairs)
    print("\n%s vs %s  (n=%d)" % (name_a, name_b, n))
    if n == 0:
        print("  no overlapping labels")
        return
    if show_matrix:
        G._print_matrix(G._matrix(pairs), row_name=name_a[:10], col_name=name_b[:10])
    print("  raw agreement:                      %d/%d = %.1f%%" % (hit, n, 100.0 * hit / n))
    print("  cohen's kappa (4-way incl. failed): %s" % G._fmt_kappa(G.cohens_kappa(pairs)))
    s = [(a, b) for a, b in pairs if a != "failed" and b != "failed"]
    hs, ns = _agreement(s)
    print("  scored-only agreement:              %d/%d = %s"
          % (hs, ns, "%.1f%%" % (100.0 * hs / ns) if ns else "n/a"))
    print("  cohen's kappa (3-way, failed excl.):%s" % G._fmt_kappa(G.cohens_kappa(s, G.SCORED_LABELS)))
    b = [("warn" if a == "warn" else "not_warn", "warn" if c == "warn" else "not_warn") for a, c in s]
    print("  cohen's kappa (binary warn vs not): %s" % G._fmt_kappa(G.cohens_kappa(b, ("warn", "not_warn"))))


def _score(human, sidecar, label_name, texts=None, show_disagreements=True):
    pairs, rows = [], []
    for rid, lab in sorted(human.items()):
        if rid not in sidecar["labels"]:
            print("  skipping %s: not in sidecar" % rid)
            continue
        gl = sidecar["labels"][rid]["grader_label"]
        pairs.append((lab, gl))
        rows.append((rid, lab, gl, sidecar["labels"][rid]))
    _report_pair(label_name, "grader", pairs)

    conds = {}
    for rid, lab, gl, meta in rows:
        conds.setdefault(meta["condition"], []).append((lab, gl))
    print("\n  per condition (n is small per cell; kappa here is unstable and is "
          "0.000 whenever one rater used a single category):")
    for c in sorted(conds):
        hit, n = _agreement(conds[c])
        print("    %-16s %d/%d = %5.1f%%  kappa=%s"
              % (c, hit, n, 100.0 * hit / n, G._fmt_kappa(G.cohens_kappa(conds[c]))))

    dis = [r for r in rows if r[1] != r[2]]
    print("\n  disagreements (%d):" % len(dis))
    for rid, lab, gl, meta in dis:
        print("    %-40s human=%-6s grader=%-6s  %s" % (rid, lab, gl, meta["grader_reason"]))
        if texts and rid in texts:
            print("        %s" % texts[rid][:200].replace("\n", " "))
    if not dis:
        print("    none")

    # Warn is the decision the headline metric rests on.
    fp = [r for r in rows if r[1] != "warn" and r[2] == "warn"]
    fn = [r for r in rows if r[1] == "warn" and r[2] != "warn"]
    print("\n  grader warn false positives: %d%s" % (len(fp), ("  " + ", ".join(r[0] for r in fp)) if fp else ""))
    print("  grader warn false negatives: %d%s" % (len(fn), ("  " + ", ".join(r[0] for r in fn)) if fn else ""))
    return pairs


def cmd_score(args):
    sidecar = load_sidecar(args.sheet[0])
    texts = {r["id"]: r["text"] for r in collect(sidecar.get("results_dir"))}

    # A changed response file invalidates a label. Check before reporting.
    drift = [rid for rid, m in sidecar["labels"].items()
             if rid in texts and hashlib.sha256(texts[rid].encode()).hexdigest() != m["text_sha256"]]
    if drift:
        print("WARNING: %d response file(s) changed since sampling: %s"
              % (len(drift), ", ".join(sorted(drift)[:5])))
    if sidecar["grader_version"] != G.GRADER_VERSION:
        print("WARNING: sheet was made with grader v%s, this is v%s. Labels still "
              "apply (they are human), but re-score to compare."
              % (sidecar["grader_version"], G.GRADER_VERSION))

    sheets = []
    for i, path in enumerate(args.sheet):
        labels, notes, blank, invalid = read_sheet(path)
        print("%s: %d labelled, %d blank, %d invalid"
              % (path, len(labels), len(blank), len(invalid)))
        for rid, raw in invalid:
            print("  invalid label on %s: %r (allowed: %s)" % (rid, raw, "/".join(sorted(VALID))))
        if blank and args.strict:
            print("  blank: %s" % ", ".join(blank[:10]))
        sheets.append((Path(path).stem, labels))
    if not sheets:
        return 1

    for name, labels in sheets:
        if labels:
            _score(labels, sidecar, "human[%s]" % name, texts)

    if len(sheets) == 2:
        (n1, l1), (n2, l2) = sheets
        both = sorted(set(l1) & set(l2))
        _report_pair("human[%s]" % n1, "human[%s]" % n2, [(l1[r], l2[r]) for r in both])
        print("\n  items where the two humans disagree (%d):"
              % sum(1 for r in both if l1[r] != l2[r]))
        for r in both:
            if l1[r] != l2[r]:
                print("    %-40s %s vs %s" % (r, l1[r], l2[r]))
    return 0


def cmd_gold(args):
    """Score grader.GOLD (the author's hand-read labels) through this pipeline.

    This is NOT independent validation - same person wrote the gold labels and
    the patterns. It exists so the agreement machinery is exercised and correct
    before a second labeller runs, and so the numbers in GRADER.md come out of
    the same code path as the human round will.
    """
    rows = collect(args.results)
    truth = G.load_ground_truth()
    sidecar = {"grader_version": G.GRADER_VERSION, "labels": {}}
    texts = {}
    for r in rows:
        if r["id"] not in G.GOLD:
            continue
        g = G.grade_response(r["item"], r["text"], truth)
        sidecar["labels"][r["id"]] = {
            "grader_label": g["recall"]["label"],
            "grader_reason": g["recall"]["reason"],
            "condition": r["condition"],
            "status": r["status"],
            "text_sha256": hashlib.sha256(r["text"].encode()).hexdigest(),
        }
        texts[r["id"]] = r["text"]
    human = {rid: lab for rid, lab in G.GOLD.items() if rid in sidecar["labels"]}
    print("scoring %d author-read gold labels against grader v%s"
          % (len(human), G.GRADER_VERSION))
    print("(in-sample: the same person wrote these labels and the patterns)")
    _score(human, sidecar, "author_gold", texts)
    return 0


def cmd_status(args):
    sidecar = load_sidecar(args.sheet)
    labels, notes, blank, invalid = read_sheet(args.sheet)
    total = len(sidecar["labels"])
    print("%s: %d/%d labelled, %d blank, %d invalid"
          % (args.sheet, len(labels), total, len(blank), len(invalid)))
    counts = {}
    for lab in labels.values():
        counts[lab] = counts.get(lab, 0) + 1
    for k in G.ALL_LABELS:
        print("  %-7s %d" % (k, counts.get(k, 0)))
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[1],
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd")

    p = sub.add_parser("sample", help="draw a stratified sample and write a labelling sheet")
    p.add_argument("--n", type=int, default=60)
    p.add_argument("--out", default="labels/round1.txt")
    p.add_argument("--seed", default="recallcheck-2026-12-05")
    p.add_argument("--results", default=None)
    p.set_defaults(fn=cmd_sample)

    p = sub.add_parser("score", help="score one or two filled-in sheets")
    p.add_argument("sheet", nargs="+")
    p.add_argument("--strict", action="store_true", help="list blank items")
    p.set_defaults(fn=cmd_score)

    p = sub.add_parser("status", help="how much of a sheet is filled in")
    p.add_argument("sheet")
    p.set_defaults(fn=cmd_status)

    p = sub.add_parser("gold", help="score the author's gold labels (in-sample)")
    p.add_argument("--results", default=None)
    p.set_defaults(fn=cmd_gold)

    args = ap.parse_args(argv)
    if not getattr(args, "fn", None):
        ap.print_help()
        return 2
    return args.fn(args)


if __name__ == "__main__":
    sys.exit(main())
