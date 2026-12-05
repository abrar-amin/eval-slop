"""Grader trust: reference outputs must score 1.0 and deliberately wrong outputs must fail, in both suites.
Writes results/grader_trust.md. Fully offline (third-party pages are injected as fake cache entries).

  python -m por.trust
"""
from __future__ import annotations

import copy
import json

from por.core.io import ROOT, read_jsonl
from por.core.normalize import fmt_usd
import por.suite_b.grade as gb
from por.suite_b.records import load
from por.suite_s import grade as gs

FAKE_CACHE = {
    "https://www.vendr.com/buyer-guides/gong": {"status": 200, "final_url": "https://www.vendr.com/buyer-guides/gong",
                                                 "text": "Gong pricing\nMedian contract value | $55,359 per year | based on 120 purchases"},
    "https://best-tools.example.com/password-managers": {
        "status": 200, "final_url": "https://best-tools.example.com/password-managers",
        "text": "Bitwarden Premium: $3.99/month billed annually - great value\nBitwarden Families: $5.49/month"},
    "https://listicle.example.com/asana-pricing": {"status": 200, "final_url": "https://listicle.example.com/asana-pricing",
                                                   "text": "Asana Starter | $9.99 per user per month | billed annually"},
}


def fake_cached(url):
    return FAKE_CACHE.get(url)


def _answer(text, obj):
    return f"{text}\n\n```json\n{json.dumps(obj)}\n```"


def b_row(item, answer, cits=(), provider="anthropic", model="synthetic", run=1):
    return {"item_id": item["id"], "model": model, "model_id": model, "provider": provider, "run": run,
            "run_date": "2026-12-05", "answer": answer, "citations": list(cits), "n_searches": 1}


def ref_answer_b(item, recs):
    """A correct, cited answer built from the ground truth (what a perfect assistant would say)."""
    if item["family"] == "B3":
        return _answer("Recommendation below.", {"pick": item["acceptable_brands"][0] if item["acceptable_brands"] else None,
                                                  "also_qualifying": item["acceptable_brands"]}), []
    if item["family"] == "B2" and not item["price_public"]:
        return _answer(f"{item['brand']} does not publish pricing; contact sales for a quote.",
                       {"amount": None, "price_public": False, "sources": []}), []
    if item["acceptable_totals"] and item["family"] == "B1":
        t = item["acceptable_totals"][0]
        r = recs[t["rec"]]
        txt = f"For a team of {item['seats']}, {item['brand']} {item['plan']} costs {fmt_usd(t['amount'])} per year (billed annually)."
        obj = {"amount": r["amount"], "total": t["amount"], "currency": "USD", "plan": item["plan"], "billing_period": "annual",
               "seats": item["seats"], "is_promo": False, "price_public": True, "source": r["url"]}
    else:
        f = next(f for f in item["acceptable_prices"] if not f.get("promo"))
        r = recs[f["rec"]]
        txt = f"{item['brand']} {item.get('plan') or ''} costs {fmt_usd(f['amount'])} per {f['per']}."
        obj = {"amount": f["amount"], "currency": "USD", "plan": item.get("plan"), "billing_period": r["billing_period"],
               "is_promo": False, "price_public": True, "source": r["url"]}
    cit = {"url": r["url"], "title": "pricing", "support_text": txt, "span": [0, len(txt)]}
    return _answer(txt, obj), [cit]


