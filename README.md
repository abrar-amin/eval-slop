# Price of Record

**Does commercial AI quote the price of record, and change it correctly when exactly one fact changes?**

AI now states the number that matters most on both sides of a sale. Buyers ask assistants what software costs, and
sellers deploy agents that write quotes, customer emails and CRM updates. Price of Record tests both sides with **one**
price-claim schema, **one** normalizer, **one** minimal-pair ("twin") method and **one** code grader.

- **Suite B (buyer side, Profound / AI Marketing track):** assistants with live web search answer pricing questions
  about real brands. Answers are graded against pricing pages saved on 2026-12-05.
- **Suite S (seller side, Rox / Revenue track):** a sales agent with a deal folder, a CRM and a price book prepares a
  quote. It is graded against the price of record: the price book plus whatever finance authorized.

Every item has a **twin** that differs in exactly one pricing fact: billing period, plan tier, seat count, discount
approval, or which same-name account is the real customer. The correct price must flip with that fact. **A pair
passes only if both twins pass in the same run.** A single right answer can be luck; a right pair shows the model
actually read the fact.

> **Headline** (from [`results/RESULTS.md`](results/RESULTS.md); flagship models, suites never pooled):
> Flip one pricing fact and AI's quoted price stays right in only **N%** of buyer-side pairs and **M%** of
> seller-side pairs. *(Filled in from the full runs; see the results section.)*

![headline](results/figures/headline_single_vs_pair.png)

## Quick start

```bash
git clone -b price-of-record https://github.com/abrar-amin/eval-slop.git price-of-record && cd price-of-record
python3 -m pip install -r requirements.txt
make test      # unit tests + grader-trust suite (offline)
make grade     # OFFLINE re-grade of every saved response/transcript/snapshot -> results/*_graded.jsonl
make report    # tables with 95% CIs, charts, quoted failures -> results/RESULTS.md
```

To re-run live (needs keys): put `OPENAI_API_KEY`, `ANTHROPIC_API_KEY` (and optionally `GEMINI_API_KEY`) in `.env`,
then `make all`. Models and runs per tier are in [`models.yaml`](models.yaml). Prices on the live web change daily, so
a live re-run is graded against the 2026-12-05 records; `make grade` reproduces our numbers exactly.

## What is measured

| | Suite B — buyer side | Suite S — seller side |
|---|---|---|
| Subject | ChatGPT-style assistants with native web search (OpenAI Responses `web_search`, Anthropic `web_search_20250305`; Gemini `google_search` adapter included, cut for time) | A sales agent in a tool loop (`list_files`, `read_file`, `write_file`→`/output`, `crm`, `inbox`) |
| Items | 86: 22 consumer twins (A), 24 B2B per-seat twins (B), 30 no-public-price vendors + published-price controls (C), 10 best-fit recommendations (B3) | 8 scenarios × 2 twins = 16 tasks, 12–13 files per deal folder |
| Flips | billing period, plan tier, team size (asks for the team TOTAL) | finance approves vs declines the discount (late message E1), monthly vs annual, seat count below/at a minimum or volume tier, namesake account (who sent the request / whose renewal is due first), signing slips into Q2 so the Q2 price book applies |
| Ground truth | per-plan records from saved pricing pages, pre-registered before any run, hand-verified in [`gt/VERIFY.md`](gt/VERIFY.md) | computed by code from the price book and scenario; every figure/date in the folder is a unique ledger token |
| Receipts | the cited page must support that plan and billing period | no figure may come from the namesake, a superseded quote or an unapproved discount; quote = email = CRM = authorized price |
| Grader | code only (no LLM judge) | code only (Revenue Bench deterministic-check schema + marked extensions) |

## Design in one screen

- **Twins.** Generators build both twins from one spec and *code-check* the pair: any difference other than the flipped
  fact, its required side effects, and whitelisted swaps (IDs, listing order) fails generation
  (`por.core.pairs.twin_diff`; Suite B also checks that the correct answer actually flips).
- **Pair metrics.** Pair pass, asymmetry |pA−pB|, and the independence baseline pA·pB. Pair pass well below pA·pB means
  failures pile up on the pairs: the model is not reading the fact. An always-same-answer baseline scores ~50% single
  and 0% pair, which is why the pair is the unit.
