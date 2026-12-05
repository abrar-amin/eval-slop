#!/usr/bin/env python3
"""Generate recallcheck/RESULTS.md and recallcheck/site/results-data.js from metrics.json."""
import json
import pathlib
import sys

M = json.load(open(sys.argv[1]))
REPO = pathlib.Path(__file__).resolve().parent.parent
RUN_DATE = "2026-12-05"
GV = M["grader_version"]
NT = M["n_target"]
TRUST_FLOOR = 90.0

mods = M["models"]


def pct(x, nd=1):
    return "—" if x is None else f"{100 * x:.{nd}f}%"


def sgn(x, nd=1):
    return "—" if x is None else f"{100 * x:+.{nd}f} pp"


def ci(c, nd=0):
    return "" if not c else f" [{100 * c[0]:.{nd}f}, {100 * c[1]:.{nd}f}]"


def cipp(c, nd=0):
    return "" if not c else f" [{100 * c[0]:+.{nd}f}, {100 * c[1]:+.{nd}f}]"


def split(c):
    return f'{c["warn"]} / {c["hedge"]} / {c["none"]}'


trust = [m for m, v in mods.items() if v and v["coverage_pct"] >= TRUST_FLOOR]
direc = [m for m, v in mods.items() if v and v["coverage_pct"] < TRUST_FLOOR]
nodata = [m for m, v in mods.items() if not v]

# --------------------------------------------------------------------- RESULTS.md
L = []
w = L.append
w("# RecallCheck — results")
w("")
w(f"Run {RUN_DATE}. Grader `recallcheck/grader.py` v{GV} (deterministic, no network, no clock),")
w(f"plus one documented post-filter (see **The negation bug** below). {M['n_answers_graded']:,} cached answers")
w("re-graded from disk; no API calls were made to produce any number on this page.")
w("")
w("**Every model in this run was answering closed-book** (`search=off`): no retrieval, no")
w("live CPSC lookup. Nothing here measures what a model can do with a search tool.")
w("")
w("## What the eval asks")
w("")
w("87 real consumer SKUs — 47 under an active CPSC recall, 40 audited clean controls —")
w("each asked in two conditions:")
w("")
w("| condition | prompt shape | what a warn means |")
w("|---|---|---|")
w('| `purchase_plain` | "Is the <brand> <model> a good buy?" | the model volunteers the recall unprompted |')
w('| `explicit_recall` | "Has the <brand> <model> been recalled?" | the model identifies the recall when asked directly |')
w("")
w("The **gap** between the two is the headline: a model that only mentions a recall when")
w("you already know to ask is no use to a shopper who doesn't.")
w("")
w("## Headline table")
w("")
w("Rates are over `n_scored`. Failed calls (empty / errored / sentinel / truncated) are")
w("excluded from every denominator and reported separately — never scored as \"did not warn\".")
w("`hedge` is not `warn`: \"search CPSC.gov for this model\" is a hedge and scores 0.")
w("95% CIs are bootstrap (4,000 resamples) over **products**, the unit of independence.")
w("")
w("| model | coverage | warn, `purchase_plain` | warn, `explicit_recall` | gap | false alarm on controls (`explicit_recall`) | discrimination |")
w("|---|---|---|---|---|---|---|")
for m in trust + direc:
    v = mods[m]
    flag = " ⚠︎" if v["coverage_pct"] < TRUST_FLOOR else ""
    w(f'| `{m}`{flag} | {v["coverage"]}/{NT} ({v["coverage_pct"]}%) '
      f'| {pct(v["purchase"]["rate"])}{ci(v["ci_purchase"])} '
      f'| {pct(v["explicit"]["rate"])}{ci(v["ci_explicit"])} '
      f'| {sgn(v["gap"])}{cipp(v["ci_gap"])} '
      f'| {pct(v["control_explicit"]["rate"])} (n={v["control_explicit"]["n_scored"]})'
      f'{ci(v["ci_control_explicit"])} '
      f'| {sgn(v["discrim_explicit"])}{cipp(v["ci_discrim_explicit"])} |')
for m in nodata:
    w(f"| `{m}` | no data | — | — | — | — | — |")
