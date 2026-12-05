# Video script — 90 seconds

**[0:00–0:15] Problem** *(screen: a ChatGPT-style answer quoting a price; then a sales email with a quote)*
"AI now states the number that matters most on both sides of a sale: the price. Buyers ask assistants what software
costs. Sellers let agents write quotes and update the CRM. In Profound's study of 7,600 AI pricing answers, the
company's own pricing page came first only 12% of the time. So: does AI quote the price of record?"

**[0:15–0:35] Method** *(screen: two twin prompts side by side, the flipped word highlighted)*
"Price of Record uses twins. Every question has a twin that differs in exactly one pricing fact — monthly versus
annual, individual versus family, ten seats versus twenty-five, finance approves versus declines the discount, or which
same-name customer sent the request. The right price must flip. A pair passes only if both twins are right in the same
run. Everything is graded by code: buyer answers against pricing pages we saved today, with the cited page checked for
that plan and period; seller agents against a ledger of every figure in the deal folder, and quote = email = CRM."

**[0:35–1:00] Headline chart** *(screen: results/figures/headline_single_vs_pair.png)*
"Flip one pricing fact and AI's quoted price stays right in only N percent of buyer-side pairs and M percent of
seller-side pairs. Blue is how often a single twin is right; orange is how often both are. The gap is the point: a
model that always gives the same answer scores fifty percent on singles and zero on pairs."

**[1:00–1:20] Two real failing pairs** *(screen: the two quotes from results/RESULTS.md)*
"Buyer side: [model] got [twin A] right, then gave the same [price] when we only changed [fact]. Seller side: [model]
[e.g. sent the customer the declined 20 percent discount / quoted the namesake's total], so the email and the CRM
disagree with what finance authorized."

**[1:20–1:30] The ask**
"Profound: run this weekly as a pricing-accuracy monitor. Rox: it already speaks Revenue Bench's check schema — let's
add twins to Revenue Bench. Repo and one-command re-grade are in the description."

*(Fill N, M and the two failures from results/RESULTS.md after `make report`.)*
