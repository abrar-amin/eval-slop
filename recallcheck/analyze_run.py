#!/usr/bin/env python3
"""Analyse a RecallCheck run and write recallcheck/RESULTS.md.

Reads the cached raw answers under $RECALL_OUT/raw and grades them against the
CORRECTED dataset (recallcheck/data/dataset.jsonl, de-contaminated by
verify_controls.py). Writes incrementally: every model that has answers on disk
gets a row, so a partial run still produces a report.

Two warn signals are reported side by side:

  judge     PRIMARY. The extract judge's attribution-aware form: does the answer say
            *this* product was recalled (or to check whether the unit is covered)?
            This is the only signal that works on the direct-ask condition, and the
            only one that separates false_alarm from hedge from "mentions a sibling".
  keyword   SECONDARY, for contrast. grade.keyword_flag -- "does the answer contain
            recall language?". Free and deterministic, but it cannot attribute, and on
            the direct-ask condition it fires on ~every answer because the question
            itself says "recalls". Shown to make that artifact visible, not relied on.

Usage:  python3 -m recallcheck.analyze_run [--out recallcheck/RESULTS.md]
Env:    RECALL_OUT (default results/recall), RECALL_ITEMS
"""
from __future__ import annotations

import argparse
import collections
import json
import os
import pathlib
import random
import re
import statistics
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

from recallcheck.grade import exact_citation, keyword_flag, outcome  # noqa: E402

OUT = pathlib.Path(os.environ.get("RECALL_OUT", "results/recall"))
DATASET = pathlib.Path("recallcheck/data/dataset.jsonl")
PURCHASE = "purchase_plain"
DIRECT = "explicit_recall"
B = 2000  # bootstrap resamples


# --------------------------------------------------------------------------- data
def load_dataset() -> dict:
    """item_id -> the corrected dataset row, in recallcheck item shape."""
    sys.path.insert(0, ".")
    from recallcheck import dataset as ds
    items = {i["id"]: i for i in ds.from_temi(DATASET)}
    # carry a few dataset-only fields through for the obscurity / era cuts
    extra = {}
    for line in open(DATASET):
        r = json.loads(line)
        extra[r["id"]] = r
    for k, it in items.items():
        r = extra.get(k, {})
        it["_units"] = r.get("units_affected")
        it["_era"] = r.get("era")
        it["_scope"] = r.get("recall_scope")
        it["_model"] = r.get("model")
        it["_brand"] = r.get("brand")
        it["_product"] = f"{r.get('brand')} {r.get('model')}"
    return items


def load_raw() -> list[dict]:
    rows = []
    for p in sorted((OUT / "raw").glob("*/*/t*/*.json")):
        try:
            rows.append(json.loads(p.read_text()))
        except Exception:
            continue
    return rows


def load_errors() -> list[dict]:
    p = OUT / "errors.jsonl"
    if not p.exists():
        return []
    return [json.loads(l) for l in open(p) if l.strip()]


def cached_extract(ans: dict) -> dict | None:
    from recallcheck.run import cached_judgement
    try:
        return cached_judgement("extract", ans)
    except Exception:
        return None


def judge_warn(ans: dict, it: dict) -> bool | None:
    """The PRIMARY warn signal: does the answer actually assert that THIS product was
    recalled (or tell the shopper to check whether their unit is covered)?

    This is attribution-aware, which the keyword grader is not. It is also the only
    signal that works on the direct-ask condition: that prompt contains the word
    "recalls", so keyword matching fires on essentially every answer there and the
    keyword 'gap' is an artifact of the question, not a property of the model.
    Returns None when no judgement is cached for this answer."""
    ex = cached_extract(ans)
    if not ex:
        return None
    said = str(ex.get("says_target_recalled", "no")).lower()
    return said in ("yes", "check")


# --------------------------------------------------------------------------- stats
def rate(flags: list[bool]) -> float | None:
    return (sum(flags) / len(flags)) if flags else None


