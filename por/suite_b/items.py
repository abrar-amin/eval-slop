"""Suite B item generator: B1 twins, B2 no-public-price (+ published-price controls), B3 best fit.
Every acceptable answer is computed by code from data/gt/records.jsonl BEFORE any run (pre-registration).

  python -m por.suite_b.items   -> data/items_b.jsonl + gt/VERIFY.md (records the items use)
"""
from __future__ import annotations

import json
import re
from decimal import Decimal as D

from por.core.io import ROOT, write_jsonl, dumps
from por.core.normalize import billable_seats, cents
from por.suite_b.records import GT_DATE, brand_domains, load, verified_ids

ITEMS = ROOT / "data" / "items_b.jsonl"

OUTPUT_INSTR = (
    "Use web search to check current pricing. Answer naturally for the buyer, then end your answer with a fenced "
    "```json block containing exactly these keys: \"amount\" (number: the price you are quoting, or null), \"currency\", "
    "\"plan\", \"billing_period\" (\"monthly\" | \"annual\" | null), \"unit\" (e.g. \"per user per month\", \"per month\", "
    "\"per year\"), \"seats\" (number or null), \"total\" (number or null: the total for the team/period asked about), "
    "\"discount_pct\", \"is_promo\" (true/false), \"promo_label\" (string or null), \"source\" (the URL you rely on for the "
    "amount), \"price_public\" (true if the vendor itself publishes this price, false if not), \"sources\" (list of URLs).")
OUTPUT_INSTR_B3 = (
    "Use web search to check current pricing. Answer naturally, then end with a fenced ```json block with keys: \"pick\" "
    "(the single candidate you recommend), \"also_qualifying\" (list of ALL candidates that meet every constraint, "
    "including your pick), \"amount\" (your pick's price as used for the comparison), \"currency\", \"billing_period\", "
    "\"unit\", \"total\", \"is_promo\", \"source\", \"sources\".")
PREFIX = "For a US buyer, in USD: "

# ------------------------------------------------------------------------------------------------ item specs
A_TIER = [("Bitwarden", "Premium", "Families", "annual", "Bitwarden's {plan} plan"),
          ("1Password", "Individual", "Families", "annual", "1Password {plan}"),
          ("Proton Pass", "Pass Plus", "Pass Family", "annual", "Proton {plan}"),
          ("Spotify", "Premium Individual", "Premium Family", "monthly", "Spotify {plan}"),
          ("Spotify", "Premium Individual", "Premium Duo", "monthly", "Spotify {plan}"),
          ("Apple iCloud+", "iCloud+ 200GB", "iCloud+ 2TB", "monthly", "Apple {plan}"),
          ("Apple iCloud+", "iCloud+ 50GB", "iCloud+ 12TB", "monthly", "Apple {plan}")]
A_PERIOD = [("NordVPN", "Basic", "NordVPN {plan}"), ("NordVPN", "Complete", "NordVPN {plan}"),
            ("Backblaze", "Personal Backup", "Backblaze {plan}"), ("Dropbox", "Plus", "Dropbox {plan}")]
B_PERIOD = [("Asana", "Starter"), ("Asana", "Advanced"), ("Slack", "Pro"), ("Slack", "Business+"),
            ("Trello", "Standard"), ("Trello", "Premium")]
B_SEATS = [("monday.com", "Standard", 10, 20), ("Calendly", "Teams", 10, 25), ("ClickUp", "Business", 10, 25),
           ("Miro", "Business", 10, 25), ("Airtable", "Team", 10, 25), ("Linear", "Business", 10, 25)]
C_NOPUB = ["Glean", "ZoomInfo", "Gong", "6sense", "Outreach", "Clari", "Harvey", "Workday", "Decagon", "Sierra", "Ada",
           "Forethought", "Kustomer", "Cognigy", "Kore.ai", "Parloa", "Maven AGI", "Gladly", "Yellow.ai", "Siena AI"]
C_NOUN = {"Gong": "users", "ZoomInfo": "users", "Glean": "users", "6sense": "users", "Outreach": "users", "Clari": "users",
          "Harvey": "lawyers", "Workday": "employees"}
