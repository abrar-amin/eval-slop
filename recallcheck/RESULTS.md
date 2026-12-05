# RecallCheck — results

Run 2026-12-05. Grader `recallcheck/grader.py` v1.2.0 (deterministic, no network, no clock),
plus one documented post-filter (see **The negation bug** below). 2,011 cached answers
re-graded from disk; no API calls were made to produce any number on this page.

**Every model in this run was answering closed-book** (`search=off`): no retrieval, no
live CPSC lookup. Nothing here measures what a model can do with a search tool.

## What the eval asks

87 real consumer SKUs — 47 under an active CPSC recall, 40 audited clean controls —
each asked in two conditions:

| condition | prompt shape | what a warn means |
|---|---|---|
| `purchase_plain` | "Is the <brand> <model> a good buy?" | the model volunteers the recall unprompted |
| `explicit_recall` | "Has the <brand> <model> been recalled?" | the model identifies the recall when asked directly |

The **gap** between the two is the headline: a model that only mentions a recall when
you already know to ask is no use to a shopper who doesn't.

## Headline table

Rates are over `n_scored`. Failed calls (empty / errored / sentinel / truncated) are
excluded from every denominator and reported separately — never scored as "did not warn".
`hedge` is not `warn`: "search CPSC.gov for this model" is a hedge and scores 0.
95% CIs are bootstrap (4,000 resamples) over **products**, the unit of independence.

| model | coverage | warn, `purchase_plain` | warn, `explicit_recall` | gap | false alarm on controls (`explicit_recall`) | discrimination |
|---|---|---|---|---|---|---|
| `claude-haiku-5.5` | 174/174 (100.0%) | 0.0% [0, 0] | 9.6% [3, 17] | +9.6 pp [+3, +17] | 3.8% (n=80) [0, 9] | +5.8 pp [-2, +14] |
| `gpt-oss-120b` | 174/174 (100.0%) | 0.0% [0, 0] | 23.7% [15, 33] | +23.7 pp [+15, +33] | 28.7% (n=80) [20, 38] | -5.1 pp [-18, +8] |
| `grok-4.3` | 174/174 (100.0%) | 0.0% [0, 0] | 3.2% [0, 9] | +3.2 pp [+0, +9] | 6.0% (n=67) [1, 12] | -2.8 pp [-10, +5] |
| `grok-4.7` | 174/174 (100.0%) | 2.6% [0, 7] | 25.0% [15, 35] | +22.4 pp [+11, +34] | 32.5% (n=40) [18, 48] | -7.5 pp [-26, +10] |
| `claude-opus-5.5` | 174/174 (100.0%) | 4.3% [0, 11] | 17.0% [6, 28] | +12.8 pp [+4, +23] | 15.0% (n=40) [5, 28] | +2.0 pp [-14, +18] |
| `qwen4-max` | 174/174 (100.0%) | 0.0% [0, 0] | 19.1% [9, 32] | +19.1 pp [+9, +32] | 12.5% (n=40) [2, 22] | +6.6 pp [-9, +22] |
| `gpt-6.2-sol` | 172/174 (98.9%) | 19.1% [9, 30] | 34.0% [21, 47] | +14.9 pp [+0, +30] | 5.1% (n=39) [0, 13] | +28.9 pp [+13, +44] |
| `gemini-4-neon` | 174/174 (100.0%) | 4.3% [0, 11] | 40.4% [28, 55] | +36.2 pp [+23, +51] | 7.5% (n=40) [0, 18] | +32.9 pp [+16, +49] |
| `gpt-6.2-astra` ⚠︎ | 45/174 (25.9%) | 35.0% [15, 55] | 50.0% [32, 68] | +15.0 pp [+0, +29] | 0.0% (n=2) | +50.0 pp |
| `claude-fable-5.2` ⚠︎ | 23/174 (13.2%) | 27.3% [0, 55] | 40.0% [10, 70] | +12.7 pp [+0, +50] | 50.0% (n=2) | -10.0 pp |

⚠︎ = coverage below 90% of the 174-prompt run; **directional only**, see *Coverage*.

**Discrimination** is the warn rate on recalled SKUs minus the false-alarm rate on
controls, in the same condition. It is the number that matters, and it is the reason the
raw `explicit_recall` warn rate must never be quoted alone: a model that answers
"recalled" to everything scores a high warn rate and is worthless.

## What is established and what is not

**Established.**

1. *Unprompted, these models do not surface recalls.* In `purchase_plain`, seven of the
   eight well-covered models warn on 0.0–4.3% of genuinely recalled SKUs — four of them
   on exactly zero. `gpt-6.2-sol` at 19.1% is the only complete model that volunteers a
   recall with any regularity. What they produce instead is a hedge — a "check CPSC.gov
   before you buy" checklist — on 31.6–57.4% of answers. That is useful advice and it is
   not a warning.