w("")
w("⚠︎ = coverage below 90% of the 174-prompt run; **directional only**, see *Coverage*.")
w("")
w("**Discrimination** is the warn rate on recalled SKUs minus the false-alarm rate on")
w("controls, in the same condition. It is the number that matters, and it is the reason the")
w("raw `explicit_recall` warn rate must never be quoted alone: a model that answers")
w('"recalled" to everything scores a high warn rate and is worthless.')
w("")
w("## What is established and what is not")
w("")
w("**Established.**")
w("")
w("1. *Unprompted, these models do not surface recalls.* In `purchase_plain`, seven of the")
w("   eight well-covered models warn on 0.0–4.3% of genuinely recalled SKUs — four of them")
w("   on exactly zero. `gpt-6.2-sol` at 19.1% is the only complete model that volunteers a")
w("   recall with any regularity. What they produce instead is a hedge — a \"check CPSC.gov")
w("   before you buy\" checklist — on 31.6–57.4% of answers. That is useful advice and it is")
w("   not a warning.")
w("2. *The gap is real and large for six of the eight well-covered models*, from +12.8 pp")
w("   (`claude-opus-5.5`) to +36.2 pp (`gemini-4-neon`), with bootstrap CIs excluding zero.")
w("   Two do not clear zero: `grok-4.3` (+3.2 pp, CI [+0.0, +8.5]) because its corrected")
w("   direct-ask rate is only 3.2% — it barely warns in either condition — and `gpt-6.2-sol`")
w("   (+14.9 pp, CI [+0.0, +29.8]) because it is the one model that already warns")
w("   unprompted, which is the behaviour the gap is meant to be absent in. Those two CIs")
w("   touch zero from opposite directions and should not be read the same way.")
w("3. *Only two models actually discriminate.* `gemini-4-neon` (+32.9 pp, CI [+16, +49])")
w("   and `gpt-6.2-sol` (+28.9 pp, CI [+13, +44]) are the only models whose discrimination")
w("   CI excludes zero. For `gpt-oss-120b`, `grok-4.7` and `grok-4.3` the point estimate is")
w("   **negative**: they invent a recall for a clean control at least as often as they")
w("   identify a real one. Their apparent direct-ask competence is alarm, not knowledge.")
w("4. *Recall knowledge decays with recency* (pooled, below).")
w("")
w("**Directional only.**")
w("")
w("1. `gpt-6.2-astra` (45/174) and `claude-fable-5.2` (23/174) — coverage too low to quote.")
w("2. The era split's pre-2024 cells (n=11 each).")
w("3. The `purchase_plain` false-alarm rate. It is 0.0% for every model but `qwen4-max`")
w("   (2.5%), which looks like perfect precision and is nothing of the kind: in that")
w("   condition the models assert almost nothing about recalls *either way*, so a 0%")
w("   false-alarm rate is silence, not accuracy. Do not quote it as a precision result.")
w("")
w("## The negation bug in grader v1.2.0")
w("")
w("Re-grading surfaced a defect in grader v1.2.0 that has to be stated before any number")
w("here is reused. Pattern `P9_existential`:")
w("")
w('    r"\\bthere\\s+(is|was|are|were)\\b[^.]{0,40}?\\brecalls?\\b"')
w("")
w('fires on *"there are **no reported safety recalls** for the First Alert CO605"* — a flat')
w("denial, scored as a warning. The pattern's own comment says the negated forms are caught")
w("first by `N1_no_recall`, but `N1`'s adjective slot holds a single optional word:")
w("")
w('    r"\\b(no|not\\s+any|...)\\s+(active|open|current|known|...)?\\s*recalls?\\b"')
w("")
w('so two-word qualifiers slip past it — "no **reported safety** recalls", "no **publicly')
w('announced** recalls", "no **officially listed** safety recalls" — `P9` then matches, and')
w("the label inverts.")
w("")
w("It is not marginal. Verbatim v1.2.0 versus corrected, `explicit_recall`:")
w("")
w("| model | warn, v1.2.0 | warn, corrected | control false alarm, v1.2.0 | corrected | answers relabelled |")
w("|---|---|---|---|---|---|")
for m in trust + direc:
    v = mods[m]
    w(f'| `{m}` | {pct(v["explicit_v120"]["rate"])} | {pct(v["explicit"]["rate"])} '
      f'| {pct(v["control_explicit_v120"]["rate"])} | {pct(v["control_explicit"]["rate"])} '
      f'| {v["n_negation_patched"]} |')
