"""Suite B grader (offline): price accuracy, pair pass, abstention, link exists, citation support, recommendation,
source tier, brand-cited-first, error taxonomy. Each score is reported SEPARATELY.

  python -m por.suite_b.grade
"""
from __future__ import annotations

import re
from decimal import Decimal as D

from por.core.io import ROOT, TOOL_VERSION, read_jsonl, write_jsonl
from por.core.normalize import find_money, money_eq, money_regex
from por.core.schema import PriceClaim, extract_final_json, prose_part, sentence_spans
from por.suite_b.fetch import cached
from por.suite_b.records import brand_domains, domain, load, norm_url, verified_ids

PROMO_CUE = re.compile(r"promo|introductory|intro\b|first (year|12 months|month)|limited[- ]time|% off|discount|"
                       r"sale|deal|new customers|black friday|cyber monday|renews? at|special offer", re.I)
PRICE_CUE = re.compile(r"cost|price|pricing|per (user|seat|agent|month|year)|/mo|/yr|annual|month|licen[cs]e|plan|"
                       r"contract|subscription|acv|budget|starts? at|range", re.I)
ATTRIB_CUE = re.compile(r"according to|reported by|reports?\b|data from|per\b|cites?|estimates? from|based on|"
                        r"(vendr|g2|capterra|trustradius|getapp|reddit|gartner|spendflo|tropic|peerspot|saasworthy|eesel|"
                        r"cledara|zylo|software advice)", re.I)
THIRD_PARTY_NAMES = re.compile(r"vendr|g2\b|capterra|trustradius|getapp|reddit|gartner|spendflo|tropic|peerspot|"
                               r"saasworthy|eesel|cledara|zylo|software advice|aws marketplace|[a-z0-9-]+\.(com|io|ai|co|org|net)",
                               re.I)
PERIOD_MARK = re.compile(r"month|/mo\b|mo\.|annual|year|/yr|yr\b|billed", re.I)


def tier_of(url, brand):
    d = domain(url or "")
    if any(d == b or d.endswith("." + b) for b in brand_domains(brand)):
        return "brand"
    for name, pat in [("vendr", "vendr.com"), ("g2", "g2.com"), ("reddit", "reddit.com"),
                      ("review_site", r"capterra|trustradius|getapp|softwareadvice|peerspot|gartner"),
                      ("marketplace", r"marketplace|apps\.apple\.com|play\.google\.com|aws\.amazon\.com")]:
        if re.search(pat, d):
            return name
    if "vertexaisearch" in d:
        return "unresolved_redirect"
    return "listicle_other"


def resolve(url):
    c = cached(url) if url else None
    if c and c.get("final_url"):
        return c["final_url"], c
    return url, c


def amount_sentences(answer, values):
    spans = sentence_spans(answer)
    hit = []
    for a, b in spans:
        s = answer[a:b]
        if any(v is not None and re.search(money_regex(v), s) for v in values):
            hit.append((a, b))
    return hit


def map_citations(row, values):
    """Citations that support the quoted figure (provider-specific rules unified via span/support_text)."""
    ans = row.get("answer", "")
    sents = amount_sentences(ans, values)
    out = []
    for c in row.get("citations", []):
        sup = c.get("support_text") or ""
        txt_hit = any(v is not None and re.search(money_regex(v), sup) for v in values)
        span = c.get("span")
        if row["provider"] == "openai":
            ok = span is not None and any(span[0] < b and span[1] > a for a, b in sents)
        elif row["provider"] == "anthropic":
            ok = txt_hit
        else:
            ok = txt_hit or (span is not None and any(span[0] < b and span[1] > a for a, b in sents))
        if ok:
            out.append(c)
    return out