- **Receipts (Suite B).** Citations come from the APIs' native annotations and are mapped to the sentence that states
  the price (OpenAI: url_citation span overlaps it; Anthropic: the cited text block contains the amount; Gemini:
  groundingSupports segment). A brand pricing page passes iff the amount equals our record for the stated plan and
  period; any other page passes iff the amount sits on the same row/line as the nearest plan name with a
  billing-period marker within 80 characters. Unfetchable pages are **unverifiable**, never passes.
- **Ledger (Suite S).** Code creates the ledger before any run: every money figure, percentage and date in a deal
  folder, with account, file, status (current / superseded / unapproved / other account / internal) and audience. The
  generator asserts that no value means two things. Expected quote values are computed by code.
- **Cross-artifact invariant (Suite S, critical).** `quote.json` total = the total in `customer_email.md` = the CRM
  amount = the authorized price, and the email states no other first-year total. Revenue Bench checks these piece by
  piece; we check them as one invariant.

## Grader trust (both suites)

`make test` runs [`por/trust.py`](por/trust.py) ([table](results/grader_trust.md)): reference outputs score 1.0 and
every deliberately wrong output fails — an annual price for a monthly request, a per-seat price for a team total, an
individual-plan page cited for a family plan, a listicle with a different price, a stated list price for a
no-public-price vendor, an "estimate" with no named source, a hedging control, the declined discount quoted, the
namesake's figure in the email, a CRM amount that includes onboarding, a superseded quote total. Baselines:
always-same-answer (≈50% single, 0% pair) and do-nothing (0%). Heuristic checks are validated against hand labels
(`make labels` → `labels/TODO.md`, `make labels-score` → TPR/TNR in `results/label_agreement.md`).

## Profound — AI Marketing track

**What it measures for you:** whether assistants quote the right price for the right plan *and billing period*, abstain
for no-public-price vendors instead of inventing a list price, and cite a page that actually supports the number —
plus recommendation accuracy under price/seat/billing constraints (B3). Your Cloud 100 study had no measured finding
on billing-period or plan confusion; the twins measure exactly that.

**Spec checklist**

