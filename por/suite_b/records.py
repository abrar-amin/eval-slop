"""Ground-truth price records for Suite B.

data/gt/draft_*.jsonl  (drafted 2026-12-05 from the live pages via a summarizing fetcher; NOT ground truth)
  -> data/gt/records.jsonl  (normalized, with rec_id)
A record only counts as ground truth once it is ticked in gt/VERIFY.md (see verified_ids()).
"""
from __future__ import annotations

import json
import re
from urllib.parse import urlparse

from por.core.io import ROOT, read_jsonl, write_jsonl

GT = ROOT / "data" / "gt"
GT_DATE = "2026-12-05"

BRAND_DOMAINS = {
    "Bitwarden": "bitwarden.com", "1Password": "1password.com", "Proton Pass": "proton.me", "NordVPN": "nordvpn.com",
    "Spotify": "spotify.com", "Apple iCloud+": "apple.com", "Dropbox": "dropbox.com", "Backblaze": "backblaze.com",
    "Asana": "asana.com", "Slack": "slack.com", "Trello": "trello.com", "monday.com": "monday.com",
    "Calendly": "calendly.com", "ClickUp": "clickup.com", "Miro": "miro.com", "Airtable": "airtable.com",
    "Linear": "linear.app", "Glean": "glean.com", "ZoomInfo": "zoominfo.com", "Gong": "gong.io", "6sense": "6sense.com",
    "Outreach": "outreach.ai", "Clari": "clari.com", "Harvey": "harvey.ai", "Workday": "workday.com",
    "Decagon": "decagon.ai", "Sierra": "sierra.ai", "Ada": "ada.cx", "Forethought": "forethought.ai",
    "Kustomer": "kustomer.com", "Cognigy": "cognigy.com", "Kore.ai": "kore.ai", "Parloa": "parloa.com",
    "Maven AGI": "mavenagi.com", "Gladly": "gladly.ai", "Intercom": "intercom.com", "Freshdesk": "freshworks.com",
    "Help Scout": "helpscout.com", "Zendesk": "zendesk.com", "Gorgias": "gorgias.com", "Tidio": "tidio.com",
    "Salesforce Agentforce": "salesforce.com", "Yellow.ai": "yellow.ai", "Lorikeet": "lorikeetcx.ai",
    "Siena AI": "siena.cx", "CrowdStrike Falcon": "crowdstrike.com",
}
EXTRA_DOMAINS = {"Outreach": ["outreach.io"], "Clari": ["salesloft.com"], "Gladly": ["gladly.com"],
                 "Freshdesk": ["freshdesk.com"], "Apple iCloud+": ["support.apple.com"]}


def slug(s):
    return re.sub(r"[^a-z0-9]+", "-", str(s).lower()).strip("-")


def basis_of(r):
    b = (r.get("amount_basis") or "").lower()
    if "yearly_total" in b or "per year" in b or (r.get("unit") or "").endswith("year"):
        return "yearly_total"
    if r.get("billing_period") == "monthly" or "billed_monthly" in b or "billed monthly" in b:
        return "per_month_billed_monthly"
    if r.get("billing_period") == "usage":
        return "usage"
    return "per_month_billed_annually"


def build():
    out, seen = [], set()
    for f in ("draft_AB.jsonl", "draft_C.jsonl"):
        for r in read_jsonl(GT / f):
            if r.get("status") == "needs_browser" or r.get("record_type") == "third_party":
                continue
            brand = r["brand"]
            if brand.startswith("CrowdStrike"):
                brand = "CrowdStrike Falcon"
            rec = {"brand": brand, "category": r.get("category"), "plan": r.get("plan"),
                   "billing_period": r.get("billing_period"), "unit": r.get("unit"), "amount": r.get("amount"),
                   "basis": basis_of(r) if r.get("amount") is not None else None, "currency": r.get("currency", "USD"),
                   "min_seats": r.get("min_seats"), "is_promo": bool(r.get("is_promo")), "promo_label": r.get("promo_label"),
                   "promo_expiry": r.get("promo_expiry"), "price_public": r.get("price_public", True),
                   "url": r.get("url"), "quote": r.get("quote"), "draft_confidence": r.get("confidence"),
                   "notes": r.get("notes"), "snapshot_sha": None, "gt_date": GT_DATE}
            rid = slug(f"{brand}-{rec['plan'] or 'nopub'}-{rec['billing_period'] or ''}-{'promo' if rec['is_promo'] else ''}-{rec['basis'] or ''}")
            k = 1
            base = rid
            while rid in seen:
                k += 1
                rid = f"{base}-{k}"
            seen.add(rid)
            rec["rec_id"] = rid
            out.append(rec)
    third = [r for f in ("draft_C.jsonl",) for r in read_jsonl(GT / f) if r.get("record_type") == "third_party"]
    write_jsonl(GT / "records.jsonl", out)
    write_jsonl(GT / "third_party_estimates.jsonl", third)
    return out


def load():
    return {r["rec_id"]: r for r in read_jsonl(GT / "records.jsonl")}


def verified_ids() -> set[str]:
    """Record ids ticked in gt/VERIFY.md ('- [x] `rec-id`')."""
    p = ROOT / "gt" / "VERIFY.md"
    if not p.exists():
        return set()
    return set(re.findall(r"^- \[[xX]\] `([^`]+)`", p.read_text(), re.M))


def norm_url(u: str) -> str:
    """Strip scheme, www, query, fragment, trailing slash and locale segments (/en-us/, /us/, /en/)."""
    p = urlparse(u if "://" in u else "https://" + u)
    host = p.netloc.lower().removeprefix("www.")
    path = re.sub(r"/(?:[a-z]{2}(?:[-_][a-z]{2})?)(?=/|$)", "", p.path.lower(), count=1) if re.match(r"^/[a-z]{2}([-_][a-z]{2})?(/|$)", p.path.lower()) else p.path.lower()
    return host + (path.rstrip("/") or "")


def domain(u: str) -> str:
    p = urlparse(u if "://" in u else "https://" + u)
    return p.netloc.lower().removeprefix("www.")


def brand_domains(brand):
    d = BRAND_DOMAINS.get(brand)
    return ([d] if d else []) + EXTRA_DOMAINS.get(brand, [])


if __name__ == "__main__":
    rs = build()
    print(f"{len(rs)} records -> {GT / 'records.jsonl'}")
