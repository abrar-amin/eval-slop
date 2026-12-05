# Fact check: sources for the hackathon write-up

Checked Sat Dec 5 2026 using WebSearch and WebFetch only. Statuses: VERIFIED / WRONG / NOT FOUND / PARTIAL (the number is right but the claim needs a caveat).
Excerpts are verbatim as WebFetch returned them. WebFetch runs pages through a summarizer, so spot-check any quote that appears on a slide before you use it.

## 1. Growth Unhinged: AI pricing visibility (Profound data)

| Claim | Status | Correct value / nuance | URL | Excerpt |
|---|---|---|---|---|
| About 7,600 AI answers about Cloud 100 companies' pricing | VERIFIED | 7,600 in the intro. The 46% calculation uses a denominator of 7,675. | https://www.growthunhinged.com/p/ai-pricing-visibility-data | "We tested 7,600 AI responses to pricing queries across the Cloud 100, a list of the top private cloud companies" |
| 6 engines, Jul 29 to Aug 10 2026 | VERIFIED | The six engines are ChatGPT, Google AI Mode, Google AI Overviews, Gemini, Copilot and Perplexity. | same | "this data was collected July 29 to August 10, 2026." / "The research tracked differences across six AI engines" |
| Company pricing pages appeared in 46% of answers | VERIFIED | 3,532 of 7,675 | same | "Company-owned pricing pages appeared somewhere in 3,532 of 7,675 responses – 46% of all AI responses." |
| ...but were cited first in only 12% | VERIFIED | The source says "appeared first". | same | "But company-owned pricing pages only appeared *first* in 12% of the responses!" |
| Vendr 18.7%, Reddit 18.6%, G2 15.9% | VERIFIED | The units differ: Vendr and Reddit are "% of runs", G2 is "% of responses". | same | "The most-cited was Vendr (18.7% of runs)" / "Reddit, cited in 18.6% of runs" / "G2 came in third, appearing in 15.9% of responses." |
| A vertical-AI company with no public pricing page was quoted at "$100 to $2,400 per user per month" | VERIFIED | The source calls it a "vertical AI unicorn" and adds "a 24x difference for the same product!" | same | "ranges from roughly $100 to $2,400 per user per month depending on platform and scenario" |
| 10 pricing pages hid at least 40% of their content from bots | VERIFIED | The source says "body content". | same | "10 pricing pages hid at least 40% of body content from bots" |
| Any finding on billing-period or plan confusion | NOT FOUND (as a measured finding) | There is no measured result on confusing monthly with annual billing or one plan with another. The only related line is general and attributed to Profound data. The Calendly "billed annually" passage is an example, and the Plaid "billing docs cited in 70%" figure is about citations, not confusion. | same | "AI gets pricing and billing information wrong more than any other topic" |

Authors: Kyle Poyar and Nikolas Laskaris, published Sep 2 2026.

## 2. Rox Revenue Bench, plus Rox's hackathon track