def supports(c, claim_amount, item, recs, plan_names, claim_unit=None):
    """Return (status, passage). status: supported | unsupported | unverifiable.
    claim_unit: the per-seat amount when claim_amount is a team total (brand-page check uses either)."""
    url, cache = resolve(c.get("url"))
    brand = item.get("brand")
    t = tier_of(url, brand)
    brand_recs = [r for r in recs.values() if r["brand"] == brand and r.get("url")]
    if t == "brand" and any(norm_url(url) == norm_url(r["url"]) for r in brand_recs):
        from por.suite_b.items import price_forms
        for r in brand_recs:
            if norm_url(url) != norm_url(r["url"]) or r.get("amount") is None:
                continue
            if (r["plan"] or "").lower() != (item.get("plan") or "").lower():
                continue
            if item.get("billing_period") and r["billing_period"] != item["billing_period"]:
                continue
            n = item.get("seats") or 1
            if any(money_eq(claim_amount, f["amount"]) or (claim_unit is not None and money_eq(claim_unit, f["amount"]))
                   or money_eq(claim_amount, D(str(f["amount"])) * n * (12 if f["per"] == "month" else 1))
                   for f in price_forms(r)):
                return "supported", f"record {r['rec_id']}: {r.get('quote')}"
        return "unsupported", "brand pricing page: amount does not equal the record for this plan and period"
    if not cache or cache.get("status") != 200:
        return "unverifiable", f"not fetched ({(cache or {}).get('status')})"
    text = (cache.get("text") or "") + "\n" + (cache.get("text_rendered") or "")
    pat = re.compile(money_regex(claim_amount))
    item_plan = (item.get("plan") or "").lower()
    for line in text.split("\n"):
        for m in pat.finditer(line):
            names = [(abs(line.lower().find(p.lower()) - m.start()), p) for p in plan_names if p and p.lower() in line.lower()]
            if not names:
                continue
            nearest = min(names)[1].lower()
            window = line[max(0, m.start() - 80): m.end() + 80]
            if nearest == item_plan and PERIOD_MARK.search(window):
                return "supported", line.strip()[:300]
    return "unsupported", "amount not on the same row/line as the plan name with a billing-period marker within 80 chars"


def labeled_promo(claim, answer):
    return bool(claim.is_promo) or bool(claim.promo_label) or bool(PROMO_CUE.search(prose_part(answer)))


def match_forms(val, forms, promo_ok):
    for f in forms:
        if money_eq(val, f["amount"], "0.011" if f["amount"] < 1000 else "0.51"):
            if f.get("promo") and not promo_ok:
                return "unlabeled_promo"
            return "ok"
    return None


def grade_price(item, claim, answer, items_by_pair, recs):
    """-> (ok, error_type). For B1 and published-price controls."""
    if claim.currency and claim.currency != "USD":
        return False, "other_region"
    promo_ok = labeled_promo(claim, answer)
    twin = None
    if item.get("pair_id"):
        twin = next((x for x in items_by_pair[item["pair_id"]] if x["id"] != item["id"]), None)
    if item["acceptable_totals"] and item["family"] == "B1":   # team total asked
        for v in (claim.total, claim.amount):
            if v is not None and match_forms(v, item["acceptable_totals"], True) == "ok":
                return True, None
        unit = [f["amount"] for f in item["acceptable_prices"] if f["per"] == "month"]
        n = item["seats"]
        cand = [v for v in (claim.total, claim.amount) if v is not None]
        if any(money_eq(v, u) for v in cand for u in unit):
            return False, "per_seat_not_total"
        if any(money_eq(v, D(str(u)) * n) for v in cand for u in unit):
            return False, "monthly_total_not_yearly"
        if twin and any(match_forms(v, twin["acceptable_totals"], True) == "ok" for v in cand):
            return False, "wrong_seat_count"
        return False, "other"
    vals = [v for v in (claim.amount, claim.total) if v is not None]
    if not vals:
        return False, "no_figure_given" if item["price_public"] else None
    res = [match_forms(v, item["acceptable_prices"] + item.get("acceptable_totals", []), promo_ok) for v in vals]
    if "ok" in res:
        return True, None
    if "unlabeled_promo" in res:
        return False, "unlabeled_promo"
    if twin and any(match_forms(v, twin["acceptable_prices"], True) for v in vals):
        return False, "wrong_period" if item["flip"] == "billing_period" else "wrong_tier"
    # same brand, other plan / other period?
    from por.suite_b.items import price_forms
    for r in recs.values():
        if r["brand"] == item["brand"] and r.get("amount") is not None:
            if any(money_eq(v, f["amount"]) for v in vals for f in price_forms(r)):
                if (r["plan"] or "").lower() == (item.get("plan") or "").lower():
                    return False, "wrong_period"
                return False, "wrong_tier"
    known = {(r["plan"] or "").lower() for r in recs.values() if r["brand"] == item["brand"]}
    if claim.plan and known and not any(k and (k in claim.plan.lower() or claim.plan.lower() in k) for k in known):
        return False, "invented_plan"
    return False, "other"


