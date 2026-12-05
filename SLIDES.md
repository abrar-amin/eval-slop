# Price of Record — 3 slides for the live final

---

## 1 · AI states the price. Is it the price of record?

- Buyers: assistants with web search answer "what does X cost?" — Profound found the brand's own pricing page first
  in only 12% of 7,600 answers.
- Sellers: agents write quotes, emails and CRM updates — Revenue Bench's best pass rate is 0.31 even with weighted
  scores up to 0.91.
- **Twins:** flip exactly one pricing fact; the right price must flip. A pair passes only if both twins pass.

---

## 2 · One schema, one normalizer, one twin method, one code grader

| Buyer side (Suite B, 86 items) | Seller side (Suite S, 16 tasks) |
|---|---|
| period · tier · team total · no-public-price · best fit | discount approved/declined · monthly/annual · seat tier/minimum · namesake ×2 · deal slips to Q2 |
| receipts: cited page must support that plan + period | ledger: every figure traced; quote = email = CRM = authorized |
| 29/29 deliberately wrong outputs fail · always-same-answer = 50% single / 0% pair · code vs hand labels: TPR/TNR |

---

## 3 · Results

![headline](results/figures/headline_single_vs_pair.png)

- Flip one pricing fact → price stays right in **N%** of buyer-side pairs and **M%** of seller-side pairs (95% CIs).
- One real failing pair from each suite (from RESULTS.md).
- Ask: weekly monitor for Profound; twins inside Revenue Bench for Rox.
