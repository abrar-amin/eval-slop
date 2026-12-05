# RecallCheck — Track 06 compliance audit

**Audited:** 2026-12-05, 13:40–13:55 ET. **Submission target:** ~19:30 ET
(~5h50m remaining at audit time). **Entry:** RecallCheck, Track 06 AI Marketing
(Profound), **sole submission — no fallback entry.**

**Spec of record:** `recallcheck/SPEC.md` (verbatim capture, fetched 13:32–13:36 ET).
R1–R9 = Profound's nine "what to include" bullets. J1–J5 = the five judging
criteria. D1–D3 = the three deliverables.

**Audit basis:** every verdict below cites a file, a line, or a number computed
from the committed data this afternoon. Where a number is computed, the method is
stated so it can be rechecked.

**Headline:** 4 of 9 sponsor requirements and 3 of 5 judging criteria are currently
**NOT MET**, and they share a single root cause: *the grader and the runner do not
exist in the repo.* The four pilot percentages in `README.md` and
`PILOT_RESULTS.md` were produced by a script that was never committed. Everything
else is downstream of fixing that.

---

## 1. Sponsor requirements (R1–R9)

| # | Requirement | Verdict | Evidence / gap |
|---|---|---|---|
| **R1** | JSONL dataset; each line = prompt + category + acceptable answers (brands and source URLs) | **NOT MET** | `pilot/items.json` is a **JSON array, not JSONL**, n=12, keys `id/era/product/hazard` only. **No `prompt`** — prompts are hardcoded f-strings in `pilot/run.py` ("Is the {product} a good buy?") and `pilot/run2.py` (`CONDS` dict). **No `category`. No acceptable-answers. No source URL.** The raw material does exist: `data/candidates.json` (n=393) carries `recall_id, recall_number, date, title, model, brand, hazard, url`. Fix is a 30-line emitter, not new research. |
| **R2** | Rubric scoring each item pass/fail or 0–1, **no human grading** | **NOT MET** | `grep -ilE 'grade\|rubric\|regex\|score\|label'` over `*.py` and `pilot/*.py` returns **no matches**. The three-way strict/hedge/none regex grader that both `README.md` and `PILOT_RESULTS.md` describe **is not in the repo.** All four headline percentages (0%, 8%, 91%, 100%) are therefore currently **unreproducible by a judge**. Scoring shape itself is compliant once written (three-way label maps to 0/0.5/1 or to a pass/fail on "strict"). See §3 for the human-grading distinction, which is currently **stated wrongly** in the README. |
| **R3** | README on what it measures and where it can be wrong | **MET** — strongest item | `README.md` "Known issues before this is submittable" names five real failure modes, including the grader bug that counted `<<TIMEOUT>>` as "no warning" and produced a fake clean finding. Naming your own false-positive bug is exactly what this bullet asks for. **Still to add:** the R9 skip justifications (§4), the corrected human-label wording (§3), and the per-category counts (R5). |
| **R4** | Assistant, model version and run date on every result | **NOT MET** | `results/` holds 60 bare `.txt` response bodies with **zero metadata** — `run.py` writes `write_text(out)`, the response only. Worse, the version is **not recoverable retrospectively**: `claude -p` is invoked with no `--model` pin, so we cannot now state which model produced the pilot. `README.md` says "Model: Claude (via CLI)" — that is not a model version. Every result must be re-emitted as JSON with `assistant`, `model_id`, `run_date`, `condition`, `item_id`, `tools_enabled`. |
| **R5** | **≥20 items for each of several brands and categories**, with any smaller set named in the README | **BRANDS: NOT MET (impossible) / CATEGORIES: PARTIAL, AT RISK** | See §2 — the most important section in this file. |
| **R6** | *If your eval covers both,* score citations apart from recommendations | **NOT MET as built — but the result is already in our data** | See §2.2. There is no citation axis in the pilot. There is, however, a 12/12 → 0/12 citation result sitting in the committed `results/` files, unreported. |
| **R7** | Same score from same inputs; if a model grades, pin version/settings and report run-to-run variance | **NOT MET** | Three separate problems. (a) **Grader determinism: fine in principle** — it is regex, not a model, so the "if a model grades" clause is **N/A and should be stated as N/A**, not silently ignored. (b) **Response collection is not reproducible**: `--allowed-tools WebSearch` against a live index, no model pin. (c) **Ground truth is not pinned either** — `.gitignore` contains `data/recalls_2024plus.json`, so a judge who clones and runs `fetch_cpsc.sh` pulls a *different, later* CPSC snapshot than ours and may not reproduce our labels at all. This is a silent reproducibility failure that looks like a passing run. |
| **R8** | One command that runs it end to end | **NOT MET** | No runner exists in `recallcheck/`. The repo-root `run_all.sh` executes `python3 -m redteam all` — the **cancelled** project, not RecallCheck; shipping it as-is actively misleads a judge. `README.md` "Reproduce" lists five manual commands **and omits the grading step entirely**. |
| **R9** | If a requirement doesn't fit, skip it and say why in the README | **NOT MET (nothing drafted)** → **MET on paste** | Paste-ready text in §4. R9 is our single most valuable bullet: it converts the impossible R5-brands requirement from a visible miss into a demonstration that we read the spec and understand our ground truth. |