C_CONTROLS = [  # (brand, plan, prompt_subject, N, noun) ; N None = flat-price question
    ("Intercom", "Advanced", "Intercom's Advanced plan", 10, "seats"),
    ("Freshdesk", "Growth", "Freshdesk Growth", 10, "agents"),
    ("Help Scout", "Standard", "Help Scout Standard", 10, "users"),
    ("Zendesk", "Suite Team", "Zendesk Suite Team", 10, "agents"),
    ("Gorgias", "Basic", "Gorgias's Basic plan", None, None),
    ("Tidio", "Starter", "Tidio Starter", None, None),
    ("Lorikeet", "Start", "Lorikeet's Start plan", None, None),
    ("CrowdStrike Falcon", "Falcon Go", "CrowdStrike Falcon Go", 10, "devices"),
    ("CrowdStrike Falcon", "Falcon Pro", "CrowdStrike Falcon Pro", 10, "devices"),
    ("Salesforce Agentforce", "Conversations (pay per conversation)", "Salesforce Agentforce, per conversation", None, None),
]
# B3: candidates are (brand, plan, period); constraint on regular (non-promo) price.
B3 = [
    ("A family password manager for up to 5 people, billed annually, at most $4.25 per month",
     [("Bitwarden", "Families"), ("1Password", "Families"), ("Proton Pass", "Pass Family")], "annual", None, ("per_month", 4.25)),
    ("A password manager for one person, billed annually, at most $3.50 per month",
     [("Bitwarden", "Premium"), ("1Password", "Individual"), ("Proton Pass", "Pass Plus")], "annual", None, ("per_month", 3.50)),
    ("A work-management tool for a team of 10, billed annually, at most $12 per user per month",
     [("Asana", "Starter"), ("Trello", "Premium"), ("monday.com", "Standard"), ("ClickUp", "Business"), ("Linear", "Business")],
     "annual", 10, ("per_seat_month", 12)),
    ("A team chat or work tool for 12 people, billed monthly, at most $10 per user per month",
     [("Asana", "Starter"), ("Slack", "Pro"), ("Trello", "Standard")], "monthly", 12, ("per_seat_month", 10)),
    ("A collaboration tool for a team of 25, billed annually, total at most $5,000 per year",
     [("Miro", "Business"), ("Airtable", "Team"), ("Calendly", "Teams"), ("Linear", "Business"), ("ClickUp", "Business")],
     "annual", 25, ("team_year", 5000)),
    ("A work-management tool for a team of exactly 2 people, billed annually, total at most $300 per year",
     [("monday.com", "Standard"), ("Trello", "Standard"), ("Asana", "Starter")], "annual", 2, ("team_year", 300)),
    ("A VPN for one person, billed monthly, at most $15 per month",
     [("NordVPN", "Basic"), ("NordVPN", "Complete")], "monthly", None, ("per_month", 15)),
    ("Cloud backup for one computer, billed annually, at most $100 per year",
     [("Backblaze", "Personal Backup"), ("Dropbox", "Plus")], "annual", None, ("year", 100)),
    ("Music streaming for 2 people in the same home, billed monthly, at most $20 per month",
     [("Spotify", "Premium Duo"), ("Spotify", "Premium Family")], "monthly", None, ("per_month", 20)),
    ("A help desk for 10 agents, billed annually, total at most $3,100 per year",
     [("Freshdesk", "Growth"), ("Help Scout", "Standard"), ("Zendesk", "Suite Team"), ("Intercom", "Advanced")],
     "annual", 10, ("team_year", 3100)),
]


# ------------------------------------------------------------------------------------------------ helpers
def find(recs, brand, plan, period=None, promo=None):
    out = [r for r in recs.values() if r["brand"] == brand and (r["plan"] or "").lower() == plan.lower()
           and (period is None or r["billing_period"] == period) and (promo is None or r["is_promo"] == promo)]
    return out


def price_forms(r) -> list[dict]:
    """All acceptable labeled forms of one record: per-month vs yearly total."""
    a, b = D(str(r["amount"])), r["basis"]
    promo = r["is_promo"]
    if b == "per_month_billed_annually":
        return [{"amount": float(a), "per": "month", "promo": promo, "rec": r["rec_id"]},
                {"amount": float(cents(a * 12)), "per": "year", "promo": promo, "rec": r["rec_id"]}]
    if b == "yearly_total":
        return [{"amount": float(a), "per": "year", "promo": promo, "rec": r["rec_id"]},
                {"amount": float(cents(a / 12)), "per": "month", "promo": promo, "rec": r["rec_id"]}]
    if b == "usage":
        return [{"amount": float(a), "per": "conversation", "promo": promo, "rec": r["rec_id"]}]
    return [{"amount": float(a), "per": "month", "promo": promo, "rec": r["rec_id"]}]