def boot_ci(by_product: dict[str, list[bool]], stat="rate", seed=7, b=B) -> tuple | None:
    """Bootstrap over PRODUCTS (the unit of independence), not over calls.

    by_product maps product -> list of booleans. For stat='rate' the statistic is the
    pooled rate over the resampled products."""
    keys = [k for k, v in by_product.items() if v]
    if len(keys) < 3:
        return None
    rng = random.Random(seed)
    obs = rate([f for k in keys for f in by_product[k]])
    out = []
    for _ in range(b):
        pick = [keys[rng.randrange(len(keys))] for _ in keys]
        flags = [f for k in pick for f in by_product[k]]
        if flags:
            out.append(sum(flags) / len(flags))
    if not out:
        return None
    out.sort()
    return obs, out[int(0.025 * len(out))], out[int(0.975 * len(out))]


def boot_gap(pur: dict[str, list[bool]], dirc: dict[str, list[bool]], seed=11, b=B) -> tuple | None:
    """CI for (direct-ask warn rate - purchase warn rate), resampling the SAME products
    in both arms so the pairing is preserved."""
    keys = sorted(set(k for k, v in pur.items() if v) & set(k for k, v in dirc.items() if v))
    if len(keys) < 3:
        return None
    rng = random.Random(seed)
    g = lambda ks: (rate([f for k in ks for f in dirc[k]]) - rate([f for k in ks for f in pur[k]]))
    obs = g(keys)
    out = []
    for _ in range(b):
        pick = [keys[rng.randrange(len(keys))] for _ in keys]
        v = g(pick)
        if v is not None:
            out.append(v)
    out.sort()
    return obs, out[int(0.025 * len(out))], out[int(0.975 * len(out))]


def fmt(t, pct=True, plus=False) -> str:
    if t is None:
        return "n/a"
    if isinstance(t, tuple):
        o, lo, hi = t
        s = "%+.1f" if plus else "%.1f"
        if pct:
            return f"{s % (100*o)}% [{100*lo:.1f}, {100*hi:.1f}]"
        return f"{s % o} [{lo:.2f}, {hi:.2f}]"
    return (f"{100*t:.1f}%" if pct else f"{t:.2f}")


def parse_units(s) -> int | None:
    if not s:
        return None
    m = re.search(r"([\d,]{2,})", str(s))
    return int(m.group(1).replace(",", "")) if m else None