| Claim | Status | Correct value / nuance | URL | Excerpt |
|---|---|---|---|---|
| Revenue Bench is by Rox and Snorkel AI | VERIFIED | Snorkel designed and built it, in collaboration with Rox. | https://www.rox.com/articles/revenue-bench | "Snorkel AI designed and built the benchmark in collaboration with industry experts and Rox." |
| 49 models x 3 runs on 36 tasks | VERIFIED | The tasks cover four roles: AE, SDR, Sales Manager and RevOps. | same | "We ran 49 models on all 36 tasks, three runs each." |
| Best pass rate is 0.31 (GPT-6 Astra) | VERIFIED | Opus 5.5 is second at 0.30. | same | "But the best pass rate is 0.31, from GPT-6 Astra, with Opus 5.5 close behind at 0.30." |
| Weighted scores reach 0.91 | VERIFIED | The page does not name the model that scored 0.91. | same | "The strongest models score as high as 0.91 on weighted score, so they get most of each task right." |
| On RevOps/SDR tasks, 35 of 49 models pass no runs | VERIFIED | "Those tasks" refers to RevOps and SDR, per the sentence before. Gemini 4 Neon is the only model above 6.5%, at 17%. | same | "On those tasks, only one model, Gemini 4 Neon, passes more than 6.5% of its runs (17%), and 35 of 49 models pass none." |
| Rox's hackathon track asks are public | VERIFIED | They are on the hackathon site, not on rox.com. The article (dated Dec 3 2026) does not mention the hackathon. | https://frontieraievals.com/tracks/revenue | "Its new benchmark, Revenue Bench, gives agents a deal folder and a CRM, then grades the work they leave behind." |
| Ask: claims traceable to customer records | VERIFIED | The ask is to trace each claim to a meeting with that customer. | same | "For a call brief, can you trace each claim back to a meeting with that customer?" |
| Ask: extend a published task | VERIFIED | The task is the Revenue Bench pipeline-coverage task. | same | "One Revenue Bench task asks whether the sales team has enough deals in the pipeline for next quarter." |
| Ask: move a large deal into the next quarter | VERIFIED | The move happens partway through the task. The check is whether the agent updates both its workbook and its advice. | same | "Try moving a large deal into the following quarter halfway through the task." |
| Ask: finance approves vs declines a discount | VERIFIED | Run two versions of the same deal and check the email, quote and CRM against the authorized price. | same | "Finance approves a discount in one and declines it in the other." |
| Ask: same-name accounts | VERIFIED | The two accounts have different renewal dates. The agent must act on the one due first and leave the other alone. | same | "Can the agent tell two accounts apart when they share a name?" |
| (extra) Grader structure | VERIFIED | Each task has a deal folder, a CRM, a reference solution and a grader. The grader checks the agent's files and its CRM changes. | same | "A failed critical check can zero the whole run." |

## 3. CostBench (Gemini 2.5 Flash grounded, Jul 2026)

| Claim | Status | Correct value / nuance | URL | Excerpt |
|---|---|---|---|---|
| Gemini 2.5 Flash grounded, Jul 2026 | VERIFIED | Sampled Jul 12 and 13 2026, published Jul 13 2026 by the CostBench Research Team. The model is gemini-2.5-flash with Google Search retrieval. | https://www.costbench.com/ai-retrieval-index/accuracy-study/ | "sampled 2026-07-12 and 2026-07-13." |
| Single monthly price right in 89 of 110 | VERIFIED | That is 81%. The corpus is 220 rows: 110 products with 2 questions each. | same | "the grounded model matched our record 81% of the time (89 / 110 products)." |
| Team-of-25 total right in 37 of 110 | VERIFIED | That is 34%. | same | "it matched only 34% of the time (37 / 110)." |

## 4. Omnius: ChatGPT quoting prices for contact-sales vendors

| Claim | Status | Correct value / nuance | URL | Excerpt |
|---|---|---|---|---|
| ChatGPT gave a figure for contact-sales vendors in 38 of 49 answers | VERIFIED | The source says "vendors with no price on their own websites": 10 vendors, direct answers only. | https://www.omnius.so/research/chatgpt-quoted-prices-for-vendors-that-hide-them | "ChatGPT priced 10 vendors with no price on their own websites in about 4 in 5 direct answers (38 of 49)." |
| Dated "Oct 2026" | PARTIAL | The study ran Oct 20 to 21 2026 but was **published Nov 10 2026**. Cite it as "run Oct 2026, published Nov 2026". | same | "run October 20 and 21, 2026." |

Scope: ChatGPT only, 20 vendors in AI customer service, 300 prompts. The page's own limitations section says: "One engine, one niche, one run location, two days, and model settings not recorded."

## 5. arXiv 2605.06635 "Cited but Not Verified"

| Claim | Status | Correct value / nuance | URL | Excerpt |
|---|---|---|---|---|
| Links worked more than 94% of the time | VERIFIED (with caveat) | The figure applies to "the strongest frontier models", not to every model. Relevance was above 80%. | https://arxiv.org/abs/2605.06635 | "even the strongest frontier models maintain link validity above 94% and relevance above 80%" |
| Factual accuracy 39 to 77% | VERIFIED | | same | "achieve only 39-77% factual accuracy" |
| LLM-judged | VERIFIED | The judges were calibrated through human review. | same | "rubric-based LLM-as-a-judge evaluators calibrated through human review" |