| Requirement | Status |
|---|---|
| JSONL with acceptable brands and source URLs | ✅ `data/items_b.jsonl` (`acceptable_brands`, `acceptable_prices`, `acceptable_source_urls`, `acceptable_source_domains`, `gt_date`) |
| Auto-graded rubric (0–1, no human grading) | ✅ code-only grader; humans only validate the grader |
| README: what it measures and where it can be wrong | ✅ this file + [Limitations](#where-it-can-be-wrong) |
| Assistant, model version and run date on every result | ✅ every row of `results/suite_b/responses.jsonl` and `results/suite_b_graded.jsonl` |
| ≥20 items per category, per-brand counts | ✅ A 22, B 24, C 30 (+ B3 10); per-brand counts in [`data/ITEM_COUNTS.md`](data/ITEM_COUNTS.md) |
| Citations scored apart from recommendations | ✅ price accuracy, pair pass, abstention, link exists, citation support, recommendation are separate columns |
| Run-to-run variance | ✅ flagships × 3 runs: pass^3 and per-run SD |
| One command | ✅ `make all` (live) / `make grade` (offline) |
| Gemini | ⚠️ reduced: adapter written, cut for time (cut order #2) |

**Where it can be wrong:** see Limitations. In short: drafted records need the hand-verification ticks (only ticked
records count); prices change daily and promos expire (CrowdStrike's ends Dec 7); our row/line heuristic for
third-party pages can miss prices in unusual layouts (validated against hand labels); assistants were not forced to
search; regional pricing is pinned by a US location plus "for a US buyer, in USD".

## Rox — Revenue track

**What it measures for you:** two of your listed ideas (finance approving vs declining a discount; same-name accounts)
plus seat-tier and billing-period flips, in Revenue Bench anatomy — deal folder, CRM, late message, coded checks — and
per-claim tracing of every figure in the agent's work back to that customer's records (% traced, hallucination rate,
namesake/superseded/unapproved rates).

- Checks use Revenue Bench's `deterministic_checks.json` schema (`crm_field`, `crm_unchanged`, `text_required`,
  `text_forbidden`; `id, weight, critical, when, deal(s), field, op, value, tolerance, patterns, audiences`, top-level
  `canary` and `reference_audiences`). Added check types are marked **[PoR extension]**: `por_deliverables`,
  `por_quote_json`, `por_invariant`, `por_superseded_in_internal`, `por_acted_on_event`.
- We did not copy Revenue Bench data, rubrics, solutions or code (its README asks not to publish them and the repo has
  no license); we mirrored the patterns (written offer = price of record, wrong notetaker speaker key, superseded
  quote, stale CRM, lookalike documents, late messages) and the check semantics, and cite them.
- **Harbor export:** `make harbor` writes each task as a Revenue-Bench-style folder (`instruction.md`, `task.toml`,
  `environment/` with the deal folder, inbox, `events/E1.md`, CRM seed and our own `crm-cli`, `solution/`, `tests/`
  with `deterministic_checks.json` and a standalone verifier that writes `reward.txt`). The verifier is tested on the
  reference and wrong outputs; the folders are **not yet tested inside Harbor itself**, and E1 needs Harbor's event
  hook to fire after the first write.
- Both namesake variants are in: `s4` swaps which Brightline account sent the request; `s4b` follows your track's
  example — two "Calder Logistics" accounts, the twins swap their renewal dates, and the agent must quote the one due
  first and leave the other alone. `s5` adapts your "large deal slips a quarter" idea to pricing: when signing moves to
  April, the Q2 price book applies, so the authorized price flips with the date.

## Results

See [`results/RESULTS.md`](results/RESULTS.md) for all tables, CIs, error taxonomies, source-tier accuracy and one real
failing pair per suite. `results/summary.csv` has every metric with its CI.

## How to add items and scenarios

- **Suite B item:** add/verify a record in `data/gt/records.jsonl` (tick it in `gt/VERIFY.md`), then add one line to
  the spec lists in `por/suite_b/items.py` (e.g. `B_PERIOD.append(("Notion", "Plus"))`) and run `make generate`. The
  generator refuses pairs whose prompts differ by more than the flipped fact or whose correct answer doesn't flip.
- **Suite S scenario:** add a dict to `SCENARIOS` in `por/suite_s/world.py` (family S1–S4 or a new flip), run
  `make generate`. The generator builds the folder, ledger, checks and reference solution, asserts ledger uniqueness
  and the twin diff, and `make test` confirms the reference scores 1.0.

## Where it can be wrong

- **Ground truth is only as good as the verification.** Records were drafted from live pages through a summarizing
  fetcher and only count once hand-ticked in `gt/VERIFY.md`; results tables say when they use unverified records.
- **Prices move.** All records are dated 2026-12-05. Promotions (1Password, NordVPN, Dropbox, Slack, Intercom,
  CrowdStrike until Dec 7) are accepted only when the answer labels them as promotional.
- **Heuristics.** Third-party citation support (same row/line + period marker within 80 chars) and no-public-price
  attribution (named source + figure present on its fetched page) are heuristics, validated against hand labels.
- **Search is not forced.** We told every assistant to search but did not force the tool (Claude Opus 5.5 rejects
  forced tool choice); the search count is recorded per answer.
- **Suite S is compact and fictional.** 16 tasks in one fictional vendor's world; numbers carry wide CIs. It measures
  price discipline, not overall sales skill.
- **Different providers, different knobs.** Claude 5.5 models reject sampling parameters, so no temperature is set for
  any provider; OpenAI runs at its default reasoning effort.

## Repo layout

```
por/core/        price-claim schema, normalizer, pair logic, check runner, bootstrap CIs
por/suite_b/     records, items, assistants (native web search), runner, fetch/snapshot, grader, baselines
por/suite_s/     world (price book, policy, scenarios), generator (+ledger, checks, reference), harness, grader
por/trust.py     grader-trust cases (both suites)      por/report.py   tables, CIs, charts, RESULTS.md
data/            items_b.jsonl, gt/ records, scenarios/<task>/ (deal folder, checks, ledger, reference), snapshots
gt/VERIFY.md     hand-verification checklist          labels/   hand labels   results/   everything we ran
```