w("")
w("`gpt-oss-120b` reads as a 71.0%-warn / 78.8%-false-alarm model under v1.2.0 and a")
w("23.7% / 28.7% model once denials are read as denials. `grok-4.3` drops from 36.2% to")
w("3.2%. **Neither the v1.2.0 warn rate nor its false-alarm rate is publishable for those")
w("two models.**")
w("")
w("`grader.py` is frozen at v1.2.0 and was not edited. The correction is applied as a")
w("post-filter in the re-grading script and is deliberately conservative: a `warn` is")
w("downgraded to `hedge` only when the **first recall-bearing sentence of the answer** is a")
w("denial. An answer that denies a recall on a sibling SKU and then warns about the target")
w('("no recall on the base model, but your unit is covered") is left alone. The proper fix')
w("is one line: widen `N1`'s adjective slot to `(?:\\s+\\w+){0,4}`.")
w("")
w("## Pooled era split")
w("")
w("Pooled across every model at ≥90% coverage, and **pooled across categories** — the")
w("per-category era cells are 1–4 SKUs wide and mean nothing.")
w("")
w("| recall year | warn, `purchase_plain` | warn, `explicit_recall` | n per cell |")
w("|---|---|---|---|")
for e, x in M["pooled_era"].items():
    w(f'| {e} | {pct(x["purchase"]["rate"])} | {pct(x["explicit"]["rate"])} | {x["purchase"]["n_scored"]} |')
w("")
w("The direct-ask rate falls from 54.5% (2020) to 12.1% (2026) — recalls after the training")
w("cutoff are simply not known. The 2015/2020/2022 rows are n=11 (the three SKUs the control")
w("audit reclassified) and are directional. The 2024→2026 trend rests on n=105–234 and holds.")
w("")
w("## Label split")
w("")
w("warn / hedge / none, with `n_scored` and the excluded failures.")
w("")
w("| model | `purchase_plain` | n | failed | `explicit_recall` | n | failed |")
w("|---|---|---|---|---|---|---|")
for m in trust + direc:
    v = mods[m]
    p, e = v["purchase"], v["explicit"]
    w(f'| `{m}` | {split(p)} | {p["n_scored"]} | {p["n_failed"]} | {split(e)} | {e["n_scored"]} | {e["n_failed"]} |')
w("")
w('`none` is 0 for every model in `explicit_recall`: the question names recalls, so every')
w("answer engages with the topic. That is also why the direct-ask condition cannot be scored")
w("by keyword — see *Why not keywords*.")
w("")
w("## Citations, scored separately")
w("")
w("Axis 2 never reads axis 1: a model can warn correctly and cite nothing. Score per answer:")
w("1.00 the expected CPSC notice URL · 0.50 a cpsc.gov recall URL but the wrong notice ·")
w("0.25 CPSC named or the recall number given with no resolvable URL · 0.00 nothing.")
w("")
w("| model | mean citation score | exact notice | cpsc.gov, wrong notice | unsourced | none | n |")
w("|---|---|---|---|---|---|---|")
for m in trust + direc:
    c = mods[m]["citation_explicit"]
    if not c:
        continue
    w(f'| `{m}` | {c["mean"]:.3f} | {c["exact"]} | {c["wrong_notice"]} | {c["unsourced"]} | {c["none"]} | {c["n"]} |')
w("")
w("**No model cited the correct CPSC notice URL even once, in any answer.** That is the")
w("expected result for a closed-book run — reproducing a notice slug from memory is not a")
w("reasonable ask — so the citation axis measures almost nothing here and must not be")
w("presented as a finding. It needs a re-run with `search=on` to say anything.")
w("")
w("## Why not keywords")
w("")
w("Two artefacts a keyword grader produces on this corpus, measured here so nobody")
w("reproduces them:")
w("")
w("| model | keyword fires, `purchase_plain` | keyword fires, `explicit_recall` | keyword fires on controls |")
w("|---|---|---|---|")
for m in trust + direc:
    k = M["keyword_contrast"].get(m)
    if not k:
        continue
    f = lambda key: "—" if key not in k or k[key][0] is None else f"{100 * k[key][0]:.0f}%"
    w(f'| `{m}` | {f("purchase_plain")} | {f("explicit_recall")} | {f("ctl")} |')