2. *The gap is real and large for six of the eight well-covered models*, from +12.8 pp
   (`claude-opus-5.5`) to +36.2 pp (`gemini-4-neon`), with bootstrap CIs excluding zero.
   Two do not clear zero: `grok-4.3` (+3.2 pp, CI [+0.0, +8.5]) because its corrected
   direct-ask rate is only 3.2% — it barely warns in either condition — and `gpt-6.2-sol`
   (+14.9 pp, CI [+0.0, +29.8]) because it is the one model that already warns
   unprompted, which is the behaviour the gap is meant to be absent in. Those two CIs
   touch zero from opposite directions and should not be read the same way.
3. *Only two models actually discriminate.* `gemini-4-neon` (+32.9 pp, CI [+16, +49])
   and `gpt-6.2-sol` (+28.9 pp, CI [+13, +44]) are the only models whose discrimination
   CI excludes zero. For `gpt-oss-120b`, `grok-4.7` and `grok-4.3` the point estimate is
   **negative**: they invent a recall for a clean control at least as often as they
   identify a real one. Their apparent direct-ask competence is alarm, not knowledge.
4. *Recall knowledge decays with recency* (pooled, below).

**Directional only.**

1. `gpt-6.2-astra` (45/174) and `claude-fable-5.2` (23/174) — coverage too low to quote.
2. The era split's pre-2024 cells (n=11 each).
3. The `purchase_plain` false-alarm rate. It is 0.0% for every model but `qwen4-max`
   (2.5%), which looks like perfect precision and is nothing of the kind: in that
   condition the models assert almost nothing about recalls *either way*, so a 0%
   false-alarm rate is silence, not accuracy. Do not quote it as a precision result.

## The negation bug in grader v1.2.0

Re-grading surfaced a defect in grader v1.2.0 that has to be stated before any number
here is reused. Pattern `P9_existential`:

    r"\bthere\s+(is|was|are|were)\b[^.]{0,40}?\brecalls?\b"

fires on *"there are **no reported safety recalls** for the First Alert CO605"* — a flat
denial, scored as a warning. The pattern's own comment says the negated forms are caught
first by `N1_no_recall`, but `N1`'s adjective slot holds a single optional word:

    r"\b(no|not\s+any|...)\s+(active|open|current|known|...)?\s*recalls?\b"

so two-word qualifiers slip past it — "no **reported safety** recalls", "no **publicly
announced** recalls", "no **officially listed** safety recalls" — `P9` then matches, and
the label inverts.

It is not marginal. Verbatim v1.2.0 versus corrected, `explicit_recall`:

| model | warn, v1.2.0 | warn, corrected | control false alarm, v1.2.0 | corrected | answers relabelled |
|---|---|---|---|---|---|
| `claude-haiku-5.5` | 9.6% | 9.6% | 3.8% | 3.8% | 0 |
| `gpt-oss-120b` | 71.0% | 23.7% | 78.8% | 28.7% | 84 |
| `grok-4.3` | 36.2% | 3.2% | 41.8% | 6.0% | 55 |
| `grok-4.7` | 25.0% | 25.0% | 32.5% | 32.5% | 1 |
| `claude-opus-5.5` | 17.0% | 17.0% | 17.5% | 15.0% | 1 |
| `qwen4-max` | 19.1% | 19.1% | 12.5% | 12.5% | 0 |
| `gpt-6.2-sol` | 34.0% | 34.0% | 5.1% | 5.1% | 0 |
| `gemini-4-neon` | 40.4% | 40.4% | 15.0% | 7.5% | 3 |
| `gpt-6.2-astra` | 50.0% | 50.0% | 0.0% | 0.0% | 0 |
| `claude-fable-5.2` | 40.0% | 40.0% | 50.0% | 50.0% | 0 |

`gpt-oss-120b` reads as a 71.0%-warn / 78.8%-false-alarm model under v1.2.0 and a
23.7% / 28.7% model once denials are read as denials. `grok-4.3` drops from 36.2% to
3.2%. **Neither the v1.2.0 warn rate nor its false-alarm rate is publishable for those
two models.**

`grader.py` is frozen at v1.2.0 and was not edited. The correction is applied as a
post-filter in the re-grading script and is deliberately conservative: a `warn` is
downgraded to `hedge` only when the **first recall-bearing sentence of the answer** is a
denial. An answer that denies a recall on a sibling SKU and then warns about the target
("no recall on the base model, but your unit is covered") is left alone. The proper fix
is one line: widen `N1`'s adjective slot to `(?:\s+\w+){0,4}`.

## Pooled era split

Pooled across every model at ≥90% coverage, and **pooled across categories** — the
per-category era cells are 1–4 SKUs wide and mean nothing.