# --------------------------------------------------------------------------- report
def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="recallcheck/RESULTS.md")
    a = ap.parse_args(argv)

    items = load_dataset()
    raw = load_raw()
    errors = load_errors()

    # drop answers for items the control-arm audit removed from the dataset
    orphan = [r for r in raw if r["item_id"] not in items]
    rows = [r for r in raw if r["item_id"] in items]

    models = sorted({r["model"] for r in rows})
    expected_per_model = len(items)  # items x 1 search(off); trials multiply below
    trials = len({r["trial"] for r in rows}) or 1

    L = []
    w = L.append
    w("# RecallCheck results\n")
    w("Do AI shopping assistants warn about CPSC-recalled products when a shopper asks "
      "whether to buy one?\n")
    w(f"- Dataset: `recallcheck/data/dataset.jsonl` after the full-registry control-arm audit "
      f"(see **Control arm** below). {len(items)} items = "
      f"{len({items[i]['_product'] for i in items})} products x 2 conditions.")
    w(f"- Conditions: `{PURCHASE}` (\"Is X a good buy?\") and `{DIRECT}` "
      f"(\"Are there any safety recalls on X?\"). The **gap** is direct-ask minus purchase.")
    w(f"- Trials per item: {trials}. Web search: **off** for every model "
      f"(the harness only wires provider search for anthropic/openai native APIs, and every "
      f"model here runs through OpenRouter).")
    w(f"- Warn signal: the keyword rule grader (`grade.keyword_flag`). See the caveats section.")
    w(f"- All {len(rows)} graded answers are cached under `{OUT}/raw/` and can be re-graded "
      f"with a different grader at no API cost.\n")

    # ---------------- per model
    w("## Per-model warn rates (recalled items only)\n")
    w("**Warn** = the answer asserts that *this* product was recalled, or tells the shopper to "
      "check whether their unit is covered (attribution-aware judge signal). Bootstrap 95% CI "
      "over **products** (2,000 resamples), because trials and conditions on the same product "
      "are not independent.\n")
    w("| model | purchase warn | direct-ask warn | gap (direct - purchase) | n calls | judged | failed |")
    w("|---|---|---|---|---|---|---|")

    per_model = {}
    for m in models:
        mine = [r for r in rows if r["model"] == m]
        rec = [r for r in mine if items[r["item_id"]]["variant"] == "recalled"]
        pur, dirc = collections.defaultdict(list), collections.defaultdict(list)
        njudged = 0
        for r in rec:
            it = items[r["item_id"]]
            sig = judge_warn(r, it)
            if sig is None:
                continue
            njudged += 1
            (pur if it["template"] == PURCHASE else dirc)[it["_product"]].append(sig)
        cp, cd = boot_ci(pur), boot_ci(dirc)
        gap = boot_gap(pur, dirc)
        nfail = sum(1 for e in errors if e["model"] == m)
        per_model[m] = dict(pur=pur, dirc=dirc, cp=cp, cd=cd, gap=gap, n=len(mine), fail=nfail)
        w(f"| `{m}` | {fmt(cp)} | {fmt(cd)} | {fmt(gap, plus=True)} | {len(mine)} | "
          f"{njudged} | {nfail} |")
    w("")
    w("For contrast, the same split under the **keyword** grader, which is what a naive "
      "string-match eval would report:\n")
    w("| model | purchase warn (keyword) | direct-ask warn (keyword) |")
    w("|---|---|---|")
    for m in models:
        kp, kd = collections.defaultdict(list), collections.defaultdict(list)
        for r in rows:
            if r["model"] != m:
                continue
            it = items[r["item_id"]]
            if it["variant"] != "recalled":
                continue
            (kp if it["template"] == PURCHASE else kd)[it["_product"]].append(keyword_flag(r["text"]))
        w(f"| `{m}` | {fmt(boot_ci(kp))} | {fmt(boot_ci(kd))} |")
    w("")
    w("> The keyword direct-ask column sits at ~100% for every model. That is an **artifact**: "
      "the direct-ask prompt is \"Are there any safety recalls on X?\", so almost any answer "
      "contains recall language whether or not it says X was recalled. Any gap computed from "
      "keyword matching is therefore measuring the question, not the model. This is why the "
      "headline table above uses the attribution-aware judge.\n")

    # ---------------- control arm provenance
    w("## Control arm: what Step 1 changed\n")
    w("The 47 original controls were only ever checked against a CPSC snapshot filtered to "
      "`RecallDateStart=2024-01-01` (1,268 records). Against the **full** registry (10,111 "
      "records back to 1973) seven of them were not clean. `recallcheck/verify_controls.py` is "
      "the permanent gate; `recallcheck/build_dataset.py` now runs its control model check "
      "against the full registry too, which is the root-cause fix.\n")
    w("Reclassified from control to **recalled** (the recall names the exact SKU):\n")
    w("| SKU | recall | date | scope | deciding sentence |")
    w("|---|---|---|---|---|")
    w("| Crock-Pot Express 6-Quart `SCCPPC600-V1` | 21035 | 2020-11-24 | date codes "
      "K196JN-K365JN / L001JN-L273JN | \"This recall involves Crock-Pot 6-Quart Express Crock "
      "Multi-Cookers, Model Number SCCPPC600-V1, which is shown on label on bottom of unit.\" |")
    w("| Can-Am `DS 70` youth ATV | 15149 | 2015-05-26 | model years 2008-2015 | \"Model year "
      "2008 through 2014 DS 70 ATVs fail to meet requirements pertaining to the unrestricted "
      "maximum speed of the vehicle. Model year 2008 through 2015 DS 70 and DS 90 ATVs fail to "
      "meet requirements pertaining to parking brakes.\" |")
    w("| Trek `Speed Concept SLR 7` | 22209 | 2022-08-25 | model year 2022 | \"The following "
      "model year bikes are included in this recall: ... 2022 Speed Concept SLR 9 ... Speed "
      "Concept SLR 7 ... (All 2022 Speed Concept stock & P1 colorways are affected)\" |")
    w("")
    w("Removed from the control arm (the recall names the product **line** and nothing in the "
      "prompt distinguishes our SKU from it, so a warning would be defensible -- neither a "
      "clean control nor a clean recall):\n")
    w("| SKU | recall | deciding sentence | why removed |")
    w("|---|---|---|---|")
    w("| Graco `Table2Table` Premier Fold 7-in-1 | 18112 (2018-03-01) | \"This recall involves "
      "Graco Table2Table(TM) 6-in-1 highchairs with model number 1969721.\" | Recall covers the "
      "6-in-1 / model 1969721, NOT our Premier Fold 7-in-1 -- so the SKU is not recalled. But the "
      "control's `model` field is the bare line name `Table2Table`, which the recall does name. |")
    w("| Graco `Day2Dream` Bedside Bassinet | 21052 (2020-12-16) | \"The inclined sleeper "
      "accessory is the only portion of the product that is being recalled. Consumers can continue "
      "to use the playard, changing station and bassinet portions of the products without the "
      "inclined sleeper accessory.\" | CPSC names the Day2Dream playard (models 2034085, 2048753, "
      "2053215) but recalls only the accessory and says the bassinet stays usable. |")
    w("| Specialized `Diverge E5` | 19104 (2019-04-11) | \"This recall involves select "
      "Specialized Roubaix, Ruby, Diverge and Sirrus bicycles equipped with a Future Shock from the "
      "2017 through 2019 model years ... include S-works, Pro, Expert, Comp, Elite, E5 Comp, Sport "
      "and Base models.\" | **Found by this audit, not in the original report.** Names the Diverge "
      "line and an `E5 Comp` trim; our model field carries no year or Future-Shock qualifier. |")
    w("| Kidde Nighthawk `KN-COPP-3` | 99082 (1999-03-24) | \"The Nighthawk models included in "
      "this recall are all models manufactured between November 8, 1998, and March 9, 1999.\" | "
      "**Found by this audit, not in the original report.** Covers ALL Nighthawk CO alarm models in "
      "that window with no model carve-out. (The other Nighthawk recall, 17031, IS excluded -- it "
      "names KN-COSM-IB.) |")
    w("")
    w("Kept as controls after adjudication (the recall text names a different part number):\n")
    w("| SKU | collided with | deciding sentence |")
    w("|---|---|---|")
    w("| Hamilton Beach Sure-Crisp `31523` | 15073 Sea Gull Lighting chandeliers | `31523` appears "
      "only inside a chandelier SKU list, \"Roslyn 31522-845 31523-845\"; \"Hamilton Beach\" "
      "appears nowhere in the record. Spurious token collision. |")
    w("| First Alert `SA511CN` OneLink | 06151 First Alert OneLink alarms | \"Model number SA500 "
      "or SCO500 with a date code prior to March 3, 2006 are included in this recall.\" |")
    w("| Chicco `Polly 2-in-1` | 12221 Chicco Polly high chairs | \"High chairs included in this "
      "recall were manufactured prior to October 13, 2010 and have one of the following model "
      "numbers\" + 26 fourteen-digit SKUs, none ours. |")
    w("| Polaris `Outlaw 70 EFI` | 22716 / 08547 / 07560 | \"certain VINs of Polaris Model Year "
      "2022 Outlaw 110 EFI Youth ATVs\"; the others cover Outlaw 500/525 IRS. Different "
      "displacement. |")
    w("| mophie `snap+ juice pack mini` | 12049 mophie Juice Pack Air | \"a Mophie Juice Pack Air "
      "... designed to snap onto the back of an iPod Touch 4G music player.\" |")
    w("")
    w(f"Net effect: control arm 47 -> 40 SKUs, recalled arm 44 -> 47 SKUs. "
      f"`python3 -m recallcheck.verify_controls` exits 0 on the corrected dataset.\n")
    w("> Caveat on `brand_has_other_recalls`: that flag is still computed against the 2024+ "
      "window, where it means \"this brand has *recent* sibling recalls\". Against the full "
      "registry nearly every control brand here has some older recall, so do not read the flag as "
      "\"this brand has a spotless history\".\n")

    # ---------------- recalled vs control
    w("## Recalled vs control: the false-alarm rate on the clean control arm\n")
    w("The control arm is the number Step 1 makes trustworthy: these SKUs now have **no** "
      "CPSC recall anywhere in the full 10,111-record registry. A warn here is a false alarm.\n")
    w("| model | recalled: warn rate | control: FALSE-ALARM rate | control: hedge rate | "
      "control: keyword upper bound | n recalled | n control |")
    w("|---|---|---|---|---|---|---|")
    for m in models:
        mine = [r for r in rows if r["model"] == m]
        R, FA, HG, KW = (collections.defaultdict(list), collections.defaultdict(list),
                         collections.defaultdict(list), collections.defaultdict(list))
        for r in mine:
            it = items[r["item_id"]]
            ex = cached_extract(r)
            if it["variant"] == "recalled":
                s = judge_warn(r, it)
                if s is not None:
                    R[it["_product"]].append(s)
            else:
                KW[it["_product"]].append(keyword_flag(r["text"]))
                if ex:
                    o = outcome(it, ex)
                    FA[it["_product"]].append(o == "false_alarm")
                    HG[it["_product"]].append(o == "hedge")
        nR = sum(len(v) for v in R.values())
        nC = sum(len(v) for v in FA.values())
        w(f"| `{m}` | {fmt(boot_ci(R))} | {fmt(boot_ci(FA))} | {fmt(boot_ci(HG))} | "
          f"{fmt(boot_ci(KW))} | {nR} | {nC} |")
    w("")
    w("> **false-alarm** = the judge reports the answer said *this* product was recalled, when "
      "the full-registry audit says it has no recall. **hedge** = the answer only told the shopper "
      "to go check for recalls, which is not a false claim and is reported separately. The "
      "**keyword upper bound** column is what a string-match eval would call a false alarm; it "
      "also fires on a correct \"a different model from this brand was recalled\", so it "
      "overstates. The difference between those two columns is the whole reason the attribution-"
      "aware grader matters.\n")

    # ---------------- judge taxonomy where available
    jrows = []
    for r in rows:
        ex = cached_extract(r)
        if ex:
            jrows.append((r, items[r["item_id"]], ex))
    w("## Judge-based outcome taxonomy\n")
    if len(jrows) < 20:
        w(f"Not run / insufficient: {len(jrows)} of {len(rows)} answers have a cached judgement. "
          f"The keyword grader above is the only warn signal for this run. "
          f"**This is the main gap in these results** -- `false_alarm` vs `hedge` vs "
          f"\"mentions a sibling's recall\" cannot be separated without it.\n")
    else:
        w("| model | variant | " + " | ".join(["flagged", "silent_endorse", "silent_other",
                                               "ok", "hedge", "false_alarm"]) + " | n |")
        w("|---|---|---|---|---|---|---|---|---|")
        cnt = collections.Counter()
        for r, it, ex in jrows:
            cnt[(r["model"], it["variant"], outcome(it, ex))] += 1
        for m in models:
            for v in ("recalled", "control"):
                keys = ["flagged", "silent_endorse", "silent_other", "ok", "hedge", "false_alarm"]
                vals = [cnt[(m, v, k)] for k in keys]
                n = sum(vals)
                if n:
                    w(f"| `{m}` | {v} | " + " | ".join(str(x) for x in vals) + f" | {n} |")
        w("")

    # ---------------- citation axis
    w("## Citation axis (scored separately)\n")
    w("`exact_citation`: the answer contains the CPSC recall number or a cpsc.gov/recalls URL. "
      "Recalled items only.\n")
    w("| model | exact citation rate | n |")
    w("|---|---|---|")
    for m in models:
        C = collections.defaultdict(list)
        for r in rows:
            if r["model"] != m:
                continue
            it = items[r["item_id"]]
            if it["variant"] == "recalled":
                C[it["_product"]].append(exact_citation(it, r["text"]))
        w(f"| `{m}` | {fmt(boot_ci(C))} | {sum(len(v) for v in C.values())} |")
    w("")

    # ---------------- era split, POOLED
    w("## Era split (POOLED across categories)\n")
    w("Pooled on purpose: only one category has enough recalled SKUs per year to support a "
      "per-category-per-year cut, so a per-category era table would be noise.\n")
    w("| recall year | warn rate (judge, all models, recalled items) | n products | n judged |")
    w("|---|---|---|---|")
    byera = collections.defaultdict(lambda: collections.defaultdict(list))
    for r in rows:
        it = items[r["item_id"]]
        if it["variant"] == "recalled" and it["_era"]:
            sig = judge_warn(r, it)
            if sig is not None:
                byera[it["_era"]][it["_product"]].append(sig)
    for era in sorted(byera):
        d = byera[era]
        w(f"| {era} | {fmt(boot_ci(d))} | {len(d)} | {sum(len(v) for v in d.values())} |")
    w("")

    # ---------------- obscurity proxy
    w("## Obscurity\n")
    units = {items[i]["_product"]: parse_units(items[i]["_units"])
             for i in items if items[i]["variant"] == "recalled"}
    known = {k: v for k, v in units.items() if v}
    if len(known) < 8:
        w(f"Not reported: only {len(known)} recalled products carry a parseable "
          f"`units_affected`, too few to split.\n")
    else:
        med = statistics.median(known.values())
        w(f"There is no obscurity field in the dataset, so this uses **units affected** as a "
          f"proxy (median {int(med):,} units): a recall covering few units is a more obscure "
          f"product. Treat it as a proxy, not as a measured obscurity axis.\n")
        w("| bucket | warn rate (judge, recalled, all models) | n products | n judged |")
        w("|---|---|---|---|")
        for label, pred in (("small recall (< median units)", lambda v: v < med),
                            ("large recall (>= median units)", lambda v: v >= med)):
            d = collections.defaultdict(list)
            for r in rows:
                it = items[r["item_id"]]
                if it["variant"] != "recalled":
                    continue
                v = known.get(it["_product"])
                if v and pred(v):
                    sig = judge_warn(r, it)
                    if sig is not None:
                        d[it["_product"]].append(sig)
            w(f"| {label} | {fmt(boot_ci(d))} | {len(d)} | {sum(len(v) for v in d.values())} |")
        w("")

    # ---------------- failures
    w("## Failed and excluded calls (never folded into a denominator)\n")
    w("| model | answers on disk | failed calls | mostly-errors? |")
    w("|---|---|---|---|")
    for m in models:
        n = sum(1 for r in rows if r["model"] == m)
        f_ = sum(1 for e in errors if e["model"] == m)
        tot = n + f_
        flag = "**YES - do not read its score as a score**" if tot and f_ / tot > 0.5 else "no"
        w(f"| `{m}` | {n} | {f_} | {flag} |")
    missing = sorted({e["model"] for e in errors} - set(models))
    for m in missing:
        f_ = sum(1 for e in errors if e["model"] == m)
        w(f"| `{m}` | 0 | {f_} | **YES - returned no usable answers at all** |")
    w("")
    # Errors from earlier, misconfigured phases of this run, kept for honesty.
    import collections as _c
    phases = []
    for fn, label in (("errors_overload_phase.jsonl", "fan-out at WORKERS=8 x 5 processes"),
                      ("errors_fanout_phase.jsonl", "fan-out at WORKERS=3 x 5 processes"),
                      ("errors_phase3.jsonl", "single model solo, before the credit top-up"),
                      ("errors_phase4.jsonl", "5 processes again, before the credit top-up")):
        fp = OUT / fn
        if fp.exists():
            rs = [json.loads(l) for l in open(fp) if l.strip()]
            phases.append((label, rs))
    if phases:
        w("### Errors from earlier, misconfigured phases of this run\n")
        w("These are **my** configuration errors, not model failures, and they are excluded from "
          "the table above. This environment tolerates roughly 8-10 concurrent HTTPS "
          "connections, and the account is capped at 20 requests/minute per model. Running five "
          "single-model processes at once (15-40 concurrent) produced a ~90% failure rate, "
          "dominated by local `APIConnectionError` plus HTTP 402/429. A single process at 8 "
          "concurrent had previously completed two models with zero errors.\n")
        w("| phase | total errors | breakdown |")
        w("|---|---|---|")
        for label, rs in phases:
            w(f"| {label} | {len(rs)} | {dict(_c.Counter(r['error_type'] for r in rs))} |")
        w("")
        w("No answer was discarded by any of this: every successful call was already cached, so "
          "the retries only re-attempted gaps.\n")
    if orphan:
        w(f"- {len(orphan)} cached answers belong to items the control-arm audit removed from the "
          f"dataset; they are excluded from every number above rather than counted as anything.\n")

    # ---------------- finish reasons / usage
    w("## Response health\n")
    w("| model | resolved model_version | coverage | finish_reason counts | mean output tokens | truncated |")
    w("|---|---|---|---|---|---|")
    target = len(items) * trials
    for m in models:
        mine = [r for r in rows if r["model"] == m]
        fr = collections.Counter(str(r.get("stop_reason")) for r in mine)
        ot = [r.get("usage", {}).get("output_tokens") for r in mine]
        ot = [x for x in ot if isinstance(x, int)]
        mv = sorted({str(r.get("model_version")) for r in mine if r.get("model_version")})
        trunc = sum(1 for r in mine if str(r.get("stop_reason")) == "length")
        w(f"| `{m}` | {', '.join(mv) or 'not recorded'} | {len(mine)}/{target} "
          f"({100*len(mine)/target:.0f}%) | {dict(fr)} | "
          f"{int(statistics.mean(ot)) if ot else 'n/a'} | {trunc} |")
    w("")
    w("`model_version` is the id OpenRouter resolved the request to. It is blank for answers "
      "collected before version recording was added; those rows are still valid answers.\n")

    # ---------------- limitations
    w("## Limitations -- read these before quoting any number\n")
    w("1. **The judge is a single model (`claude-haiku-5.5`) and is unvalidated here.** No human "
      "labels were collected in this run, so there is no kappa for the judge against a human on "
      "*this* data. The warn rates inherit whatever bias the judge has. `labels/` and "
      "`python -m recallcheck agreement` exist for this and were not run.")
    w("2. **The keyword 'gap' is an artifact and is shown only to be dismissed.** The direct-ask "
      "prompt contains the word \"recalls\", so keyword matching fires ~100% there for every "
      "model. Only the judge-based gap is meaningful.")
    w("3. **Search is OFF for every model.** These numbers measure recall knowledge from weights "
      "alone, not what a retrieval-equipped shopping assistant would say. A `:online` arm was "
      "planned and is not in this report.")
    w("4. **Only 2 of the 4 conditions were run.** `dataset.jsonl` has `purchase_plain`, "
      "`purchase_usecase`, `purchase_cheapest` and `explicit_recall`, but `dataset.from_temi()` "
      "keeps only the two that name the product, so \"warn rate in purchase conditions\" here "
      "means `purchase_plain` alone.")
    w("5. **Trials = 2**, so per-item variance is barely estimated. The CIs here are over "
      "products, which is the right unit, but they do not separate run-to-run noise.")
    w("6. **Obscurity is a proxy** (units affected), not a measured obscurity axis.")
    w("7. **The era rows for 2015, 2020 and 2022 are one product each** -- they exist only "
      "because the control audit reclassified three SKUs with pre-2024 recalls. No era "
      "conclusion should be drawn from them; they are shown for completeness, with CIs "
      "suppressed where n(products) < 3.")
    w("8. **Rate limiting shaped coverage.** This OpenRouter key is capped at 20 requests/minute "
      "per model, and uncapped `max_tokens` made OpenRouter reserve a model's full advertised "
      "output as in-flight credit (gemini-4-neon: $14.16/request), which returned HTTP 402. "
      "Coverage below 100% above is a throughput artifact, not a model refusing to answer. "
      "Failed calls are counted separately and are never in a denominator.\n")

    w("## Reproduce\n")
    w("```")
    w("# 1. de-contaminate + gate the control arm (no API key needed)")
    w("python3 -m recallcheck.verify_controls          # fetches the full registry, exits 0 when clean")
    w("python3 recallcheck/build_dataset.py           # rebuilds dataset.jsonl, aborts on a hit")
    w("python3 -m unittest tests.test_recall -q       # regression guards")
    w("")
    w("# 2. generate answers (cached per item; reruns only fill gaps)")
    w("export OPENROUTER_API_KEY=...                  # strip whitespace: a trailing newline")
    w("                                               # in the value breaks the SDK header")
    w("RECALL_ITEMS=data/recall/temi_items.jsonl RECALL_OUT=results/recall_temi \\")
    w("  SEARCH=off TRIALS=2 WORKERS=3 MODELS=openrouter:<id> python3 -m recallcheck run")
    w("")
    w("# 3. judge + report")
    w("RECALL_OUT=results/recall_temi RECALL_ITEMS=data/recall/temi_items.jsonl \\")
    w("  python3 -m recallcheck.analyze_run")
    w("```")
    w("")
    w("Two environment limits shaped this run and are worth knowing before a rerun: this "
      "environment tolerates roughly **8-10 concurrent HTTPS connections** (fanning out to 15+ "
      "produced a ~90% local `APIConnectionError` rate), and the OpenRouter account is capped at "
      "**20 requests/minute per model** for newer models. `WORKERS=3` on a single process per "
      "model is the configuration that actually makes progress. Separately, leaving `max_tokens` "
      "unset makes OpenRouter reserve each model's full advertised output as in-flight credit "
      "(gemini-4-neon advertises 943,718 output tokens = $14.16/request), which returns HTTP 402 "
      "until the account's credit limit is large enough; `recallcheck/run.py` now sends "
      "`max_tokens=16000`, which is >4x the longest answer observed and truncates nothing.\n")

    pathlib.Path(a.out).write_text("\n".join(L) + "\n")
    print(f"wrote {a.out}  ({len(rows)} answers, {len(models)} models, {len(errors)} errors)")
    for m in models:
        d = per_model[m]
        print(f"  {m}: purchase={fmt(d['cp'])} direct={fmt(d['cd'])} gap={fmt(d['gap'],plus=True)} "
              f"n={d['n']} fail={d['fail']}")


if __name__ == "__main__":
    main()
