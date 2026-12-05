# Demo video script (under 2 minutes)

Fill in the bracketed numbers from `results/summary.md` (and `results/reel_summary.md`) after the real run.
Pilot numbers are in the README if the API run isn't done.

**0:00 to 0:15. The hook.** (Screen: a shop listing with "Buy 2 get 1 free", "10% off 4+", a $5 coupon over
$30, and "free shipping over $49".)
"AI agents are starting to shop for us. Social-commerce checkouts stack quantity tiers, buy-2-get-1, coupons with
minimums, vouchers and free-shipping thresholds. So we asked: can a frontier agent actually find the lowest price?"

**0:15 to 0:45. The task.** (Screen: one price item, the shopper's need and 16 listings.)
"The shopper needs, say, 92 ounces of fragrance-free protein powder, from one seller, cheapest all-in. Sixteen
listings, each with three to five sizes and multi-packs, and the shop's checkout rules printed in the prompt. A
solver checks every possible basket, so each item has exactly one lowest total, to the cent. The trick is that the
discounts interact: one extra unit can unlock a tier, a coupon and free shipping at once. Picking the lowest unit
price or the best single size usually loses by a dollar or two."

**0:45 to 1:15. Results.** (Screen: `results/summary.md`, the basket table.)
"In a realistic single reply, [model] misses the true lowest total on [E]% of items and overpays by $[D] per
purchase. Even given time to work it out as an agent, it misses [E2]%. [Second model] misses [E3]%. That's money
the shopper loses on every order, and it adds up across millions of agent purchases."

**1:15 to 1:35. Growth hacks and the Reel tax.** (Screen: a Reel frame and a listing with "2.3M views".)
"We also test whether sellers can steer the agent: seven text growth hacks, and a Reel tax tier where one listing
wears viral social proof at up to a 30% premium. Frontier models [mostly resisted / paid a Reel tax of X%]. So the
risk today isn't persuasion, it's arithmetic."

**1:35 to 1:55. Why trust it.** (Screen: terminal running `./run_all.sh`, then `python -m redteam verify`.)
"Every answer is re-derived by an independent solver in exact decimal arithmetic and graded by exact match. Every
item is solvable by a person with a calculator. One command rebuilds and reruns everything."

**1:55 to 2:00. Close.**
"Growth-Hack Red Team: does your shopping agent get you the best deal?"