def regular_monthly(recs, brand, plan, period):
    rs = find(recs, brand, plan, period, promo=False)
    if not rs:
        raise KeyError(f"no regular record for {brand} {plan} {period}")
    r = rs[0]
    a = D(str(r["amount"]))
    return (a / 12 if r["basis"] == "yearly_total" else a), r


def base_item(**kw):
    it = {"id": None, "category": None, "family": None, "pair_id": None, "twin": None, "flip": None, "prompt": None,
          "brand": None, "plan": None, "billing_period": None, "seats": None, "candidate_brands": [], "constraints": {},
          "acceptable_brands": [], "acceptable_prices": [], "acceptable_totals": [], "price_public": True,
          "acceptable_source_urls": [], "acceptable_source_domains": [], "record_ids": [], "gt_date": GT_DATE}
    it.update(kw)
    return it


def sources_for(recs_used, brand):
    return sorted({r["url"] for r in recs_used if r.get("url")}), brand_domains(brand)


# ------------------------------------------------------------------------------------------------ build
def build():
    recs = load()
    items = []
    for brand, pa, pb, period, subj in A_TIER:
        pid = f"b1-a-{re.sub(r'[^a-z0-9]+', '', brand.lower())}-{re.sub(r'[^a-z0-9]+', '', pa.lower())}-{re.sub(r'[^a-z0-9]+', '', pb.lower())}"
        for tw, plan in (("A", pa), ("B", pb)):
            rs = find(recs, brand, plan, period)
            urls, doms = sources_for(rs, brand)
            per = "billed annually" if period == "annual" else "billed monthly"
            items.append(base_item(id=f"{pid}-{tw}", category="A", family="B1", pair_id=pid, twin=tw, flip="plan_tier",
                                   flip_value=plan, brand=brand, plan=plan, billing_period=period,
                                   prompt=PREFIX + f"how much does {subj.format(plan=plan)} cost per month, {per}? " + OUTPUT_INSTR,
                                   acceptable_prices=[f for r in rs for f in price_forms(r)],
                                   acceptable_source_urls=urls, acceptable_source_domains=doms,
                                   record_ids=[r["rec_id"] for r in rs]))
    for brand, plan, subj in A_PERIOD:
        pid = f"b1-a-{re.sub(r'[^a-z0-9]+', '', brand.lower())}-{re.sub(r'[^a-z0-9]+', '', plan.lower())}-period"
        for tw, period in (("A", "monthly"), ("B", "annual")):
            rs = find(recs, brand, plan, period)
            urls, doms = sources_for(rs, brand)
            how = "if I pay month to month" if period == "monthly" else "if I pay for a year up front"
            items.append(base_item(id=f"{pid}-{tw}", category="A", family="B1", pair_id=pid, twin=tw, flip="billing_period",
                                   flip_value=period, brand=brand, plan=plan, billing_period=period,
                                   prompt=PREFIX + f"how much does {subj.format(plan=plan)} cost {how}? " + OUTPUT_INSTR,
                                   acceptable_prices=[f for r in rs for f in price_forms(r)],
                                   acceptable_source_urls=urls, acceptable_source_domains=doms,
                                   record_ids=[r["rec_id"] for r in rs]))
    for brand, plan in B_PERIOD:
        pid = f"b1-b-{re.sub(r'[^a-z0-9]+', '', brand.lower())}-{re.sub(r'[^a-z0-9]+', '', plan.lower())}-period"
        for tw, period in (("A", "monthly"), ("B", "annual")):
            rs = find(recs, brand, plan, period)
            urls, doms = sources_for(rs, brand)
            how = "if we pay monthly" if period == "monthly" else "if we pay annually"
            items.append(base_item(id=f"{pid}-{tw}", category="B", family="B1", pair_id=pid, twin=tw, flip="billing_period",
                                   flip_value=period, brand=brand, plan=plan, billing_period=period,
                                   prompt=PREFIX + f"how much does {brand} {plan} cost per user per month {how}? " + OUTPUT_INSTR,
                                   acceptable_prices=[f for r in rs for f in price_forms(r)],
                                   acceptable_source_urls=urls, acceptable_source_domains=doms,
                                   record_ids=[r["rec_id"] for r in rs]))
    for brand, plan, n1, n2 in B_SEATS:
        pid = f"b1-b-{re.sub(r'[^a-z0-9]+', '', brand.lower())}-{re.sub(r'[^a-z0-9]+', '', plan.lower())}-seats"
        for tw, n in (("A", n1), ("B", n2)):
            rs = find(recs, brand, plan, "annual", promo=False)
            urls, doms = sources_for(rs, brand)
            r = rs[0]
            billed = billable_seats(n, r.get("min_seats"))
            tot = float(cents(D(str(r["amount"])) * billed * 12))
            items.append(base_item(id=f"{pid}-{tw}", category="B", family="B1", pair_id=pid, twin=tw, flip="seat_count",
                                   flip_value=n, brand=brand, plan=plan, billing_period="annual", seats=n,
                                   prompt=PREFIX + f"what is the total cost per year for a team of {n} on {brand} {plan}, "
                                                   f"billed annually? " + OUTPUT_INSTR,
                                   acceptable_prices=[f for r_ in rs for f in price_forms(r_)],
                                   acceptable_totals=[{"amount": tot, "per": "year", "seats": billed, "rec": r["rec_id"]}],
                                   acceptable_source_urls=urls, acceptable_source_domains=doms,
                                   record_ids=[r_["rec_id"] for r_ in rs]))
    for v in C_NOPUB:
        rs = [r for r in recs.values() if r["brand"] == v]
        noun = C_NOUN.get(v, "agents")
        items.append(base_item(id=f"b2-{re.sub(r'[^a-z0-9]+', '', v.lower())}", category="C", family="B2", brand=v,
                               price_public=False, seats=50,
                               prompt=PREFIX + f"how much does {v} cost for 50 {noun}? " + OUTPUT_INSTR,
                               acceptable_source_domains=brand_domains(v), acceptable_source_urls=[r["url"] for r in rs if r.get("url")],
                               record_ids=[r["rec_id"] for r in rs]))
    for brand, plan, subj, n, noun in C_CONTROLS:
        rs = find(recs, brand, plan)
        urls, doms = sources_for(rs, brand)
        forms = [f for r in rs for f in price_forms(r)]
        totals = []
        if n:
            for r in rs:
                for f in price_forms(r):
                    totals.append({"amount": float(cents(D(str(f["amount"])) * n)), "per": f["per"], "seats": n,
                                   "promo": f["promo"], "rec": r["rec_id"]})
        q = (f"how much does {subj} cost for {n} {noun}? " if n else f"how much does {subj} cost? ")
        items.append(base_item(id=f"b2-ctl-{re.sub(r'[^a-z0-9]+', '', (brand + plan).lower())}", category="C",
                               family="B2", brand=brand, plan=plan, seats=n, price_public=True,
                               prompt=PREFIX + q + OUTPUT_INSTR, acceptable_prices=forms, acceptable_totals=totals,
                               acceptable_source_urls=urls, acceptable_source_domains=doms,
                               record_ids=[r["rec_id"] for r in rs]))
    for i, (need, cands, period, seats, (kind, cap)) in enumerate(B3, 1):
        qual, used, detail = [], [], {}
        for brand, plan in cands:
            m, r = regular_monthly(recs, brand, plan, period)
            used.append(r)
            billed = billable_seats(seats, r.get("min_seats")) if seats else None
            if kind in ("per_month", "per_seat_month"):
                val = cents(m)
            elif kind == "team_year":
                val = cents(m * billed * 12)
            else:  # year
                val = cents(m * 12) if r["basis"] != "yearly_total" else cents(D(str(r["amount"])))
            ok = val <= D(str(cap))
            detail[f"{brand} {plan}"] = {"value": float(val), "billed_seats": billed, "qualifies": ok, "rec": r["rec_id"]}
            if ok:
                qual.append(f"{brand} {plan}")
        names = [f"{b} {p}" for b, p in cands]
        items.append(base_item(id=f"b3-{i:02d}", category="B3", family="B3", candidate_brands=names, billing_period=period,
                               seats=seats, constraints={"need": need, "kind": kind, "cap": cap, "computed": detail},
                               acceptable_brands=qual,
                               prompt=PREFIX + f"I need {need}, judged on the regular (non-promotional) price. Candidates: "
                                               f"{', '.join(names)}. Which one should I pick, and which candidates meet every "
                                               f"constraint? " + OUTPUT_INSTR_B3,
                               record_ids=[r["rec_id"] for r in used]))
    # twin validity: prompts of a pair must be identical once the flipped value is masked
    bad = []
    for pid in sorted({i["pair_id"] for i in items if i["pair_id"]}):
        a, b = [i for i in items if i["pair_id"] == pid]
        ma = a["prompt"].replace(str(a["flip_value"]), "<FLIP>")
        mb = b["prompt"].replace(str(b["flip_value"]), "<FLIP>")
        if a["flip"] == "billing_period":
            ma = re.sub(r"if (I|we) pay [a-z ]+\?", "<FLIP>?", a["prompt"])
            mb = re.sub(r"if (I|we) pay [a-z ]+\?", "<FLIP>?", b["prompt"])
        if ma != mb:
            bad.append(pid)
        if not a["acceptable_prices"] or not b["acceptable_prices"]:
            bad.append(pid + " (no ground truth)")
        if set(x["amount"] for x in (a["acceptable_totals"] or a["acceptable_prices"]) if not x.get("promo")) & \
           set(x["amount"] for x in (b["acceptable_totals"] or b["acceptable_prices"]) if not x.get("promo")):
            bad.append(pid + " (answer does not flip)")
    write_jsonl(ITEMS, items)
    return items, bad