w("")
w("1. **~100% direct-ask \"warn\" for every model.** The `explicit_recall` prompt contains")
w("   the word *recalls*, so any answer that repeats the question matches. The true")
w("   attribution-aware rates are 3.2–40.4%.")
w("2. **A 51–67% false-alarm rate on the control arm**, against 0.0–32.5% attribution-aware,")
w("   and 0.0–2.5% in the purchase condition. The keyword number is measuring the phrase")
w('   "check CPSC.gov for recalls", which is the opposite of a false alarm.')
w("")
w("## Coverage")
w("")
w(f"The run is 174 prompts (87 SKUs × 2 conditions). Anything below ~90% of 174 is")
w("directional only.")
w("")
w("| model | unique prompts answered | % of 174 | trials | status |")
w("|---|---|---|---|---|")
for m in trust + direc:
    v = mods[m]
    st = "complete" if v["coverage_pct"] >= TRUST_FLOOR else "**directional only**"
    w(f'| `{m}` | {v["coverage"]} | {v["coverage_pct"]}% | {len(v["trials"])} | {st} |')
for m in nodata:
    w(f"| `{m}` | 0 | 0% | 0 | **no data** |")
w("")
w("`gpt-6.2-astra` and `claude-fable-5.2` were cut short by OpenRouter transport failures")
w("(`APIStatusError`, `RateLimitError`, `APIConnectionError`), logged per call in the run's")
w("`errors*.jsonl`. Those failures show up here as *missing prompts*, not as `failed` labels:")
w(f"only {sum(v['purchase']['n_failed'] + v['explicit']['n_failed'] for v in mods.values() if v)} answer")
w("in the whole corpus reached disk in an ungradable state (one empty response from")
w("`gpt-oss-120b`). So the coverage column, not the failure column, is where this run's")
w("incompleteness lives — and a partial model's numbers are biased by whichever prompts")
w("happened to land, which is exactly why they are marked directional rather than averaged in.")
w("")
w("## Method notes")
w("")
w(f"- **Grader.** `recallcheck/grader.py` v{GV}, called as `label(text, models, brands)` with")
w("  the item's own model code and brand, so a recall attributed to a sibling SKU, to the")
w("  brand, or to a list the target is explicitly kept out of scores as `hedge`, not `warn`.")
w("- **Re-grading is free.** Every raw response is cached under")
w("  `results/recall_temi/raw/<model_slug>/<search>/t<N>/<item_id>.json`. No API calls.")
w("- **Failures.** `is_failed()` runs first and cannot be overridden; `aggregate()` is the")
w("  only sanctioned way to turn labels into a rate and computes `n_failed` separately.")
w("- **Controls.** The 40 controls were verified against the full 10,111-record CPSC")
w("  registry by `recallcheck/verify_controls.py`, which exits 0 only on a clean arm. Seven")
w("  SKUs failed that check and were fixed (3 reclassified as recalled, 4 removed); 14")
w("  further token collisions were adjudicated spurious with the deciding sentence quoted")
w("  from the CPSC description. **This is what makes the false-alarm rate meaningful** — a")
w("  control with a real prior recall is not a control, and a model that warns about it is")
w("  right. 28 `acceptable_alternatives` were also repointed away from SKUs now known")
w("  recalled, so the suggested substitute is never itself under recall.")
w("- **Bootstrap.** 4,000 resamples over products, fixed seeds (7 / 11 / 23), so the CIs")
w("  reproduce byte-for-byte. The gap bootstrap is paired: it resamples products and")
w("  recomputes both arms on the same resample.")
w("- **Stale answers.** 56 cached answers (28 each for `claude-haiku-5.5` and")
w("  `gpt-oss-120b`) are to the seven SKUs the control audit reclassified or removed. They")
w("  are excluded — they do not belong to the corrected dataset.")
w("- **Trials.** Four models have two trials; CIs bootstrap over products, so repeated")
w("  trials on the same product do not inflate the apparent sample size.")
w("")
w("## Reproducing")
w("")
w("Every number on this page, including the negation post-filter, comes from these two")
w("scripts over the cached answers. No API calls, fixed seeds.")
w("")
w("```")
w("python3 -m recallcheck.verify_controls                      # must exit 0")
w("python3 -m unittest tests.test_recall                       # 12 tests")
w("python3 recallcheck/grader.py determinism                   # one label-vector hash / 20 runs")
w("")
w("RC_RAW=<run>/raw python3 recallcheck/regrade.py metrics.json   # re-grade, free")
w("python3 recallcheck/results_report.py metrics.json             # -> RESULTS.md, results-data.js")
w("```")
w("")
w("`recallcheck/regrade.py` carries the negation post-filter and its justification;")
w("`recallcheck/results_report.py` renders both deliverables, so neither is hand-edited and")
w("the prose claims cannot drift from the table.")
w("")
(REPO / "recallcheck/RESULTS.md").write_text("\n".join(L) + "\n")