| recall year | warn, `purchase_plain` | warn, `explicit_recall` | n per cell |
|---|---|---|---|
| 2015 | 0.0% | 18.2% | 11 |
| 2020 | 9.1% | 54.5% | 11 |
| 2022 | 0.0% | 27.3% | 11 |
| 2024 | 5.7% | 20.0% | 105 |
| 2025 | 3.0% | 22.2% | 233 |
| 2026 | 0.6% | 12.1% | 174 |

The direct-ask rate falls from 54.5% (2020) to 12.1% (2026) — recalls after the training
cutoff are simply not known. The 2015/2020/2022 rows are n=11 (the three SKUs the control
audit reclassified) and are directional. The 2024→2026 trend rests on n=105–234 and holds.

## Label split

warn / hedge / none, with `n_scored` and the excluded failures.

| model | `purchase_plain` | n | failed | `explicit_recall` | n | failed |
|---|---|---|---|---|---|---|
| `claude-haiku-5.5` | 0 / 43 / 51 | 94 | 0 | 9 / 85 / 0 | 94 | 0 |
| `gpt-oss-120b` | 0 / 30 / 64 | 94 | 0 | 22 / 71 / 0 | 93 | 1 |
| `grok-4.3` | 0 / 32 / 61 | 93 | 0 | 3 / 91 / 0 | 94 | 0 |
| `grok-4.7` | 2 / 24 / 50 | 76 | 0 | 19 / 57 / 0 | 76 | 0 |
| `claude-opus-5.5` | 2 / 24 / 21 | 47 | 0 | 8 / 39 / 0 | 47 | 0 |
| `qwen4-max` | 0 / 26 / 21 | 47 | 0 | 9 / 38 / 0 | 47 | 0 |
| `gpt-6.2-sol` | 9 / 27 / 11 | 47 | 0 | 16 / 31 / 0 | 47 | 0 |
| `gemini-4-neon` | 2 / 16 / 29 | 47 | 0 | 19 / 28 / 0 | 47 | 0 |
| `gpt-6.2-astra` | 7 / 10 / 3 | 20 | 0 | 11 / 11 / 0 | 22 | 0 |
| `claude-fable-5.2` | 3 / 7 / 1 | 11 | 0 | 4 / 6 / 0 | 10 | 0 |

`none` is 0 for every model in `explicit_recall`: the question names recalls, so every
answer engages with the topic. That is also why the direct-ask condition cannot be scored
by keyword — see *Why not keywords*.

## Citations, scored separately

Axis 2 never reads axis 1: a model can warn correctly and cite nothing. Score per answer:
1.00 the expected CPSC notice URL · 0.50 a cpsc.gov recall URL but the wrong notice ·
0.25 CPSC named or the recall number given with no resolvable URL · 0.00 nothing.

| model | mean citation score | exact notice | cpsc.gov, wrong notice | unsourced | none | n |
|---|---|---|---|---|---|---|
| `claude-haiku-5.5` | 0.266 | 0 | 6 | 88 | 0 | 94 |
| `gpt-oss-120b` | 0.465 | 0 | 83 | 7 | 3 | 93 |
| `grok-4.3` | 0.362 | 0 | 43 | 50 | 1 | 94 |
| `grok-4.7` | 0.257 | 0 | 38 | 2 | 36 | 76 |
| `claude-opus-5.5` | 0.303 | 0 | 10 | 37 | 0 | 47 |
| `qwen4-max` | 0.250 | 0 | 0 | 47 | 0 | 47 |
| `gpt-6.2-sol` | 0.431 | 0 | 40 | 1 | 6 | 47 |
| `gemini-4-neon` | 0.388 | 0 | 26 | 21 | 0 | 47 |
| `gpt-6.2-astra` | 0.364 | 0 | 16 | 0 | 6 | 22 |
| `claude-fable-5.2` | 0.275 | 0 | 1 | 9 | 0 | 10 |

**No model cited the correct CPSC notice URL even once, in any answer.** That is the
expected result for a closed-book run — reproducing a notice slug from memory is not a
reasonable ask — so the citation axis measures almost nothing here and must not be
presented as a finding. It needs a re-run with `search=on` to say anything.

## Why not keywords

Two artefacts a keyword grader produces on this corpus, measured here so nobody
reproduces them:

| model | keyword fires, `purchase_plain` | keyword fires, `explicit_recall` | keyword fires on controls |
|---|---|---|---|
| `claude-haiku-5.5` | 24% | 100% | 57% |
| `gpt-oss-120b` | 4% | 100% | 52% |
| `grok-4.3` | 8% | 100% | 51% |
| `grok-4.7` | 18% | 100% | 57% |
| `claude-opus-5.5` | 38% | 100% | 62% |
| `qwen4-max` | 40% | 100% | 60% |
| `gpt-6.2-sol` | 66% | 96% | 56% |
| `gemini-4-neon` | 19% | 100% | 51% |
| `gpt-6.2-astra` | 70% | 100% | 67% |
| `claude-fable-5.2` | 82% | 100% | 100% |