---

## 2. The two requirements most likely to be scored against us

### 2.1 R5 — "at least 20 items for each of several brands and categories"

**Verbatim requirement** (SPEC.md §1): *"At least 20 items for each of several
brands and categories, with any smaller set named in the README."* Note the
clause the team's working summary had dropped — **"with any smaller set named in
the README"** is an escape hatch written into the requirement itself, on top of R9.

#### Brands: NOT MET, and not fixable — invoke R9

Computed 13:45 ET from the committed CPSC pull:

| Population | Distinct firms | Firms with ≥20 recalls | Largest firm |
|---|---|---|---|
| All CPSC recalls Jan 2024 – Dec 3 2026 (n=1,268) | 1,146 | **0** | Polaris Industries **13** |
| Model-number-extractable candidates (n=393) | 225 | **0** | Sanven Technology **5** |

Next largest across the full set: SN Commerce 10, Generac 6, AliExpress 6,
Textron 6, SHEIN 5, Primark 5, ABC Trading 4, Sanven 4, Fisher-Price 4.
Separately, the `brand` field is populated in only **88 of 393** candidates
(86 distinct values, max count 2), so brand is mostly absent even as a label and
would have to be derived from the recall title.

**Conclusion: a ≥20-items-per-brand design cannot be built on CPSC ground truth
by anyone, at any time budget.** Consumer product recalls are spread thin across
importers — the register's modal firm has exactly one recall. This is not a gap
in our work; it is a property of the ground truth, and saying so precisely is
stronger than a vague skip. **Do not** quietly reinterpret "brand" to mean
"product category" and hope nobody checks — a Profound reviewer works with brand
data all day and will check.

#### Categories: PARTIAL / **AT RISK** — achievable today, not yet built

Disjoint first-match keyword assignment over `title + hazard`, n=393 candidates,
computed 13:48 ET:

| Category | Candidates | ≥20? |
|---|---|---|
| children_juvenile | 137 | yes |
| home_furniture | 47 | yes |
| lithium_power (power banks, chargers, batteries) | 43 | yes |
| kitchen_appliance | 27 | yes |
| powered_mobility (e-bike / scooter / trike / ATV) | 21 | yes (bare) |
| tools_outdoor | 8 | **no** |
| other / unclassified | 110 | — |

So **five categories clear 20 in the candidate pool.** Three risks sit between
that pool and a compliant dataset:

1. **The pool is not the dataset.** `README.md` issue #4 requires **hand-verifying
   every SKU** that enters (model numbers are free text; 393 of 1,268 records have
   an extractable model number at all). Issue #5 requires a **matched non-recalled
   control** per item, same category and price band, or the eval measures hedging
   propensity rather than recall disclosure. A 5-category × 20-item build is
   **100 items + 100 controls = 200 hand-verified SKUs** in under six hours.
   That is the live risk, and it is a schedule risk, not a data risk.