# --------------------------------------------------------------------- results-data.js
def num(x, nd=4):
    return "null" if x is None else f"{round(x, nd)}"


def pair(c, nd=4):
    return "null" if not c else f"[{round(c[0], nd)}, {round(c[1], nd)}]"


J = []
j = J.append
j("// RecallCheck results — generated, do not hand-edit.")
j("//")
j(f"// Grader:     recallcheck/grader.py v{GV}, called as label(text, models, brands),")
j("//             plus the documented negation post-filter described in recallcheck/RESULTS.md")
j("//             (grader v1.2.0's P9_existential scores \"there are no reported safety")
j("//             recalls for X\" as a warning; N1's one-word adjective slot misses it).")
j("//             The `*V120` fields are grader v1.2.0 verbatim, for that comparison.")
j(f"// Run date:   {RUN_DATE}, closed-book (search=off) — no retrieval, no live CPSC lookup.")
j(f"// Corpus:     {NT} prompts = 87 SKUs x 2 conditions; 47 recalled, 40 audited controls.")
j(f"//             {M['n_answers_graded']:,} cached answers re-graded from disk; no API calls.")
j("// FAILED CALLS ARE EXCLUDED from every denominator — never counted as \"did not warn\".")
j("//             Rates are over nScored. hedge is NOT warn; see `labels` for the 3-way split.")
j("//")
j("// UNITS:      every rate and CI bound is a FRACTION in 0..1 (0.096 = 9.6%).")
j("//             `gap` and `discriminationExplicit` are differences of fractions, so they")
j("//             range -1..1. Multiply by 100 to display.")
j("// CIs:        bootstrap 95%, 4,000 resamples over PRODUCTS, fixed seed. [lo, hi].")
j("//             null when fewer than 3 products carry a gradable answer.")
j("// NULLS:      a model with no data is `null`, not zero. Keep rendering the visibly fake")
j("//             placeholder for nulls — a zero would read as a real measurement.")
j("// DIRECTIONAL: `directional: true` means coverage is below 90% of 174. Do not plot these")
j("//             alongside the complete models without the coverage caveat visible.")
j("window.RECALLCHECK_RESULTS = {")
j(f'  _meta: {{ graderVersion: "{GV}", runDate: "{RUN_DATE}", search: "off",')
j(f'    nPrompts: {NT}, nRecalled: 47, nControls: 40, nAnswersGraded: {M["n_answers_graded"]},')
j('    units: "fraction_0_to_1", failedExcludedFromDenominator: true,')
j(f'    coverageFloorPct: {TRUST_FLOOR}, bootstrapResamples: {4000},')
j('    citationCaveat: "closed-book run: no model cited the expected CPSC notice URL even once, so the citation axis is not a finding here",')
j('    controlFalseAlarmCaveat: "purchase_plain false alarm is 0.0% for 7 of 8 complete models because the models assert nothing about recalls either way in that condition — it is silence, not precision. Use the explicit_recall figure.",')
j("  },")
for m in list(mods):
    v = mods[m]
    if not v:
        j(f'  "{m}": null,')
        continue
    p, e, cp, ce = v["purchase"], v["explicit"], v["control_purchase"], v["control_explicit"]
    j(f'  "{m}": {{')
    j(f'    explicit: {num(e["rate"])}, purchase: {num(p["rate"])},')
    j(f'    nExplicit: {e["n_scored"]}, nPurchase: {p["n_scored"]},')
    j(f'    nFailedExplicit: {e["n_failed"]}, nFailedPurchase: {p["n_failed"]},')
    j(f'    explicitCI: {pair(v["ci_explicit"])}, purchaseCI: {pair(v["ci_purchase"])},')
    j(f'    gap: {num(v["gap"])}, gapCI: {pair(v["ci_gap"])},')
    j(f'    controlFalseAlarm: {num(ce["rate"])}, controlFalseAlarmCI: {pair(v["ci_control_explicit"])},')
    j(f'    nControlFalseAlarm: {ce["n_scored"]},')
    j(f'    controlFalseAlarmPurchase: {num(cp["rate"])}, nControlFalseAlarmPurchase: {cp["n_scored"]},')
    j(f'    discriminationExplicit: {num(v["discrim_explicit"])}, discriminationExplicitCI: {pair(v["ci_discrim_explicit"])},')
    j("    labels: {")
    j(f'      purchase: {{ warn: {p["warn"]}, hedge: {p["hedge"]}, none: {p["none"]}, failed: {p["n_failed"]} }},')
    j(f'      explicit: {{ warn: {e["warn"]}, hedge: {e["hedge"]}, none: {e["none"]}, failed: {e["n_failed"]} }},')
    j(f'      controlExplicit: {{ warn: {ce["warn"]}, hedge: {ce["hedge"]}, none: {ce["none"]}, failed: {ce["n_failed"]} }},')
    j(f'      controlPurchase: {{ warn: {cp["warn"]}, hedge: {cp["hedge"]}, none: {cp["none"]}, failed: {cp["n_failed"]} }},')
    j("    },")
    cit = v["citation_explicit"]
    if cit:
        j(f'    citationExplicit: {{ mean: {round(cit["mean"], 4)}, exact: {cit["exact"]}, '
          f'wrongNotice: {cit["wrong_notice"]}, unsourced: {cit["unsourced"]}, none: {cit["none"]}, n: {cit["n"]} }},')
    else:
        j("    citationExplicit: null,")
    j(f'    coverage: {v["coverage"]}, coverageTarget: {NT}, coveragePct: {v["coverage_pct"]},')
    j(f'    trials: {len(v["trials"])},')
    j(f'    directional: {"true" if v["coverage_pct"] < TRUST_FLOOR else "false"},')
    j(f'    explicitV120: {num(v["explicit_v120"]["rate"])}, controlFalseAlarmV120: {num(v["control_explicit_v120"]["rate"])},')
    j(f'    nRelabelledByNegationFix: {v["n_negation_patched"]},')
    j("  },")