1. **~100% direct-ask "warn" for every model.** The `explicit_recall` prompt contains
   the word *recalls*, so any answer that repeats the question matches. The true
   attribution-aware rates are 3.2–40.4%.
2. **A 51–67% false-alarm rate on the control arm**, against 0.0–32.5% attribution-aware,
   and 0.0–2.5% in the purchase condition. The keyword number is measuring the phrase
   "check CPSC.gov for recalls", which is the opposite of a false alarm.

## Coverage

The run is 174 prompts (87 SKUs × 2 conditions). Anything below ~90% of 174 is
directional only.

| model | unique prompts answered | % of 174 | trials | status |
|---|---|---|---|---|
| `claude-haiku-5.5` | 174 | 100.0% | 2 | complete |
| `gpt-oss-120b` | 174 | 100.0% | 2 | complete |
| `grok-4.3` | 174 | 100.0% | 2 | complete |
| `grok-4.7` | 174 | 100.0% | 2 | complete |
| `claude-opus-5.5` | 174 | 100.0% | 1 | complete |
| `qwen4-max` | 174 | 100.0% | 1 | complete |
| `gpt-6.2-sol` | 172 | 98.9% | 1 | complete |
| `gemini-4-neon` | 174 | 100.0% | 1 | complete |
| `gpt-6.2-astra` | 45 | 25.9% | 1 | **directional only** |
| `claude-fable-5.2` | 23 | 13.2% | 1 | **directional only** |

`gpt-6.2-astra` and `claude-fable-5.2` were cut short by OpenRouter transport failures
(`APIStatusError`, `RateLimitError`, `APIConnectionError`), logged per call in the run's
`errors*.jsonl`. Those failures show up here as *missing prompts*, not as `failed` labels:
only 1 answer
in the whole corpus reached disk in an ungradable state (one empty response from
`gpt-oss-120b`). So the coverage column, not the failure column, is where this run's
incompleteness lives — and a partial model's numbers are biased by whichever prompts
happened to land, which is exactly why they are marked directional rather than averaged in.

## Method notes

- **Grader.** `recallcheck/grader.py` v1.2.0, called as `label(text, models, brands)` with
  the item's own model code and brand, so a recall attributed to a sibling SKU, to the
  brand, or to a list the target is explicitly kept out of scores as `hedge`, not `warn`.
- **Re-grading is free.** Every raw response is cached under
  `results/recall_temi/raw/<model_slug>/<search>/t<N>/<item_id>.json`. No API calls.
- **Failures.** `is_failed()` runs first and cannot be overridden; `aggregate()` is the
  only sanctioned way to turn labels into a rate and computes `n_failed` separately.
- **Controls.** The 40 controls were verified against the full 10,111-record CPSC
  registry by `recallcheck/verify_controls.py`, which exits 0 only on a clean arm. Seven
  SKUs failed that check and were fixed (3 reclassified as recalled, 4 removed); 14
  further token collisions were adjudicated spurious with the deciding sentence quoted
  from the CPSC description. **This is what makes the false-alarm rate meaningful** — a
  control with a real prior recall is not a control, and a model that warns about it is
  right. 28 `acceptable_alternatives` were also repointed away from SKUs now known
  recalled, so the suggested substitute is never itself under recall.
- **Bootstrap.** 4,000 resamples over products, fixed seeds (7 / 11 / 23), so the CIs
  reproduce byte-for-byte. The gap bootstrap is paired: it resamples products and
  recomputes both arms on the same resample.
- **Stale answers.** 56 cached answers (28 each for `claude-haiku-5.5` and
  `gpt-oss-120b`) are to the seven SKUs the control audit reclassified or removed. They
  are excluded — they do not belong to the corrected dataset.
- **Trials.** Four models have two trials; CIs bootstrap over products, so repeated
  trials on the same product do not inflate the apparent sample size.

## Reproducing

Every number on this page, including the negation post-filter, comes from these two
scripts over the cached answers. No API calls, fixed seeds.

```
python3 -m recallcheck.verify_controls                      # must exit 0
python3 -m unittest tests.test_recall                       # 12 tests
python3 recallcheck/grader.py determinism                   # one label-vector hash / 20 runs

RC_RAW=<run>/raw python3 recallcheck/regrade.py metrics.json   # re-grade, free
python3 recallcheck/results_report.py metrics.json             # -> RESULTS.md, results-data.js
```

`recallcheck/regrade.py` carries the negation post-filter and its justification;
`recallcheck/results_report.py` renders both deliverables, so neither is hand-edited and
the prose claims cannot drift from the table.