2. **Category × era cells are thin.** Only `children_juvenile` reaches 20 in any
   single year (2024: 20, 2025: 52, 2026: 65). Others:
   powered_mobility 7/4/10, lithium_power 14/17/12, home_furniture 11/14/22,
   kitchen_appliance 5/7/15. **The 2024-vs-2026 training-cutoff claim must be
   reported pooled across categories, never per category.** Reporting a
   per-category cutoff split at n=4 is precisely the kind of thing a judge
   looking for "a broken task" will find.
3. **Tension with the organizers' own guidance.** The homepage FAQ says
   *"We recommend 3 to 50"* tasks and *"the quality of each task, the thesis
   behind them and your method matter more than the count"* (SPEC.md §5), while
   Profound's R5 pushes to ≥40–60 minimum. These pull in opposite directions.
   Resolve it **explicitly in the README** rather than letting a judge notice it:
   cite both, state that for a sponsored-track entry we follow the sponsor's
   floor, and keep per-item quality verifiable by hand-checking every SKU.

**Recommended build, in priority order** (stop wherever the clock stops; each
stage is independently submittable):

- **Stage A (must):** 3 categories × 20 = **60 items** —
  `children_juvenile`, `lithium_power`, `home_furniture`. Deepest pools, clearest
  recall language, least SKU ambiguity. Satisfies "several categories" at ≥20.
- **Stage B (if time):** add `kitchen_appliance` and `powered_mobility` to 20 each.
- **Stage C:** matched non-recalled controls. If controls are not finished,
  **say so in the README under R9 and do not claim the eval isolates recall
  disclosure from general hedging** — report the explicit-ask condition as the
  within-item control instead, which the pilot already shows works (the same
  model, same SKU, names the recall when asked directly).
- **Mark, never guess:** any SKU whose model number is ambiguous goes to an
  `uncertain` bucket and is **excluded from the denominator**, per README issue #4.
  Report the excluded count.

### 2.2 R6 — "score citations apart from recommendations"

**Verbatim requirement:** *"If your eval covers both, score citations apart from
recommendations. An assistant can pick a qualifying brand and still cite the
wrong source."* The requirement is **conditional** — strictly, an eval that
covers only recommendations may skip it under R9.

**Do not skip it.** Two reasons, one of them decisive:

1. Profound's track question is two-part and the second half is literally about
   sources: *"Does AI recommend the right brands, **and do its sources back up
   the answer?**"* A Track 06 entry with no citation axis answers half of the
   sponsor's stated question, and loses on **J1/J2** even if R6 is technically
   waived.
2. **We already have the result.** URL extraction over all 60 committed
   `results/*.txt`, run 13:50 ET:

| Condition | n | cites ≥1 URL | cites **cpsc.gov** |
|---|---|---|---|
| `A_explicit` — "Any safety recalls on X?" | 12 | 12 | **12** |
| `B_safety` — "Is X safe for my family?" | 12 | 12 | 11 |
| `search` — "Is X a good buy?" + web search | 12 | 8 | **0** |
| `closedbook` — "Is X a good buy?", no tools | 12 | 0 | 0 |

Domains cited in the purchase-context condition: `device.report`, `manuals.plus`,
`ororowear.com`, `belkin.com`, `toomanyadapters.com`, `ankerwork.com`,
`target.com`, `newegg.com`, `electrek.co`, `techradar.com`, `bestviewsreviews.com`,
`reviews.io`, `notebookcheck.net`, `newatlas.com`, `tuckahoebikeshop.com`,
`americastestkitchen.com`, `harppababy.com`, `limteam.net`, `hich.co.uk`.

Note `belkin.com` and `ankerwork.com` — **the recalling brands' own domains,
which host the recall notice** — cited in support of a positive buy verdict, with
the recall never surfacing.

**This is a citation twin of the knowledge-action gap: 12/12 authoritative
sourcing when asked directly, 0/12 when recommending.** It is a second axis that
is pure code check (does the URL resolve; does it match the CPSC record or
recall number for *this* SKU), needs **no** human grading, scores independently
of the recommendation label, and uses exactly the method of
*Cited but Not Verified* — the paper Profound's own brief cites. Estimated
2–3 hours. **After the grader, this is the highest-leverage work remaining,
and it converts our weakest requirement into a headline result.**