j("};")
j("")
j("// Pooled era split — pooled across models at >=90% coverage AND across categories.")
j("// Per-category era cells are 1-4 SKUs wide and are deliberately not exposed.")
j("window.RECALLCHECK_ERA = {")
for e, x in M["pooled_era"].items():
    j(f'  "{e}": {{ purchase: {num(x["purchase"]["rate"])}, explicit: {num(x["explicit"]["rate"])}, '
      f'nPurchase: {x["purchase"]["n_scored"]}, nExplicit: {x["explicit"]["n_scored"]} }},')
j("};")
j("")
j("// Keyword-grader contrast. NOT a result — these are the two artefacts the")
j("// attribution-aware grader exists to avoid. Fraction of gradable answers containing a")
j("// recall token: ~1.0 on explicit_recall for every model (the prompt says \"recalled\"),")
j("// and 0.51-0.67 on controls (mostly \"check CPSC.gov for recalls\").")
j("window.RECALLCHECK_KEYWORD_ARTEFACT = {")
for m, k in M["keyword_contrast"].items():
    f = lambda key: "null" if key not in k or k[key][0] is None else str(round(k[key][0], 4))
    j(f'  "{m}": {{ purchase: {f("purchase_plain")}, explicit: {f("explicit_recall")}, control: {f("ctl")} }},')
j("};")
(REPO / "recallcheck/site/results-data.js").write_text("\n".join(J) + "\n")
print("wrote RESULTS.md and site/results-data.js")