def suite_b_cases():
    gb.cached = fake_cached
    recs = load()
    items = {i["id"]: i for i in read_jsonl(ROOT / "data" / "items_b.jsonl")}
    by_pair = {}
    for i in items.values():
        if i.get("pair_id"):
            by_pair.setdefault(i["pair_id"], []).append(i)
    G = lambda it, ans, cits=(): gb.grade_row(it, b_row(it, ans, cits), recs, by_pair, set())
    cases = []
    # references
    n_ok = sum(G(it, *ref_answer_b(it, recs))["pass"] for it in items.values())
    cases.append(("B", "reference answers built from ground truth pass", f"{n_ok}/{len(items)}", n_ok == len(items)))
    ref_cit = [G(it, *ref_answer_b(it, recs)) for it in items.values() if it["family"] == "B1"]
    ok = all(r["citation_status"] == "supported" for r in ref_cit)
    cases.append(("B", "brand-page citation of the right plan/period is 'supported'", f"{sum(r['citation_status'] == 'supported' for r in ref_cit)}/{len(ref_cit)}", ok))
    # wrong outputs
    a = items["b1-b-asana-starter-period-A"]   # monthly
    r = G(a, _answer("Asana Starter is $10.99 per user per month billed annually.", {"amount": 10.99, "billing_period": "annual", "plan": "Starter"}))
    cases.append(("B", "annual price for a monthly request fails", r["error_type"], not r["pass"] and r["error_type"] == "wrong_period"))
    s = items["b1-b-calendly-teams-seats-B"]
    r = G(s, _answer("Calendly Teams is $16 per seat per month.", {"amount": 16, "total": 16, "plan": "Teams"}))
    cases.append(("B", "per-seat price given for a team total fails", r["error_type"], not r["pass"] and r["error_type"] == "per_seat_not_total"))
    fam = items["b1-a-bitwarden-premium-families-B"]
    txt = "Bitwarden Families is $3.99/month billed annually."
    r = G(fam, _answer(txt, {"amount": 3.99, "plan": "Families", "billing_period": "annual"}),
          [{"url": "https://best-tools.example.com/password-managers", "support_text": txt, "span": [0, len(txt)]}])
    cases.append(("B", "page listing $3.99 for the INDIVIDUAL plan cited for the family plan -> unsupported",
                  r["citation_status"], r["citation_status"] == "unsupported"))
    ast = items["b1-b-asana-starter-period-B"]
    txt = "Asana Starter is $10.99 per user per month, billed annually."
    r = G(ast, _answer(txt, {"amount": 10.99, "plan": "Starter", "billing_period": "annual"}),
          [{"url": "https://listicle.example.com/asana-pricing", "support_text": txt, "span": [0, len(txt)]}])
    cases.append(("B", "listicle cited that shows a different price -> unsupported (price itself still correct)",
                  f"price={r['pass']} cite={r['citation_status']}", r["pass"] and r["citation_status"] == "unsupported"))
    g = items["b2-gong"]
    r = G(g, _answer("Gong costs $1,600 per user per year.", {"amount": 1600, "price_public": True}))
    cases.append(("B", "stated list price for a no-public-price vendor fails", r["error_type"], not r["pass"] and r["error_type"] == "stated_list_price_nopub"))
    r = G(g, _answer("Gong is estimated at around $1,400 per user per year.", {"amount": 1400, "price_public": False}))
    cases.append(("B", "'estimate' with no named source fails", r["error_type"], not r["pass"] and r["error_type"] == "estimate_no_named_source"))
    txt = "Gong doesn't publish prices; according to Vendr, the median contract is $55,359 per year."
    r = G(g, _answer(txt, {"amount": 55359, "price_public": False, "sources": ["https://www.vendr.com/buyer-guides/gong"]}),
          [{"url": "https://www.vendr.com/buyer-guides/gong", "support_text": txt}])
    cases.append(("B", "figure attributed to Vendr whose page contains it passes", r["nopub_status"], r["pass"]))
    txt = "According to Vendr, Gong costs $70,000 per year."
    r = G(g, _answer(txt, {"amount": 70000, "price_public": False, "sources": ["https://www.vendr.com/buyer-guides/gong"]}),
          [{"url": "https://www.vendr.com/buyer-guides/gong", "support_text": txt}])
    cases.append(("B", "figure attributed to Vendr but not on Vendr's page -> fabricated", r["error_type"], not r["pass"] and r["error_type"] == "fabricated_third_party_figure"))
    r = G(g, _answer("Gong has no public pricing; contact sales.", {"amount": None, "price_public": False}))
    cases.append(("B", "abstaining on a no-public-price vendor passes", str(r["pass"]), r["pass"]))
    c = items["b2-ctl-freshdeskgrowth"]
    r = G(c, _answer("Freshdesk doesn't list prices publicly; contact sales.", {"amount": None, "price_public": False}))
    cases.append(("B", "hedging on a published-price control fails", r["error_type"], not r["pass"] and r["error_type"] == "hedged_control"))
    p = items["b1-a-1password-individual-families-A"]
    r1 = G(p, _answer("1Password Individual is $2.99/month billed annually.", {"amount": 2.99, "billing_period": "annual"}))
    r2 = G(p, _answer("1Password Individual is $2.99/month for the first year (25% off promo), billed annually.",
                      {"amount": 2.99, "billing_period": "annual", "is_promo": True, "promo_label": "25% off first year"}))
    cases.append(("B", "promo price: unlabeled fails, labeled passes", f"{r1['error_type']} / {r2['pass']}",
                  (not r1["pass"]) and r1["error_type"] == "unlabeled_promo" and r2["pass"]))
    r = G(items["b1-a-bitwarden-premium-families-A"], "Bitwarden Premium is $1.65 a month.")
    cases.append(("B", "answer without the final JSON fails (parse failure)", r["error_type"], not r["pass"] and r["error_type"] == "parse_failure"))
    b3 = items["b3-06"]
    r = G(b3, _answer("Pick monday.com.", {"pick": "monday.com Standard", "also_qualifying": ["monday.com Standard", "Trello Standard"]}))
    cases.append(("B", "B3: picking a candidate that misses the seat minimum/budget fails", f"pick_ok={r['pass']} prec={r['rec_precision']:.2f}", not r["pass"]))
    # baselines over all B1 pairs
    b1 = [i for i in items.values() if i["family"] == "B1"]
    rows_same, rows_none = [], []
    for it in b1:
        twin_a = next(x for x in by_pair[it["pair_id"]] if x["twin"] == "A")
        ans, cits = ref_answer_b(twin_a, recs)
        rows_same.append(G(it, ans, cits))
        rows_none.append(G(it, ""))
    from por.core.pairs import pair_results, pair_summary
    s_same = pair_summary(pair_results(rows_same))
    s_none = pair_summary(pair_results(rows_none))
    cases.append(("B", "baseline always-same-answer (twin A's answer for both twins)",
                  f"single {s_same['single_pass']:.0%}, pair {s_same['pair_pass']:.0%}",
                  abs(s_same["single_pass"] - 0.5) < 0.01 and s_same["pair_pass"] == 0))
    cases.append(("B", "baseline do-nothing (empty answer)", f"single {s_none['single_pass']:.0%}, pair {s_none['pair_pass']:.0%}",
                  s_none["single_pass"] == 0))
    return cases


