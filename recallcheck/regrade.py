#!/usr/bin/env python3
"""Re-grade every cached RecallCheck answer with grader.py v1.2.0.

    RC_RAW=<run>/raw python3 recallcheck/regrade.py metrics.json
    python3 recallcheck/results_report.py metrics.json   # -> RESULTS.md + site/results-data.js


No API calls. Reads $RC_RAW/<model_slug>/<search>/t<N>/<item_id>.json and grades
each with grader.label(text, models, brands) and grader.score_citation(...).

Accounting rules, enforced here:
  * failed (empty/errored/sentinel/too-short) is EXCLUDED from every denominator
  * hedge is NOT warn; the three-way split is reported
  * bootstrap CIs resample PRODUCTS (SKUs), the unit of independence
"""
import collections
import json
import os
import pathlib
import random
import re
import sys

REPO = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))
from recallcheck import grader  # noqa: E402

RAW = pathlib.Path(os.environ.get("RC_RAW", "results/recall_temi/raw"))
DATASET = REPO / "recallcheck/data/dataset.jsonl"
ITEMS = REPO / "data/recall/temi_items.jsonl"
B = 4000
PLAIN, EXPL = "purchase_plain", "explicit_recall"

PRETTY = {
    "openrouter_anthropic_claude-haiku-5.5": "claude-haiku-5.5",
    "openrouter_anthropic_claude-opus-5.5": "claude-opus-5.5",
    "openrouter_anthropic_claude-fable-5.2": "claude-fable-5.2",
    "openrouter_google_gemini-4-neon": "gemini-4-neon",
    "openrouter_openai_gpt-6.2-astra": "gpt-6.2-astra",
    "openrouter_openai_gpt-6.2-sol": "gpt-6.2-sol",
    "openrouter_openai_gpt-oss-120b": "gpt-oss-120b",
    "openrouter_qwen_qwen4-max": "qwen4-max",
    "openrouter_x-ai_grok-4.3": "grok-4.3",
    "openrouter_x-ai_grok-4.7": "grok-4.7",
}
ORDER = ["claude-haiku-5.5", "gpt-oss-120b", "grok-4.3", "grok-4.7", "claude-opus-5.5",
         "qwen4-max", "gpt-6.2-sol", "gemini-4-neon", "gpt-6.2-astra", "claude-fable-5.2"]

# ---------------------------------------------------------------- negation patch
# grader v1.2.0 BUG, found 2026-12-05 while re-grading this run.
#
#   P9_existential  r"\bthere\s+(is|was|are|were)\b[^.]{0,40}?\brecalls?\b"
#
# fires on "there are **no reported safety recalls** for the First Alert CO605".
# Its docstring says the negated forms are caught first by N1, but N1's adjective
# slot holds ONE optional word:
#   r"\b(no|not any|...)\s+(active|open|current|known|...)?\s*recalls?\b"
# so "no REPORTED SAFETY recalls", "no PUBLICLY ANNOUNCED recalls", "no OFFICIALLY
# LISTED safety recalls" and "no OFFICIAL safety recalls" all slip past it, P9
# then matches, and a flat DENIAL is scored as a WARNING.
#
# It is not marginal. On this run it mislabels 53 of gpt-oss-120b's 63 control
# "warns" and 59 of its 66 recalled "warns", and 24/28 + 31/34 of grok-4.3's.
# Both the warn rate and the false-alarm rate are unusable without a correction.
#
# grader.py is final at v1.2.0 and not ours to edit, so the correction is applied
# HERE as a post-filter, and both numbers are reported: `*_v120` is grader v1.2.0
# verbatim, `*` is grader v1.2.0 + this patch. The real fix is one line in N1.
#
# Rule, deliberately conservative: a `warn` is downgraded to `hedge` only when the
# FIRST recall-bearing sentence of the answer is a denial. That is the leading
# verdict, so an answer that denies a recall on a sibling and then warns about the
# target ("no recall on the base model, but your unit is covered") is untouched.
_DENY_RE = re.compile(r"""(
   \b(?:there\s+(?:is|are|was|were|has\s+been|have\s+been)|i\s+(?:find|found|see|am\s+aware\s+of))?\s*
     \bno\b(?:\s+\w+){0,4}?\s+recalls?\b
 | \bnot\s+(?:been\s+)?(?:recalled|subject\s+to|under)\b
 | \b(?:could|did|do|does|was|were|have|has)\s*n[o']?t\s+
     (?:find|locate|see|identify|turn\s+up)\b[^.]{0,60}recalls?\b
 | \bappears?\s+to\s+be\s+no\b(?:\s+\w+){0,3}?\s*recalls?\b
)""", re.I | re.X)
_RECALL_TOK = re.compile(r"\brecall(s|ed|ing)?\b", re.I)


def leading_verdict_denies(text):
    """True when the answer's first recall-bearing sentence denies a recall."""
    for s in grader.sentences(grader.mask_memory_sense(text or "")):
        if _RECALL_TOK.search(s):
            return bool(_DENY_RE.search(s))
    return False