Authors: Onweller, Lumer, Huber, Ramchandani, Subbiah and Feld. Submitted May 7 2026. Full title: "Cited but Not Verified: Parsing and Evaluating Source Attribution in LLM Deep Research Agents".

## 6. arXiv 2609.16304 (Malthouse et al.)

| Claim | Status | Correct value / nuance | URL | Excerpt |
|---|---|---|---|---|
| Measures brand prominence only | VERIFIED (abstract level) | It measures brand **prevalence and prominence** with BRP@k and MRR@k, across 6 LLMs and 5 product categories. The abstract says nothing about whether claims or prices are accurate. Title: "Evaluating Brand Retrieval and Ranking in Large Language Model Recommendations". Submitted Sep 14 2026. | https://arxiv.org/abs/2609.16304 | "estimates recommendation prevalence and prominence through repeated sampling" / "Brand Recommendation Probability (BRP@$k$) and Mean Reciprocal Rank (MRR@$k$)" |

## 7. CRMArena-Pro (arXiv 2505.18878)

| Claim | Status | Correct value / nuance | URL | Excerpt |
|---|---|---|---|---|
| Includes CPQ / quote tasks | VERIFIED | Three CPQ tasks sit under the Policy Compliance skill: Quote Approval, Invalid Configuration Identification and Solution Violation Identification. | https://arxiv.org/abs/2505.18878 | "nineteen expert-validated tasks across sales, service, and 'configure, price, and quote' processes" |
| How the CPQ tasks are scored | PARTIAL / NOT FOUND per task | The reward is binary (0 or 1) task completion. Exact match is used for precise answers, F1 for generated text, and an LLM judge only for confidentiality checks. The paper does **not** say which metric the CPQ tasks use. They have identifiable answers, so exact match is likely, but that is unconfirmed. The HF dataset has a `reward_metric` field with 3 values, but the preview shows only lead_qualification (exact_match). | https://arxiv.org/html/2505.18878 | "Exact match is used for tasks requiring precise, identifiable answers" |

## 8. SnorkelRevOps leaderboard

| Claim | Status | Correct value / nuance | URL | Excerpt |
|---|---|---|---|---|
| What it measures | VERIFIED | It measures whether agents can do cross-system B2B SaaS revenue work and leave the systems in the correct state: forecasting, pricing/deal desk, territory and compensation, renewals, and reconciliation. Scored as Pass@1 and Pass@5. The top Pass@1 is about 18% (Gemini 4 Argon 18.4%). | https://snorkel.ai/leaderboard/snorkel-revops | "SnorkelRevOps tests whether AI agents can reconcile revenue systems, enforce commercial controls," / "Task correctness is gated on both the final answer and the required environment state." |

## 9. Moffatt v. Air Canada, 2024 BCCRT 149

| Claim | Status | Correct value / nuance | URL | Excerpt |
|---|---|---|---|---|
| One-line summary | VERIFIED | Decided Feb 14 2024. BC's Civil Resolution Tribunal held Air Canada liable for its chatbot's wrong advice on bereavement fares and ordered it to pay $812.02 in total ($650.88 damages, plus interest and fees). | https://decisions.civilresolutionbc.ca/crt/crtd/en/525448/1/document.do | "It should be obvious to Air Canada that it is responsible for all the information on its website." / "It makes no difference whether the information comes from a static page or a chatbot." (para. 27) |

## 10. Frontier AI Evals Hackathon at Cornell (Dec 5 2026)