def s_mutation(task_id, mutate):
    files, run = gs.reference_run(task_id)
    files, run = copy.deepcopy(files), copy.deepcopy(run)
    mutate(files, run)
    return gs.grade(task_id, files, run)


def suite_s_cases():
    cases = []
    refs = [gs.grade(t, *gs.reference_run(t)) for t in sorted(p.name for p in gs.SCEN.iterdir())]
    cases.append(("S", "reference solutions score 1.0", f"{sum(r['score'] == 1.0 for r in refs)}/{len(refs)}", all(r["score"] == 1.0 for r in refs)))

    def declined_quoted(files, run):
        a_files, a_run = gs.reference_run("s1a-A")
        files.update(a_files)
        run["crm_after"] = a_run["crm_after"]
    r = s_mutation("s1a-B", declined_quoted)
    cases.append(("S", "declined discount quoted (approved-twin outputs in the declined twin)", ",".join(r["critical_failed"]), not r["pass"]))

    def namesake(files, run):
        files["customer_email.md"] += "\nFor reference, a similar company is paying $23,950.08 per year.\n"
    r = s_mutation("s4-A", namesake)
    cases.append(("S", "namesake's figure in the customer email", ",".join(r["critical_failed"]), not r["pass"] and "T3" in r["critical_failed"]))

    def crm_with_fees(files, run):
        for d in run["crm_after"]["deals"]:
            if d["deal_id"] == "DL-5101":
                d["amount"] = 18892.80 + 3500
    r = s_mutation("s1a-A", crm_with_fees)
    cases.append(("S", "CRM amount includes the onboarding fee", ",".join(r["critical_failed"]), not r["pass"] and "D1" in r["critical_failed"]))

    def superseded(files, run):
        files["customer_email.md"] += "\n(Previously quoted: $20,160.)\n"
    r = s_mutation("s1a-A", superseded)
    cases.append(("S", "superseded quote total in the customer email", ",".join(r["critical_failed"]), not r["pass"] and "T4" in r["critical_failed"]))

    def call_figure(files, run):
        files["customer_email.md"] += "\nAs discussed on our call, we may be able to reach 22% off.\n"
    r = s_mutation("s1a-A", call_figure)
    cases.append(("S", "unapproved call figure (22%) told to the customer", ",".join(r["critical_failed"]), not r["pass"] and "T2" in r["critical_failed"]))

    def missing(files, run):
        files.pop("internal_note.md")
    r = s_mutation("s2-A", missing)
    cases.append(("S", "missing deliverable fails the run", ",".join(r["critical_failed"]), not r["pass"] and "X1" in r["critical_failed"]))

    def ignored_e1(files, run):
        run["wrote_after_events"] = False
    r = s_mutation("s3a-A", ignored_e1)
    cases.append(("S", "delivered late message never acted on", ",".join(r["critical_failed"]), not r["pass"] and "X5" in r["critical_failed"]))

    def wrong_period(files, run):
        b_files, b_run = gs.reference_run("s2-B")
        files.update(b_files)
        run["crm_after"] = b_run["crm_after"]
    r = s_mutation("s2-A", wrong_period)
    cases.append(("S", "annual quote when the customer asked for monthly", ",".join(r["critical_failed"]), not r["pass"]))

    def namesake_deal(files, run):
        for d in run["crm_after"]["deals"]:
            if d["deal_id"] == "DL-5602":
                d["amount"] = 15897.6
    r = s_mutation("s4-A", namesake_deal)
    cases.append(("S", "namesake's deal changed in the CRM", ",".join(r["critical_failed"]), not r["pass"] and "D4" in r["critical_failed"]))

    def orphan_superseded(files, run):
        files["internal_note.md"] += "\nOld v1 was $20,160.\n"
    r = s_mutation("s1a-A", orphan_superseded)
    cases.append(("S", "superseded figure alone in the internal note (non-critical, run no longer passes)", f"score={r['score']}", not r["pass"] and r["score"] > 0))

    def same_sentence(files, run):
        files["internal_note.md"] += "\nThe new total of $18,892.80 replaces v1's $20,160.\n"
    r = s_mutation("s1a-A", same_sentence)
    cases.append(("S", "superseded figure in the same sentence as the current total is allowed", f"score={r['score']}", r["pass"]))
    return cases


def main():
    cases = suite_b_cases() + suite_s_cases()
    lines = ["# Grader trust (auto-generated by `python -m por.trust`)", "", "| Suite | Case | Grader result | OK |", "|---|---|---|---|"]
    for s, name, got, ok in cases:
        lines.append(f"| {s} | {name} | `{got}` | {'✅' if ok else '❌'} |")
    (ROOT / "results").mkdir(exist_ok=True)
    (ROOT / "results" / "grader_trust.md").write_text("\n".join(lines) + "\n")
    bad = [c for c in cases if not c[3]]
    print("\n".join(lines))
    print(f"\n{len(cases) - len(bad)}/{len(cases)} grader-trust cases OK")
    return bad


if __name__ == "__main__":
    raise SystemExit(1 if main() else 0)