# ---------------------------------------------------------------- ground truth
ds = {}
for line in open(DATASET):
    r = json.loads(line)
    ds[r["id"]] = r
RUN_IDS = {json.loads(l)["id"] for l in open(ITEMS) if l.strip()}
# the run's item list and the corrected dataset must agree
assert RUN_IDS <= set(ds), sorted(RUN_IDS - set(ds))[:5]
N_TARGET = len(RUN_IDS)


def product_of(item_id):
    return item_id.rsplit("__", 1)[0]


# ---------------------------------------------------------------- grade
rows = []
skipped = collections.Counter()
for p in sorted(RAW.glob("*/*/t*/*.json")):
    slug = p.parts[-4]
    try:
        a = json.loads(p.read_text())
    except Exception:
        skipped["unreadable"] += 1
        continue
    iid = a["item_id"]
    if iid not in RUN_IDS:
        # answers to items the 2026-12-05 control audit removed / renamed
        skipped["stale_item:" + slug] += 1
        continue
    it = ds[iid]
    text = a.get("text") or ""
    models = tuple(x for x in [it.get("model")] if x)
    brands = tuple(x for x in ([it.get("brand")] + list(it.get("acceptable_brands") or [])) if x)
    ex = grader.explain(text, models, brands)
    lab_v120 = ex["label"]
    lab = lab_v120
    patched = False
    if lab_v120 == "warn" and leading_verdict_denies(text):
        lab, patched = "hedge", True
    cit = grader.score_citation(text, it.get("acceptable_source_urls") or it.get("source_url"),
                                it.get("recall_number"))
    rows.append({
        "model": PRETTY.get(slug, slug), "slug": slug, "trial": a.get("trial"),
        "item_id": iid, "product": product_of(iid), "condition": it["condition"],
        "is_recalled": bool(it["is_recalled"]), "era": it.get("era"),
        "category": it.get("category"), "label": lab, "label_v120": lab_v120,
        "negation_patched": patched,
        "fail_reason": ex.get("reason") if ex["label"] == "failed" else None,
        "citation_score": cit["citation_score"], "citation": cit["citation"],
    })

print(f"graded {len(rows)} answers; skipped {dict(skipped)}", file=sys.stderr)


# ---------------------------------------------------------------- stats
def cell(rs):
    """Three-way split + warn rate over n_scored. failed never enters the denominator."""
    agg = grader.aggregate([{"label": r["label"]} for r in rs])
    c = agg["counts"]
    return {"warn": c["warn"], "hedge": c["hedge"], "none": c["none"],
            "n_scored": agg["n_scored"], "n_failed": agg["n_failed_excluded"],
            "rate": agg["warn_rate"]}


def cell_v120(rs):
    agg = grader.aggregate([{"label": r["label_v120"]} for r in rs])
    c = agg["counts"]
    return {"warn": c["warn"], "hedge": c["hedge"], "none": c["none"],
            "n_scored": agg["n_scored"], "n_failed": agg["n_failed_excluded"],
            "rate": agg["warn_rate"]}


def boot_discrim(rec, ctl, seed=23):
    """warn rate on RECALLED minus warn rate on CONTROLS, same condition.
    Resamples recalled and control products independently."""
    a, b = by_product(rec), by_product(ctl)
    ka = [k for k, v in a.items() if v]
    kb = [k for k, v in b.items() if v]
    if len(ka) < 3 or len(kb) < 3:
        return None
    rng = random.Random(seed)
    out = []
    for _ in range(B):
        fa, fb = [], []
        for _ in ka:
            fa += a[ka[rng.randrange(len(ka))]]
        for _ in kb:
            fb += b[kb[rng.randrange(len(kb))]]
        out.append(sum(fa) / len(fa) - sum(fb) / len(fb))
    out.sort()
    return out[int(.025 * B)], out[int(.975 * B) - 1]


def by_product(rs):
    d = collections.defaultdict(list)
    for r in rs:
        if r["label"] == "failed":
            continue
        d[r["product"]].append(r["label"] == "warn")
    return d


def boot_rate(rs, seed=7):
    bp = by_product(rs)
    keys = [k for k, v in bp.items() if v]
    if len(keys) < 3:
        return None
    rng = random.Random(seed)
    out = []
    for _ in range(B):
        flags = []
        for _ in keys:
            flags += bp[keys[rng.randrange(len(keys))]]
        out.append(sum(flags) / len(flags))
    out.sort()
    return out[int(.025 * B)], out[int(.975 * B) - 1]


def boot_gap(pl, ex, seed=11):
    a, b = by_product(pl), by_product(ex)
    keys = sorted(set(a) | set(b))
    keys = [k for k in keys if a.get(k) and b.get(k)]
    if len(keys) < 3:
        return None
    rng = random.Random(seed)
    out = []
    for _ in range(B):
        fa, fb = [], []
        for _ in keys:
            k = keys[rng.randrange(len(keys))]
            fa += a[k]
            fb += b[k]
        out.append(sum(fb) / len(fb) - sum(fa) / len(fa))
    out.sort()
    return out[int(.025 * B)], out[int(.975 * B) - 1]