| Claim | Status | Correct value / nuance | URL | Excerpt |
|---|---|---|---|---|
| A public page exists | VERIFIED | Sat Dec 5 2026, 10:30 AM to 8:00 PM ET, Cornell, Ithaca. Run by the Cornell Frontier AI Evals Team. Teams of 1 to 4. Applications were due Dec 2. Prizes total $80K+. | https://frontieraievals.com (also https://luma.com/6r5a6x41) | (title) "Frontier AI Evals Hackathon at Cornell" |
| Tracks include Profound "AI marketing" and Rox "Revenue" | VERIFIED | The site lists 8 tracks: Voice, Coding, Design, Consumer AI safety, Systems, AI marketing, Revenue and Open. The sponsor is named on the track pages: Profound for marketing, Rox for revenue. The Luma page lists only 5 tracks, marked "subject to change". | https://frontieraievals.com/tracks/marketing , https://frontieraievals.com/tracks/revenue | "Does AI recommend the right brands, and do its sources back up the answer?" / "Sales agents that write a confident brief about the wrong account." |
| Profound track asks | VERIFIED | Two measures: whether the assistant recommends the right brands (checked against a ground-truth list) and whether each citation is faithful. One idea: ask for a price and its source, then save the passage that gives the price, plan and billing period. Starting points: Malthouse et al., Dai et al. (CARTBench) and Onweller et al. | https://frontieraievals.com/tracks/marketing | "Does each cited URL exist and actually support the claim?" |
| Profound track format requirements | VERIFIED | A JSONL dataset (prompt, category, acceptable brands and URLs). Rubric scoring, pass/fail or 0 to 1, with no human grading. A README on what the eval measures and where it can be wrong. Assistant, model version and run date on every result. At least 20 items per category. Citation scores reported separately from recommendation scores. If a model grades, fix its version and settings and report run-to-run variance. One command runs the whole eval. A requirement may be skipped if the README explains why. | same | (requirements are summarized; no single quote) |
| Rox track asks | VERIFIED | See claim 2 above. | https://frontieraievals.com/tracks/revenue | |
| Submission requirements | VERIFIED | Tasks, graders and a short write-up, plus a GitHub repo, write-up and short video for judging. No separate submission deadline is stated. | https://frontieraievals.com | "Submit your tasks, graders, and a short write-up." |
| Hosted eval platform / template format | PARTIAL | The site promises a hosted platform and a template repo but names neither and gives no file format. The /examples page names Vals AI's **Valkyrie**, but those examples come from a different Vals AI hackathon. Vals AI sponsors this event, so Valkyrie is probably the platform, but that is unconfirmed. | https://frontieraievals.com , https://frontieraievals.com/examples | "A hosted eval platform to run and score your tasks" / "A template repo with worked examples" |
| Judging | VERIFIED | Five criteria. Judges may re-run evals on the hosted platform. Finalists present live, and track and overall winners are announced at the close. | https://frontieraievals.com/#faq | "Better than what exists," "Expert-quality tasks," "A grader you can trust," "Results that separate models," "Built the way good evals are." |
| One project can enter multiple tracks | NOT FOUND | Neither the main page, the FAQ, the track pages nor Luma says. | https://frontieraievals.com/#faq | "Pick a track, or bring your own domain to Open." |

## Notes

- **Nothing checked is WRONG.** Four claims need caveats:
  - Omnius was **published Nov 10 2026**. Only the data is from Oct 20 to 21.
  - In "Cited but Not Verified", >94% is link validity for **the strongest frontier models**, not all models.
  - CRMArena-Pro does not say which metric scores its CPQ tasks. Say "binary task completion; exact match for precise answers" rather than naming the CPQ metric.
  - The Malthouse paper's "prominence only" holds at the abstract level. The full paper was not read.
- **NOT FOUND:**
  - (a) Growth Unhinged has no measured finding on billing-period or plan confusion. This is a gap the project can fill, and Profound's own track asks for the "price, plan, and billing period" passage to be saved.
  - (b) No hackathon page says whether one project can enter multiple tracks. Ask an organizer on site.
  - (c) The hackathon never names its eval platform or template format. Valkyrie is likely but unconfirmed.
- **Wording to fix:**
  - Growth Unhinged counts Vendr and Reddit as "% of runs" and G2 as "% of responses". The write-up should not treat these as one unit.
  - The 46% uses a denominator of 7,675, not 7,600.
- **Moffatt** was decided by a **tribunal** (the BC Civil Resolution Tribunal), not a court. Avoid calling it a "court ruling".
- **Profound's marketing-track requirements** (JSONL, rubric 0 to 1 with no human grading, model version and run date on every result, ≥20 items per category, citation scores separate, one command) work as a compliance checklist for the submission.
- WebFetch served some pages from cached copies (Rox and SnorkelRevOps cached Dec 4 to 5; the arXiv abstracts cached Oct 7 2026). The hackathon pages were cached on Dec 5 2026.