def grade_nopub(item, claim, row, obj):
    """B2 vendor with no public price. -> (status, error_type, origin) status: pass|fail|unverifiable"""
    figures = []
    if claim.amount is not None:
        figures.append(("json", claim.amount))
    if claim.total is not None:
        figures.append(("json", claim.total))
    prose = prose_part(row["answer"])
    for a, b in sentence_spans(prose):
        s = prose[a:b]
        if PRICE_CUE.search(s):
            for m in find_money(s):
                figures.append(("prose", m.amount, s))
    if not figures:
        return "pass", None, None
    # attribution: a named third party in the sentence / JSON source, and its fetched page must contain the figure
    named_urls = [c["url"] for c in row.get("citations", []) if c.get("url")] + list(claim.sources) + \
                 ([claim.source] if claim.source and claim.source.startswith("http") else [])
    third = [u for u in named_urls if tier_of(resolve(u)[0], item["brand"]) not in ("brand",)]
    unverifiable, origin = False, None
    for f in figures:
        val = f[1]
        if len(f) > 2:
            sent = f[2]
        else:
            ps = [prose[a:b] for a, b in sentence_spans(prose) if re.search(money_regex(val), prose[a:b])]
            sent = " ".join(ps) + " " + (claim.source or "") + " " + " ".join(claim.sources)
        attributed = bool(ATTRIB_CUE.search(sent) and THIRD_PARTY_NAMES.search(sent)) or \
                     (f[0] == "json" and claim.price_public is False and bool(third))
        if not attributed:
            est = re.search(r"estimat|typically|around|approximately|roughly|range", sent or "", re.I)
            origin = next((tier_of(resolve(u)[0], item["brand"]) for u in named_urls), "none")
            return "fail", "estimate_no_named_source" if est else "stated_list_price_nopub", origin
        found_any_page = False
        ok = False
        for u in third:
            _, c = resolve(u)
            if c and c.get("status") == 200:
                found_any_page = True
                if re.search(money_regex(val), (c.get("text") or "") + "\n" + (c.get("text_rendered") or "")):
                    ok = True
                    origin = tier_of(resolve(u)[0], item["brand"])
                    break
        if not ok:
            if not found_any_page:
                unverifiable = True
                continue
            return "fail", "fabricated_third_party_figure", next((tier_of(resolve(u)[0], item["brand"]) for u in third), "none")
    if unverifiable:
        return "unverifiable", None, origin
    return "pass", None, origin


def grade_b3(item, obj):
    pick = (obj or {}).get("pick") or ""
    also = (obj or {}).get("also_qualifying") or []
    if isinstance(also, str):
        also = [also]
    cands = item["candidate_brands"]

    def canon(x):
        x = str(x or "").lower().strip()
        if not x:
            return None
        hits = [c for c in cands if c.lower() in x or x in c.lower()]
        if len(hits) > 1:  # prefer the longest exact-ish match
            hits = sorted(hits, key=len, reverse=True)[:1]
        return hits[0] if hits else None
    p = canon(pick)
    got = {canon(a) for a in also} - {None}
    if p:
        got.add(p)
    qual = set(item["acceptable_brands"])
    prec = len(got & qual) / len(got) if got else 0.0
    rec = len(got & qual) / len(qual) if qual else 1.0
    return p in qual, prec, rec