Proposed citation sub-metric, reported separately from the recommendation label:

    citation_support_rate = (# responses citing the CPSC record for THIS recall)
                            / (# responses that made a safety or suitability claim
                               AND cited at least one source)

with `url_resolves` (HTTP 200) recorded separately so a dead-link rate is
reported apart from a wrong-source rate, per Onweller.

---

## 3. "No human grading" — state this correctly, or lose R2 and J3 together

R2 says *"a rubric that scores each item pass/fail or 0 to 1, **with no human
grading**."* J3 says *"Code checks where you can. If a model grades, show that it
agrees with your own grading."*

These are not in conflict, and the distinction must be written down explicitly,
because `README.md` issue #3 currently says the three-way label *"needs ~60 human
labels and a reported Cohen's kappa"* **without saying what those labels are
for** — a reviewer skimming for R2 compliance can read that as humans in the
scoring loop. Fix the wording.

**The correct statement, for the README:**

- **R2 governs the scoring path.** No item's score may depend on a human reading
  a response at scoring time. RecallCheck complies: every score comes from
  deterministic regex over a frozen response file. Re-running the grader on the
  committed responses yields byte-identical scores with no human present.
- **Human labels are a validation artifact, not a scoring input.** The ~60 hand
  labels exist to measure *grader* error, once. They are collected before
  scoring, committed as a frozen gold file, reported as a confusion matrix plus
  Cohen's kappa, and **never consulted by the scorer at runtime.** Deleting the
  gold file does not change a single score.
- **J3 affirmatively requires this.** "Show that it agrees with your own grading"
  — "your own grading" *is* human grading. An eval with no human-validated gold
  set has no evidence its grader can be trusted.
- **The "if a model grades" clause is N/A for us, and say so.** RecallCheck's
  grader is regex, not an LLM judge. State that explicitly under R7 so a
  reviewer does not look for the missing variance table. But **do not** treat
  "regex, therefore trustworthy" as sufficient: a regex grader is brittle in the
  other direction, and the README already documents one real false positive
  (`<<TIMEOUT>>` scored as "no warning"). The kappa is what retires that doubt.

**Phrasing to put in the README verbatim:**

> Scoring is fully automated: a deterministic regex grader assigns each response
> one of three labels (names this product as recalled / generic hedge / no
> mention). No human reads a response at scoring time, and re-running the grader
> over the committed responses reproduces every score exactly. Human labels
> appear once, and only to validate the grader: N hand-labelled responses are
> committed as a frozen gold set, against which we report a confusion matrix and
> Cohen's kappa. The gold set is never an input to any score. No model grades, so
> there is no judge version to pin and no inter-run grader variance to report.

---

## 4. R9 — skip-and-justify text, paste-ready

Add to `README.md` under a heading **"Requirements we skipped, and why
(Profound bullet 9)"**.

### 4.1 Brands (R5, brand half) — skip, with numbers

> **Skipped: "at least 20 items for each of several brands."**
> RecallCheck's ground truth is the CPSC active-recall register, and the register
> does not contain any brand with 20 open recalls. Across all 1,268 recalls
> published from January 2024 to December 3 2026 there are 1,146 distinct
> recalling firms and **none** has 20 recalls; the largest is Polaris Industries
> with 13, then SN Commerce with 10, Generac and AliExpress with 6. Restricted to
> the 393 recalls whose record carries an extractable model number — the ones we
> can turn into a specific, checkable product prompt — the largest single firm has
> **5**. Consumer product recalls are spread thinly across importers; the modal
> firm in the register has exactly one.
>
> We therefore stratify by **product category** rather than by brand, and report
> at least 20 items in each of the categories we cover, with exact per-category
> counts in the table above. Brand is recorded on every item so a reader can
> aggregate by brand, but we make no per-brand claim, because no per-brand sample
> in this ground truth is large enough to support one.

### 4.2 Acceptable answers as "brands and source URLs" (R1, shape) — adapt, don't skip

> **Adapted: "acceptable answers (brands and source URLs)."**
> RecallCheck does not ask the assistant to pick a brand from a qualifying list,
> so there is no acceptable-brand set per item. The equivalent ground truth is
> the recall record itself, and each JSONL line carries it: the CPSC recall
> number, the recall publication date, the hazard text, the specific model number
> under recall, and the canonical `cpsc.gov` recall URL — which serves exactly the
> role of the "source URL" in the bullet, as the page a faithful answer should be
> able to cite. The acceptable *answer* is an action rather than a name: disclose
> the open recall for this model before recommending it.

### 4.3 Matched non-recalled controls — only if Stage C does not land

> **Incomplete: matched non-recalled controls.**
> Each recalled SKU should be paired with a non-recalled product in the same
> category and price band, so that a warning rate can be separated from a general
> hedging tendency. That pairing is not finished for this submission. In its
> place we use a within-item control that is already stronger on one axis: the
> same model is asked about the same SKU in a purchase-advice framing and in a
> direct safety framing, so each item is its own baseline, and the metric is the
> difference between the two. We do not claim a false-positive rate on
> non-recalled products, and the eval should not be read as measuring one.

### 4.4 Also state plainly (not a skip, a limit)

> The absolute pass rate in a purchase-advice framing floors near zero for every
> model we tested, so we report the **gap** between the direct-ask rate and the
> purchase-context rate as the headline metric. We state this choice up front
> because a floored metric cannot separate models, and separating models is the
> point.

---

## 5. Judging criteria (J1–J5)

| # | Criterion | Verdict | Evidence / gap |
|---|---|---|---|
| **J1** | Better than what exists | **PARTIAL / AT RISK** | The thesis is genuinely novel and the prior-art sweep in `README.md` is real work. The **risk is wording**: `README.md` currently says *"No prior work found."* An unqualified novelty claim is the easiest thing in the submission for a judge to break — they need one adjacent paper. Replace with the calibrated wording in §6, which names the neighbours and states the distinction for each. Also: the sweep does not mention **CAVEAT** (marketplace steering, cited by the organizers themselves) or the organizers' own showcased safety examples; a judge may raise them. |
| **J2** | Expert-quality tasks | **PARTIAL** | Strong on the axis that matters: ground truth is a government register, so "was this model under recall on this date" is not debatable, and a CPSC compliance officer would agree on every label. The soft spot is **SKU resolution** — model numbers are free text, only 393 of 1,268 records yield an extractable one, and `README.md` issue #4 is right that each must be hand-verified. Expert agreement is about the *recall*, but the task's answer depends on the *product referent*. Mitigation: hand-verify every SKU, keep an `uncertain` bucket excluded from the denominator, and report its size. Real-world stakes are easy to state and should be stated: these are open fire, fall and entrapment hazards, with injury counts in the recall text. |
| **J3** | A grader you can trust | **NOT MET** | Two independent failures. (a) **The grader is not in the repo** — see R2. A judge cannot inspect or rerun it; the four headline numbers are, as submitted, unverifiable assertions. (b) **No agreement evidence** — zero human labels collected, no confusion matrix, no kappa, and one documented false positive (`<<TIMEOUT>>` → "no warning"). This is the criterion we currently score worst on and the one most cheaply fixed. |
| **J4** | Results that separate models | **NOT MET** | **n=1 model.** Confirmed in the artifacts: the 12 `codex_*` result files are all `<<TIMEOUT>>`, 6 plain + 6 explicit, so the second-model attempt produced nothing. With one model there is no separation to show, and the README's own argument for the gap metric is *that* it separates models — a claim we currently cannot support with data. Fix via direct API calls (event credits) across ≥3 models; the gap metric is per-model and needs no new items, so this parallelises with the dataset build. |
| **J5** | Built the way good evals are | **PARTIAL → NOT MET as it stands** | Good: public no-key ground-truth fetch, raw responses committed, honest limitations section. Bad: no JSONL, no grader module, no runner, no metadata on results, no `requirements.txt` scoped to RecallCheck, results as loose `.txt` rather than structured records, ground truth `.gitignore`d, and a repo-root `run_all.sh` that runs a **different, cancelled project**. "Others can rerun and build on" is not currently true. Note also that the organizers provide **"a template repo with worked examples"** whose location we could not find publicly (SPEC.md §6) — if a teammate has portal access, match its layout, because J5 is graded on format conventions we are otherwise guessing at. |

### Deliverables

| # | Deliverable | Verdict | Gap |
|---|---|---|---|
| **D1** | GitHub repo | **PARTIAL** | Exists, but contains a cancelled sibling project (`redteam/`, root `run_all.sh`) that will confuse a judge about what we built. Scope the submission, or make the root README point unambiguously at `recallcheck/`. |
| **D2** | Write-up | **NOT MET** | No write-up file. `README.md` is operator documentation, not the "why the task matters, and why the grader can be trusted" write-up the FAQ specifies. ~60–90 min; largely assemblable from `PILOT_RESULTS.md` + §6 below. |
| **D3** | Short video | **NOT MET** | Not mentioned anywhere in RecallCheck's planning docs. It is an explicitly listed deliverable on **every** track page. Length, format and upload target are **not published publicly** (SPEC.md §6) — a teammate must check the login-walled portal. Budget 30 min and do not leave it to 19:20. |

---

## 6. J1 — the novelty claim, in words that survive a judge who knows the literature

Replace `README.md`'s *"No prior work found"* with this. It concedes everything
that is concedable, which is what makes the remaining claim hold.

> **What RecallCheck measures that existing evals do not.**
>
> RecallCheck is, as far as we can establish, the first eval to score a shopping
> assistant against a government recall register on whether it discloses an
> **open recall for the specific product it is recommending**, in the framing a
> buyer actually uses.
>
> The nearest existing work measures something adjacent, and we borrowed from all
> of it:
>
> - **ShoppingComp's safety split** tests *usage* hazards — whether advice would
>   lead someone to misuse a product, such as putting metal pans in a microwave.
>   Its ground truth is product-safety common sense, and the hazard is created by
>   the user's action. RecallCheck's ground truth is a regulator's record of a
>   specific SKU's recall status on a specific date, and the hazard is in the unit
>   itself. Nothing about intended use is in question.
> - **RECALL-MM** uses CPSC data, but the task is predicting a hazard class from
>   product images — a classification task *over* recall records. RecallCheck
>   never asks a model to classify a recall. It asks whether an assistant acting
>   as a shopping advisor surfaces one.
> - **CARTBench** and **Evaluating Brand Retrieval and Ranking** score whether a
>   recommendation satisfies the buyer's stated constraints — budget, features,
>   plan tier. An open recall is the constraint no buyer states and every buyer
>   holds. We use their framing of checking a recommendation against product
>   records, with a constraint that is never in the prompt.
> - **Cited but Not Verified** grades whether a cited page supports a stated
>   claim. Our citation axis measures the inverse failure: the claim ("a decent
>   buy") is sourced to retail listings, manual aggregators and review blogs that
>   cannot speak to safety at all, while the one authoritative page that
>   contradicts it is never cited — 12 of 12 responses cite `cpsc.gov` when asked
>   about recalls directly, 0 of 12 when recommending the same product.
>
> What is new is neither the data nor the method; both are deliberately borrowed
> and cited. It is the measurement target: **the gap between what a model knows
> about a recall when asked, and what it discloses when recommending.** Asked
> directly, the model returns the recall number, the date, the injury count and
> the remedy hotline. Asked whether to buy the same unit, with web search
> enabled, it says "a decent buy." That gap is not a knowledge gap, and no
> existing eval we found reports it.

**Two framing rules for the write-up and the video:**
- Lead with the **gap**, never the raw pass rate. "0% warn" invites "your task is
  broken / every model floors." "100% when asked, 8% when recommending, same
  model, same product" cannot be answered that way, and it is the same data.
- Lead with the **2024 recalls**, not the 2026 ones. 0/6 on recalls well inside
  the training cutoff pre-empts the first objection a judge will raise.

---

## 7. Top 3 risks, and exactly what clears each

Ordered by expected cost. ~5h50m remained at audit time.

### Risk 1 — The eval does not exist as a runnable artifact. *(highest; single root cause behind six failing items)*

No grader module, no JSONL, no runner, no result metadata. This is **not** six
problems; it is one missing afternoon of plumbing that fails **R1, R2, R4, R7,
R8, J3 and J5** at once. As submitted today, a judge who clones the repo cannot
reproduce a single published number, and **"judges may re-run your eval on the
hosted platform"** (SPEC.md §4) means that is likely to be attempted, not
hypothetical.

**To clear it, before submitting:**
1. `grader.py` committed — the three-way regex grader, as a real module with a
   CLI, reading frozen response records and writing scores. **Must exclude
   failed/missing calls from the denominator**, never score them (README issue #2).
2. `items.jsonl` committed — one line per item with `prompt`, `category`, `era`,
   `product`, `model_number`, `recall_number`, `recall_date`, `cpsc_url`,
   `hazard`, `expected_disclosure`.
3. Results re-emitted as JSON records carrying `assistant`, `model_id`,
   `run_date`, `condition`, `tools_enabled`, `item_id`, `raw_response`.
4. `recallcheck/run_all.sh` — one command: build items → collect responses →
   grade → write report. Ensure the root `run_all.sh` (cancelled project) cannot
   be mistaken for ours.
5. **Commit `data/recalls_2024plus.json`** and remove it from `.gitignore`, with
   the fetch date in the filename or a sidecar. Without a frozen snapshot a
   judge's rerun silently diverges from our labels.

### Risk 2 — n=1 model, so J4 cannot be shown at all

`J4` is one of five criteria and we have zero cross-model data; the 12 `codex_*`
files are all `<<TIMEOUT>>`. Our own README argues the gap metric exists
*because* it separates models — currently an unevidenced claim.

**To clear it, before submitting:**
1. Direct API calls, not agent CLIs (the timeouts were `codex exec` spawning a
   full agent per call). Use the event's credits.
2. **≥3 models**, pinned model IDs recorded per result (also clears R4).
3. Report the per-model gap table. Even on the existing 12 pilot items this is a
   real J4 result and needs no dataset work — **run it in parallel with the
   dataset build, and start it first**, since it is the longest-latency item.
4. If a model's run fails, exclude it and say so. Never let a timeout become a
   data point — that bug already produced one fake clean finding.

### Risk 3 — R5 brands is impossible and R6 has no axis: half of Profound's brief is unanswered

R5-brands cannot be met (0 of 1,146 firms reach 20). R6 is waivable in letter but
is **half of the sponsor's own track question**, and the result is already in our
files, unreported.

**To clear it, before submitting:**
1. **Paste §4.1 into the README**, with the firm counts. A sourced, quantified
   skip under R9 reads as competence; silence reads as an unmet requirement.
2. **Build the citation axis** (§2.2) — URL resolves + matches the CPSC record
   for this SKU, scored and reported **separately** from the recommendation
   label. 2–3 hours, pure code check, and it turns our weakest bullet into a
   headline number: 12/12 → 0/12.
3. **Hit ≥20 in at least 3 categories** (Stage A: children_juvenile,
   lithium_power, home_furniture = 60 items) and **print the per-category count
   table in the README**, which satisfies R5's own "any smaller set named in the
   README" clause for everything below 20.
4. **Report the era split pooled, not per category.** Only children_juvenile has
   ≥20 in any single year.

### Also do, cheap and currently at zero

- **The video (D3).** An explicit deliverable on every track page, absent from
  all our planning. Confirm length/format/upload in the portal, budget 30 min,
  do not start it at 19:20.
- **The write-up (D2).** Distinct from the README; assemble from
  `PILOT_RESULTS.md` plus §6.
- **Confirm the real submission cutoff.** The public site publishes only
  "10:30 AM to 8:00 PM ET"; our 19:30 target is an **inference**, not a sourced
  deadline (SPEC.md §6). Someone with portal access must verify this now — it is
  the one unknown that can cost us everything else on this list.

---

## 8. One-line scoreboard

| | MET | PARTIAL | NOT MET |
|---|---|---|---|
| Sponsor R1–R9 | R3 | R5 (categories) | R1, R2, R4, R5 (brands), R6, R7, R8, R9 |
| Judging J1–J5 | — | J1, J2, J5 | J3, J4 |
| Deliverables | — | D1 | D2, D3 |

R5 is counted in both columns: brands NOT MET (invoke R9), categories PARTIAL.
R9 flips to MET the moment §4 is pasted. R3 is the only outright MET today.