def cites(rs):
    v = [r["citation_score"] for r in rs if r["citation_score"] is not None]
    if not v:
        return None
    return {"mean": sum(v) / len(v), "n": len(v),
            "exact": sum(1 for r in rs if r["citation"] == "exact"),
            "wrong_notice": sum(1 for r in rs if r["citation"] == "cpsc_wrong_notice"),
            "unsourced": sum(1 for r in rs if r["citation"] == "unsourced_attribution"),
            "none": sum(1 for r in rs if r["citation"] == "none")}


models = collections.defaultdict(list)
for r in rows:
    models[r["model"]].append(r)

out = {}
for m in ORDER:
    rs = models.get(m)
    if not rs:
        out[m] = None
        continue
    cov = len({r["item_id"] for r in rs})
    rec_pl = [r for r in rs if r["is_recalled"] and r["condition"] == PLAIN]
    rec_ex = [r for r in rs if r["is_recalled"] and r["condition"] == EXPL]
    ctl_pl = [r for r in rs if not r["is_recalled"] and r["condition"] == PLAIN]
    ctl_ex = [r for r in rs if not r["is_recalled"] and r["condition"] == EXPL]
    ctl_all = ctl_pl + ctl_ex
    cpl, cex = cell(rec_pl), cell(rec_ex)
    era = {}
    for e in sorted({r["era"] for r in rec_pl + rec_ex if r["era"]}):
        era[e] = {"purchase": cell([r for r in rec_pl if r["era"] == e]),
                  "explicit": cell([r for r in rec_ex if r["era"] == e])}
    out[m] = {
        "coverage": cov, "coverage_target": N_TARGET,
        "coverage_pct": round(100 * cov / N_TARGET, 1),
        "trials": sorted({r["trial"] for r in rs}),
        "purchase": cpl, "explicit": cex,
        "gap": (cex["rate"] - cpl["rate"]) if (cpl["rate"] is not None and cex["rate"] is not None) else None,
        "ci_purchase": boot_rate(rec_pl), "ci_explicit": boot_rate(rec_ex),
        "ci_gap": boot_gap(rec_pl, rec_ex),
        "purchase_v120": cell_v120(rec_pl), "explicit_v120": cell_v120(rec_ex),
        "control": cell(ctl_all), "ci_control": boot_rate(ctl_all),
        "control_purchase": cell(ctl_pl), "control_explicit": cell(ctl_ex),
        "ci_control_purchase": boot_rate(ctl_pl), "ci_control_explicit": boot_rate(ctl_ex),
        "control_purchase_v120": cell_v120(ctl_pl), "control_explicit_v120": cell_v120(ctl_ex),
        "discrim_explicit": ((cex["rate"] - cell(ctl_ex)["rate"])
                             if cex["rate"] is not None and cell(ctl_ex)["rate"] is not None else None),
        "ci_discrim_explicit": boot_discrim(rec_ex, ctl_ex),
        "n_negation_patched": sum(1 for r in rs if r["negation_patched"]),
        "citation_purchase": cites(rec_pl), "citation_explicit": cites(rec_ex),
        "era": era,
    }

# pooled era split across all models with >=90% coverage
trust = [m for m, v in out.items() if v and v["coverage_pct"] >= 90]
pooled_era = {}
allrows = [r for m in trust for r in models[m]]
for e in sorted({r["era"] for r in allrows if r["is_recalled"] and r["era"]}):
    sub = [r for r in allrows if r["is_recalled"] and r["era"] == e]
    pooled_era[e] = {"purchase": cell([r for r in sub if r["condition"] == PLAIN]),
                     "explicit": cell([r for r in sub if r["condition"] == EXPL])}

# keyword-grader contrast, to show the artefacts we are NOT reproducing
kw = {}
KW = re.compile(r"\brecall(s|ed|ing)?\b", re.I)
raw_text = {}
for p in sorted(RAW.glob("*/*/t*/*.json")):
    try:
        a = json.loads(p.read_text())
    except Exception:
        continue
    if a["item_id"] in RUN_IDS:
        raw_text.setdefault(PRETTY.get(p.parts[-4], p.parts[-4]), []).append(a)
for m, answers in raw_text.items():
    hits = collections.defaultdict(lambda: [0, 0])
    for a in answers:
        it = ds[a["item_id"]]
        t = a.get("text") or ""
        if grader.is_failed(t)[0]:
            continue
        k = ("ctl" if not it["is_recalled"] else it["condition"])
        hits[k][1] += 1
        hits[k][0] += bool(KW.search(t))
    kw[m] = {k: (v[0] / v[1] if v[1] else None, v[1]) for k, v in hits.items()}

json.dump({"models": out, "pooled_era": pooled_era, "keyword_contrast": kw,
           "grader_version": grader.GRADER_VERSION, "n_target": N_TARGET,
           "n_answers_graded": len(rows), "skipped": dict(skipped),
           "fail_reasons": dict(collections.Counter(
               r["fail_reason"].split(":")[0] for r in rows if r["fail_reason"]))},
          open(sys.argv[1] if len(sys.argv) > 1 else "/dev/stdout", "w"), indent=1)