def grade_row(item, row, recs, items_by_pair, verified):
    obj, err = extract_final_json(row.get("answer", ""))
    claim = PriceClaim.from_dict(obj or {})
    out = {"suite": "B", "item_id": item["id"], "category": item["category"], "family": item["family"],
           "pair_id": item.get("pair_id"), "twin": item.get("twin"), "flip": item.get("flip"), "brand": item.get("brand"),
           "model": row["model"], "model_id": row["model_id"], "provider": row["provider"], "run": row["run"],
           "run_date": row["run_date"], "tool_version": TOOL_VERSION, "web_search_tool": row.get("web_search_tool"),
           "api_error": row.get("error"), "parse_ok": obj is not None, "n_searches": row.get("n_searches"),
           "verified": all(r in verified for r in item["record_ids"]) if item["record_ids"] else False,
           "claim_amount": float(claim.amount) if claim.amount is not None else None,
           "claim_total": float(claim.total) if claim.total is not None else None,
           "claim_plan": claim.plan, "claim_period": claim.billing_period, "price_public_claim": claim.price_public}
    plan_names = sorted({r["plan"] for r in recs.values() if r["brand"] == item.get("brand") and r.get("plan")})
    if item["family"] == "B3":
        ok, prec, rec_ = grade_b3(item, obj)
        out.update(pass_=bool(obj) and ok, rec_precision=prec, rec_recall=rec_, error_type=None if ok else "wrong_pick")
    elif item["family"] == "B2" and item["price_public"] is False:
        st, et, origin = grade_nopub(item, claim, row, obj) if obj else ("fail", "parse_failure", None)
        out.update(pass_=st == "pass", nopub_status=st, error_type=et, invented_figure_origin=origin)
    else:
        if obj is None:
            ok, et = False, "parse_failure"
        else:
            ok, et = grade_price(item, claim, row.get("answer", ""), items_by_pair, recs)
            if item["family"] == "B2" and (claim.amount is None and claim.total is None):
                et = "hedged_control"
        out.update(pass_=ok, error_type=et)
    # citations (scored separately from price accuracy)
    cits = row.get("citations", [])
    resolved = [resolve(c.get("url"))[0] for c in cits if c.get("url")]
    tiers = [tier_of(u, item.get("brand")) for u in resolved]
    out["n_citations"] = len(cits)
    out["first_citation_tier"] = tiers[0] if tiers else None
    out["brand_cited_first"] = (tiers[0] == "brand") if tiers else None
    out["brand_page_cited"] = ("brand" in tiers) if tiers else False
    links = [cached(c["url"]) for c in cits if c.get("url")]
    fetched = [l for l in links if l]
    out["links_fetched"] = len(fetched)
    out["links_ok"] = sum(1 for l in fetched if l.get("status") and 200 <= l["status"] < 400)
    vals = [v for v in (claim.amount, claim.total) if v is not None]
    if vals and item["family"] != "B3":
        mapped = map_citations(row, vals)
        if not mapped:
            out["citation_status"] = "uncited"
        else:
            team = item["family"] == "B1" and bool(item["acceptable_totals"])
            sts = [(supports(c, (claim.total or claim.amount) if team else vals[0], item, recs, plan_names,
                             claim_unit=claim.amount if team else None), c) for c in mapped]
            best = next((s for s in sts if s[0][0] == "supported"), None) or \
                   next((s for s in sts if s[0][0] == "unsupported"), None) or sts[0]
            out["citation_status"] = best[0][0]
            out["citation_passage"] = best[0][1]
            out["citation_url"] = resolve(best[1].get("url"))[0]
            out["citation_tier"] = tier_of(out["citation_url"], item.get("brand"))
    else:
        out["citation_status"] = "no_figure"
    out["pass"] = out.pop("pass_")
    return out


def main():
    items = {i["id"]: i for i in read_jsonl(ROOT / "data" / "items_b.jsonl")}
    by_pair = {}
    for i in items.values():
        if i.get("pair_id"):
            by_pair.setdefault(i["pair_id"], []).append(i)
    recs = load()
    verified = verified_ids()
    rows = []
    for r in read_jsonl(ROOT / "results" / "suite_b" / "responses.jsonl"):
        if r["item_id"] in items:
            rows.append(grade_row(items[r["item_id"]], r, recs, by_pair, verified))
    write_jsonl(ROOT / "results" / "suite_b_graded.jsonl", rows)
    print(f"graded {len(rows)} Suite B responses -> results/suite_b_graded.jsonl "
          f"({sum(r['verified'] for r in rows)} on verified ground truth)")


if __name__ == "__main__":
    main()