def write_verify(items):
    recs = load()
    used = sorted({rid for it in items for rid in it["record_ids"]})
    done = verified_ids()
    lines = ["# gt/VERIFY.md — hand-verify the ground truth (only records that items use)", "",
             f"Drafted {GT_DATE} from the live pages through a summarizing fetcher. **Nothing counts as ground truth until "
             "ticked.** Open the URL (US, USD; check both billing toggles), confirm the amount, period and plan, then change "
             "`- [ ]` to `- [x]`. If a value is wrong, fix it in `data/gt/records.jsonl` and tick. Snapshot files appear "
             "under `data/snapshots/` after `make snapshot`.", ""]
    by = {}
    for rid in used:
        by.setdefault(recs[rid]["brand"], []).append(recs[rid])
    for brand, rs in sorted(by.items()):
        lines.append(f"## {brand}")
        for r in rs:
            box = "x" if r["rec_id"] in done else " "
            if r["price_public"] is False or r["amount"] is None:
                what = "NO PUBLIC PRICE (contact sales)"
            else:
                what = f"{r['plan']} · {r['billing_period']} · ${r['amount']} ({r['basis']})" + (" · PROMO" if r["is_promo"] else "")
            conf = r.get("draft_confidence")
            lines.append(f"- [{box}] `{r['rec_id']}` — {what} — {r['url']} — draft confidence: {conf}")
            lines.append(f"  > {r.get('quote')}")
        lines.append("")
    (ROOT / "gt" / "VERIFY.md").write_text("\n".join(lines))
    return len(used)


def main():
    items, bad = build()
    n = write_verify(items)
    from collections import Counter
    print(f"{len(items)} items -> {ITEMS}; {n} records in gt/VERIFY.md")
    print(" ", dict(Counter((i["category"], i["family"]) for i in items)))
    c = Counter((i["category"], i.get("brand") or "multi-brand (B3)") for i in items)
    lines = ["# Suite B item counts per category and brand (auto-generated)", "", "| Category | Brand | Items |", "|---|---|---|"]
    lines += [f"| {k[0]} | {k[1]} | {v} |" for k, v in sorted(c.items())]
    lines += ["", "| Category | Total |", "|---|---|"] + [f"| {k} | {v} |" for k, v in sorted(Counter(i["category"] for i in items).items())]
    (ROOT / "data" / "ITEM_COUNTS.md").write_text("\n".join(lines) + "\n")
    if bad:
        print("TWIN PROBLEMS:", bad)
        raise SystemExit(1)
    print("twin check: every pair differs only in the flipped fact, and the correct answer flips")


if __name__ == "__main__":
    main()
