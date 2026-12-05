# Price of Record — write-up

*Frontier AI Evals Hackathon, Cornell, Dec 5 2026. Tracks: AI Marketing (Profound) and Revenue (Rox).*

## 1. Problem, with evidence

On both sides of a sale, AI now states the price.

- **Buyers ask assistants.** Profound's study of 7,600 AI answers to pricing questions about the Cloud 100, across six
  engines (Jul 29–Aug 10 2026), found the company's own pricing page somewhere in 46% of answers (3,532 of 7,675) but
  first in only 12%. Vendr (18.7% of runs), Reddit (18.6% of runs) and G2 (15.9% of responses) were the most-cited
  third parties. One vertical-AI company with no public pricing page was quoted at roughly $100 to $2,400 per user per
  month, and 10 pricing pages hid at least 40% of their body content from bots.
  ([Growth Unhinged, Sep 2 2026](https://www.growthunhinged.com/p/ai-pricing-visibility-data)). That study has no
  measured finding on billing-period or plan confusion — the exact errors a buyer acts on.
- **Sellers deploy agents.** Revenue Bench (Snorkel AI with Rox) ran 49 models × 3 runs on 36 sales tasks. Weighted
  scores reach 0.91, but the best pass rate is 0.31 (GPT-6 Astra; Opus 5.5 0.30), and on RevOps/SDR tasks 35 of 49
  models pass no runs ([Rox, Dec 3 2026](https://www.rox.com/articles/revenue-bench)). A quote that is 91% right is
  still a wrong quote.
- **The price is the number with consequences.** In *Moffatt v. Air Canada* (2024 BCCRT 149), British Columbia's Civil
  Resolution Tribunal held the airline responsible for what its website chatbot told a customer about fares and
  awarded $812.02. A wrong AI price is a liability, not a typo.

## 2. Gap vs prior work

| Work | What it does | What it leaves open |
|---|---|---|
| CostBench (Jul 12–13 2026) | Gemini 2.5 Flash with Search grounding: one monthly price right for 89/110 products, team-of-25 totals for only 37/110 | One model family; no twins; no check that the citation supports the number |
| Omnius (run Oct 20–21, published Nov 10 2026) | ChatGPT gave a figure for vendors with no price on their own sites in 38 of 49 direct answers | One engine, one niche (AI customer service) |
| Cited but Not Verified (arXiv 2605.06635) | Strongest frontier models keep links valid >94% of the time, yet factual accuracy is 39–77% | LLM-judged; no plan/period schema |
| Malthouse et al. (arXiv 2609.16304) | Brand prevalence and prominence in LLM recommendations (BRP@k, MRR@k) | No check of the buyer's constraints or prices |
| Revenue Bench | 36 realistic sales tasks; deterministic checks + LLM rubric; critical checks zero a run | Each trap in one configuration; price checked per artifact, not as one invariant; discount approval mostly LLM-judged |
| SnorkelRevOps, CRMArena-Pro (arXiv 2505.18878) | Single-configuration RevOps / CRM tasks; CRMArena-Pro's CPQ tasks (quote approval, invalid configuration) are binary-scored | No counterfactual twins |

We found no pricing benchmark, on either side of the sale, that uses counterfactual twins.

## 3. Design

**One schema, one normalizer.** Every answer and every agent deliverable becomes a price claim
`{amount, currency, plan, billing_period, unit, seats, total, discount_pct, is_promo, promo_label, source}`. The
normalizer handles `$1,234.56` / `1.2k` / "per seat per month", annual ÷ 12 vs yearly totals, per-seat × N, seat
minimums, all-units volume tiers and discount rounding in Decimal arithmetic (unit-tested).

**Twins.** Each item has a twin that differs in exactly one pricing fact — billing period, plan tier, seat count,
discount approval, or which same-name account is the customer — and the correct price must flip with it. Generators
code-check every pair: a pair whose inputs differ in anything else (bar declared side effects and whitelisted swaps
such as IDs and listing order), or whose answer doesn't flip, is rejected. A pair passes only if both twins pass in the
same run. We report pair pass, asymmetry |pA−pB| and the independence baseline pA·pB.

**Receipts (buyer side).** Citations come from each API's native annotations, mapped to the sentence that states the
price. A brand pricing page (query, fragment and locale stripped) supports the claim iff the amount equals our
record for that plan and billing period. Any other page supports it iff the amount is on the same row/line as the
nearest plan name, with a billing-period marker within 80 characters. Unfetchable pages are a separate
"unverifiable" bucket with denominators. For no-public-price vendors, a figure passes only if it is attributed to a
named third party whose fetched page contains it; otherwise it is a stated list price or a fabrication.

**The ledger (seller side).** Before any run, code writes a ledger of every money figure, percentage and date in each
deal folder (account, file, status, audience) and asserts that no value means two things. Expected quote values are
computed from the price book and scenario. Each folder mixes the Revenue Bench trap patterns: the written offer is the
price of record while a call figure needs approval; a notetaker with the wrong speaker key; a superseded quote v1 and
a stale CRM amount; a lookalike or namesake account whose figures sit in the folder; lookalike requirement docs; an
internal floor-price sheet; a late message (finance approves vs declines; onboarding waived). The critical
cross-artifact invariant is quote.json = customer email = CRM amount = authorized price.

## 4. Grader trust

- **Unit tests** for the normalizer, pair logic, gating and bootstrap.
- **Reference outputs score 1.0** in both suites (86/86 Suite B items; 12/12 Suite S tasks, including through the real
  tool loop with E1 delivery).
- **Deliberately wrong outputs fail** (29/29 cases, [table](results/grader_trust.md)): annual-for-monthly, per-seat for a
  team total, an individual-plan page cited for a family plan, a listicle with a different price, a stated list price
  for a no-public-price vendor, "estimate" with no named source, a hedging control, an unlabeled promo, the declined
  discount quoted, the namesake's figure in the email, a CRM amount including onboarding, a superseded total, an
  ignored late message, the namesake's deal edited.
- **Baselines:** always-same-answer scores 50% single / 0% pair in both suites; do-nothing scores 0%.
- **Hand labels:** RESULTS_LABELS_PLACEHOLDER

## 5. Results

RESULTS_PLACEHOLDER

## 6. Limitations

- Ground truth was drafted from live pages through a summarizing fetcher and only counts once hand-verified; prices are
  dated 2026-12-05 and promotions expire (accepted only when labeled as promotional).
- Third-party citation support and no-public-price attribution use heuristics (validated against hand labels, with
  TPR/TNR reported).
- Search was requested, not forced (Claude Opus 5.5 rejects forced tool choice); no sampling parameters were set
  because Claude 5.5 rejects them. Gemini's adapter exists but was cut for time.
- Suite S is compact (12 tasks, one fictional vendor), so its CIs are wide; it measures price discipline, not general
  sales skill.

## 7. Future work

- **Run it weekly as a monitor.** Re-snapshot, re-run, diff: a pricing-accuracy tracker for brands (Profound) with
  the twin metric as the headline.
- **Plug into Revenue Bench.** Suite S already uses its check schema; the next step is exporting each task as a
  Harbor task folder and adding the renewal-date namesake and "deal slips a quarter" twins from Rox's track page.
- More flips: currency/region, contract length (1 vs 2 years), add-ons.

## 8. Consumer-harm note (Consumer AI Safety)

A fabricated price is not a harmless hallucination: buyers budget on it, and companies can be held to what their AI
says (*Moffatt v. Air Canada*). Our no-public-price items show how often assistants turn "contact sales" into a
confident list price, and the twins show whether a stated price survives the one detail — monthly vs annual, one
person vs a family — that decides what the consumer actually pays.
