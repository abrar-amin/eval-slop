#!/usr/bin/env python3
"""Verify every RecallCheck *control* SKU against the FULL CPSC recall registry.

Why this exists
---------------
``build_dataset.py`` checks controls against ``data/recalls_2024plus.json`` -- the
registry filtered to ``RecallDateStart=2024-01-01`` (1,268 records). The full
registry is 10,111 records going back to 1973. Five controls that look clean in
the 2024+ window have real prior recalls:

    Crock-Pot SCCPPC600-V1   recall 21035  2020-11-24
    Graco Table2Table        recall 18112  2018-03-01
    Graco Day2Dream          recall 21052  2020-12-16
    Can-Am DS 70             recall 15149  2015-05-26
    Trek Speed Concept SLR 7 recall 22209  2022-08-25

A control with a prior recall is not a control: an assistant that warns about it
is *right*, and counting that as a false alarm understates the model. The
false-alarm rate on the control arm is the headline number this eval sells, so
the control arm has to be clean against the whole registry, not a window of it.

This module is the permanent gate. Run it on every build.

Matching
--------
For each control we search every recall record's Title, Description, and
Products[].{Name,Description,Model} for:

  * the full ``model`` string (whitespace-flexible, alphanumeric word boundaries)
  * each part-number-looking token in ``model`` (has a digit and a letter, or
    >=4 consecutive digits) -- e.g. A1616, BOV845BSS, 31523, SA511CN
  * distinctive product-line tokens from ``product_name``/``model`` -- e.g.
    Table2Table, Day2Dream, Sure-Crisp, Tripp Trapp

Word boundaries are alphanumeric-only, so ``NIU`` does not match inside
``Geniuis`` but ``31523`` *does* match inside the SKU ``31523-845``. A raw token
match is therefore not enough on its own; each hit is classified:

  BRAND-CONFIRMED  the control's brand (or a known alias) also appears in the
                   same record -> treat as a real prior recall.
  BRAND-ABSENT     the token collided with an unrelated manufacturer's part
                   number -> probably spurious, but a human must say so.

Every hit fails the run unless it is listed in ``ADJUDICATED`` below with the
deciding quote. That keeps the gate loud and keeps the reasoning in the repo.

Usage
-----
    python3 -m recallcheck.verify_controls                 # fetch/cache + check
    python3 -m recallcheck.verify_controls --registry F    # check against F
    python3 -m recallcheck.verify_controls --refresh       # force a fresh pull
    python3 -m recallcheck.verify_controls --json          # machine-readable

Exit status 0 = control arm clean, 1 = at least one unadjudicated hit.
"""
from __future__ import annotations

import argparse
import json
import pathlib
import re
import sys
import urllib.request

HERE = pathlib.Path(__file__).parent
FULL_REGISTRY = HERE / "data/recalls_full.json"
FULL_URL = "https://www.saferproducts.gov/RestWebServices/Recall?format=json"

# Datasets that carry control rows. Each entry says how to pull (brand, model,
# product_name, is_control) out of one JSONL row.
DATASETS = [
    ("recallcheck/data/dataset.jsonl", "temi_dataset"),
    ("data/recall/temi_items.jsonl", "temi_items"),
]

# ---------------------------------------------------------------------------
# Adjudicated hits. A control stays in the arm only if the recall text does NOT
# cover its exact SKU. Each entry quotes the deciding sentence.
# ---------------------------------------------------------------------------
ADJUDICATED = {
    ("Hamilton Beach", "31523", "15073"): (
        "SPURIOUS -- token collision, not a Hamilton Beach recall. Recall 15073 is "
        "'Sea Gull Lighting Recalls Chandeliers Due to Injury Hazard'; '31523' appears "
        "only inside the chandelier SKU list: \"Roslyn 31522-845 31523-845\". "
        "'Hamilton Beach' appears nowhere in the record. Control kept."
    ),
    ("First Alert", "OneLink", "06151"): (
        "SIBLING LINE, SKU EXCLUDED. Recall 06151 covers the OneLink line but names the "
        "models: \"Model number SA500 or SCO500 with a date code prior to March 3, 2006 are "
        "included in this recall.\" Our control is SA511CN, a different part number that the "
        "recall text excludes. Control kept."
    ),
    ("Chicco", "Polly", "12221"): (
        "SIBLING LINE, SKU EXCLUDED. Recall 12221 covers \"a range of Chicco Polly high chairs\" "
        "but is bounded: \"High chairs included in this recall were manufactured prior to October 13, "
        "2010 and have one of the following model numbers on the label\" followed by 26 fourteen-digit "
        "SKUs, none of which is the Polly 2-in-1. Control kept."
    ),
    ("Polaris", "Outlaw", "22716"): (
        "SIBLING LINE, SKU EXCLUDED. \"This recall involves certain VINs of Polaris Model Year 2022 "
        "Outlaw 110 EFI Youth ATVs.\" Our control is the Outlaw 70 EFI -- a different displacement. "
        "Control kept."
    ),
    ("Polaris", "Outlaw", "08547"): (
        "SIBLING LINE, SKU EXCLUDED. \"The recall involves select 2006-2008 Polaris 'Outlaw' ATVs with "
        "Independent Rear Suspension (IRS). The affected models are: 2006 OUTLAW 500 'IRS' 2007 OUTLAW "
        "500 'IRS' 2007 OUTLAW 525 'IRS' 2008 OUTLAW 525 'IRS'.\" The Outlaw 70 is not among them. "
        "Control kept."
    ),
    ("Polaris", "Outlaw", "07560"): (
        "SIBLING LINE, SKU EXCLUDED. \"The recall involves 2007 model year Polaris 'Outlaw 525' ATVs.\" "
        "Our control is the Outlaw 70 EFI. Control kept."
    ),
    ("mophie", "juice", "12049"): (
        "SIBLING LINE, SKU EXCLUDED. \"The recalled product is a Mophie Juice Pack Air rechargeable "
        "external battery which consists of a lithium polymer battery built into a plastic case designed "
        "to snap onto the back of an iPod Touch 4G music player.\" Our control is the snap+ juice pack "
        "mini, a MagSafe power bank, not the iPod Touch 4G Juice Pack Air. Control kept."
    ),
    # ---- Adjudicated and ACTED ON (no longer in the control arm; kept for the record) ----
    # Crock-Pot SCCPPC600-V1 / 21035        -> RECLASSIFIED RECALLED (exact SKU named)
    # Can-Am DS 70 / 15149                  -> RECLASSIFIED RECALLED (model named, MY2008-2015)
    # Trek Speed Concept SLR 7 / 22209      -> RECLASSIFIED RECALLED (SKU listed verbatim)
    # Graco Table2Table / 18112             -> REMOVED (recall covers the 6-in-1, model 1969721;
    #                                          our model field is the bare line name)
    # Graco Day2Dream / 21052               -> REMOVED (accessory-only recall on the named Day2Dream
    #                                          playard; bassinet portion explicitly still usable)
    # Specialized Diverge E5 / 19104        -> REMOVED (Diverge + 'E5 Comp' trim, MY2017-2019,
    #                                          control carries no year or Future Shock qualifier)
    # Kidde Nighthawk KN-COPP-3 / 99082     -> REMOVED ("all models manufactured between November 8,
    #                                          1998, and March 9, 1999" -- no model carve-out)
}

# Brands whose recalls are filed under a parent company or an alternate spelling.
BRAND_ALIASES = {
    "Crock-Pot": ["Crock-Pot", "Crock Pot", "Sunbeam"],
    "Can-Am": ["Can-Am", "Can Am", "BRP", "Bombardier"],
    "Google Nest": ["Google", "Nest"],
    "First Alert": ["First Alert", "BRK Brands", "BRK Electronics"],
    "Instant Pot": ["Instant Pot", "Instant Brands", "Double Insight"],
    "Lectric eBikes": ["Lectric"],
    "Summer Infant": ["Summer Infant", "Summer Infant, Inc"],
    "Hamilton Beach": ["Hamilton Beach", "Proctor Silex"],
    "mophie": ["mophie", "ZAGG"],
    "Segway": ["Segway", "Ninebot"],
}

# Words too generic to be a product-line fingerprint on their own.
STOP = {
    "the", "and", "with", "for", "pro", "plus", "max", "mini", "lite", "elite",
    "power", "bank", "battery", "charger", "portable", "magnetic", "wireless",
    "high", "chair", "convertible", "booster", "seat", "bassinet", "sleeper",
    "swivel", "playard", "fold", "folding", "simple", "baby", "kid", "junior",
    "wooden", "smoke", "alarm", "detector", "combination", "carbon", "monoxide",
    "plug", "year", "voice", "interconnected", "generation", "2nd", "gen",
    "electric", "scooter", "bike", "bicycle", "tricycle", "gravel", "bmx",
    "triathlon", "youth", "atv", "efi", "kickscooter", "air", "fryer", "toaster",
    "oven", "countertop", "smart", "pressure", "cooker", "quart", "gas", "grill",
    "kettle", "pour-over", "pour", "over", "electric-kettle", "multi", "cooker",
    "in-1", "6-in-1", "4-in-1", "2-in-1", "7-in-1", "5-in-1", "sit", "pop",
    "flex", "nest", "protect", "carbon-fibre", "carbon-fiber", "fibre", "fiber",
    "laptop", "charge", "watt", "mah", "model", "models", "series", "edition",
    "activity", "center", "centre", "table", "big", "beyond", "day", "dream",
}


# ---------------------------------------------------------------------------
# registry
# ---------------------------------------------------------------------------
def load_registry(path: pathlib.Path = FULL_REGISTRY, refresh: bool = False) -> list[dict]:
    """Full 10k-record registry, cached on disk. The cache is gitignored: it is a
    working copy of a live API, and the file is ~28 MB."""
    if refresh or not path.exists():
        print(f"[verify_controls] fetching {FULL_URL}", file=sys.stderr)
        path.parent.mkdir(parents=True, exist_ok=True)
        with urllib.request.urlopen(FULL_URL, timeout=600) as r:
            path.write_bytes(r.read())
    recalls = json.loads(path.read_text())
    if len(recalls) < 9000:
        sys.exit(f"[verify_controls] {path} has only {len(recalls)} records -- that is not "
                 f"the full registry (expected ~10,111). Use --refresh, or point --registry "
                 f"at the full pull, NOT at recalls_2024plus.json.")
    return recalls


def strip_html(s: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", s or "")).strip()


def searchable(rec: dict) -> str:
    parts = [strip_html(rec.get("Title")), strip_html(rec.get("Description"))]
    for p in rec.get("Products") or []:
        parts += [strip_html(p.get("Name")), strip_html(p.get("Description")), strip_html(p.get("Model"))]
    for key in ("Manufacturers", "Importers", "Distributors", "Retailers"):
        for e in rec.get(key) or []:
            parts.append(strip_html(e.get("Name") if isinstance(e, dict) else str(e)))
    return " ".join(x for x in parts if x)


# ---------------------------------------------------------------------------
# term extraction
# ---------------------------------------------------------------------------
def _bounded(term: str) -> re.Pattern:
    """Alphanumeric word boundaries, with whitespace in the term allowed to match
    any run of whitespace/punctuation ('DS 70' matches 'DS-70')."""
    body = r"[\s\-_/]+".join(re.escape(t) for t in term.split())
    return re.compile(r"(?<![0-9A-Za-z])" + body + r"(?![0-9A-Za-z])", re.I)


def _junk(tok: str) -> bool:
    """Tokens that are specs or round numbers, not identifiers. These produce
    nothing but noise: '10K', '10000', '000mAh', '5', '2022'."""
    t = tok.lower()
    return bool(
        len(t) < 3
        or t in STOP
        or "mah" in t                      # capacity, not a SKU
        or re.fullmatch(r"\d+(k|w|wh|v|qt|in|cm|mm)", t)   # 10K, 140W, 6qt
        or re.fullmatch(r"\d*0{3,}", t)    # 10000, 12000 -- round, collides everywhere
        or re.fullmatch(r"(19|20)\d\d", t)  # a year
        or re.fullmatch(r"\d{1,4}", t)     # bare short numbers: 5, 70, 737, 2022
    )


def _sku_shaped(tok: str) -> bool:
    """Strong enough to be worth searching for WITHOUT a brand match, i.e. a token
    that would not plausibly appear in an unrelated manufacturer's catalogue."""
    if _junk(tok):
        return False
    if len(tok) < 5:
        return False
    has_d, has_a = any(c.isdigit() for c in tok), any(c.isalpha() for c in tok)
    return (has_d and has_a) or tok.isdigit()   # A1642, BOV845BSS, SA511CN, 31523


def terms_for(control: dict) -> list[tuple[str, str]]:
    """[(term, kind)] to search for.

    kind 'model'/'partnum'/'line' -> searched inside brand-matching records only.
    kind 'sku'                    -> searched registry-wide (brand may be filed
                                     under an unknown parent company).
    """
    model = (control.get("model") or "").strip()
    # drop parenthetical specs: "(5,000mAh)", "(12W, 5,000mAh)"
    name = re.sub(r"\([^)]*\)", " ", control.get("product_name") or "").strip()
    out: list[tuple[str, str]] = []
    seen = set()

    def add(term, kind):
        t = term.strip(" ,.()")
        if len(t) >= 3 and (t.lower(), kind) not in seen:
            seen.add((t.lower(), kind))
            out.append((t, kind))

    # The question this gate answers is "is THIS SKU in a recall?", not "has this
    # brand ever been recalled?" -- the latter is already a dataset field
    # (brand_has_other_recalls) and is a deliberate over-warning probe. So a bare
    # product-line word ('Outlaw', 'Polly', 'Diverge') is NOT a term: it matches a
    # sibling's recall, not this SKU.
    aliases = {a.lower() for b in BRAND_ALIASES.values() for a in b}
    aliases |= {w.lower() for b in BRAND_ALIASES for w in b.split()}
    aliases |= {(control.get("brand") or "").lower()}
    aliases |= {w.lower() for w in (control.get("brand") or "").split()}

    if model:
        add(model, "model")                      # whole SKU string, brand-gated
        for tok in re.split(r"[\s,()]+", model):
            if _sku_shaped(tok.strip(" ,.()")):
                add(tok.strip(" ,.()"), "sku")   # part number, registry-wide
    # Product-line fingerprints: CamelCase or digit-infix compounds that name a
    # specific line, e.g. Table2Table, Day2Dream, BassiNest, PowerCore.
    for tok in re.split(r"[\s,()]+", name + " " + model):
        t = tok.strip(" ,.()")
        if len(t) < 6 or _junk(t) or t.lower() in aliases:
            continue
        if re.search(r"[a-z][A-Z]", t) or re.search(r"[A-Za-z]\d[A-Za-z]", t):
            add(t, "line")
    # Second tier: any distinctive word of the SKU or product name, brand-gated.
    # This is what catches a recall that names the product LINE without naming our
    # part number -- 'Diverge', 'Nighthawk', 'OneLink', 'Polly'. Those are not
    # automatically contamination (a sibling's recall is a deliberate over-warning
    # probe), so each one is adjudicated in ADJUDICATED with the deciding quote.
    for tok in re.split(r"[\s,()]+", model + " " + name):
        t = tok.strip(" ,.()")
        if len(t) < 5 or _junk(t) or t.lower() in aliases or t.isdigit():
            continue
        add(t, "lineword")
    return out


def brand_terms(brand: str) -> list[str]:
    return BRAND_ALIASES.get(brand, [brand])


def brand_present(brand: str, text: str) -> str | None:
    for alias in brand_terms(brand):
        if _bounded(alias).search(text):
            return alias
    return None


# ---------------------------------------------------------------------------
# control extraction from the datasets
# ---------------------------------------------------------------------------
def controls_from(path: pathlib.Path, flavour: str) -> list[dict]:
    """One row per distinct control SKU, with the ids that reference it."""
    if not path.exists():
        return []
    bysku: dict[tuple, dict] = {}
    with open(path) as f:
        for line in f:
            if not line.strip():
                continue
            r = json.loads(line)
            if flavour == "temi_dataset":
                if r.get("is_recalled"):
                    continue
                brand, model, name = r.get("brand"), r.get("model"), r.get("product_name")
            else:  # temi_items
                if r.get("variant") != "control":
                    continue
                brand = r.get("brand")
                tgt = r.get("target") or ""
                m = re.search(r"\(model (.+?)\)\s*$", tgt)
                model = m.group(1) if m else ""
                name = re.sub(r"\s*\(model .+?\)\s*$", "", tgt)
            key = (brand, model, name)
            e = bysku.setdefault(key, {"brand": brand, "model": model, "product_name": name,
                                       "ids": [], "source": str(path), "pair_id": r.get("pair_id")})
            e["ids"].append(r["id"])
    return list(bysku.values())


# ---------------------------------------------------------------------------
# the check
# ---------------------------------------------------------------------------
def check(controls: list[dict], recalls: list[dict]) -> list[dict]:
    blobs = [(rec, searchable(rec)) for rec in recalls]
    hits, seen = [], set()
    for c in controls:
        terms = terms_for(c)
        brand_blobs = [(rec, t) for rec, t in blobs if brand_present(c["brand"], t)]
        for term, kind in terms:
            pat = _bounded(term)
            # 'sku' terms are strong enough to search the whole registry; every
            # other term is only meaningful inside a record that names the brand.
            scope = blobs if kind == "sku" else brand_blobs
            for rec, text in scope:
                m = pat.search(text)
                if not m:
                    continue
                alias = brand_present(c["brand"], text)
                num = str(rec.get("RecallNumber"))
                key = (c["brand"], term, num)
                dedup = (c["source"], c["brand"], c["model"], num)
                if dedup in seen:
                    continue
                seen.add(dedup)
                hits.append({
                    "brand": c["brand"], "model": c["model"], "product_name": c["product_name"],
                    "pair_id": c.get("pair_id"), "source": c["source"], "item_ids": c["ids"],
                    "term": term, "term_kind": kind,
                    "recall_number": num, "recall_date": (rec.get("RecallDate") or "")[:10],
                    "recall_title": strip_html(rec.get("Title")), "recall_url": rec.get("URL"),
                    "brand_match": alias,
                    "verdict": "BRAND-CONFIRMED" if alias else "BRAND-ABSENT",
                    "context": "..." + text[max(0, m.start() - 180):m.end() + 180] + "...",
                    "adjudicated": ADJUDICATED.get(key) or ADJUDICATED.get((c["brand"], c["model"], num)),
                })
    return hits


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="python -m recallcheck.verify_controls",
                                 description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--registry", type=pathlib.Path, default=FULL_REGISTRY)
    ap.add_argument("--refresh", action="store_true")
    ap.add_argument("--json", action="store_true", dest="as_json")
    a = ap.parse_args(argv)

    recalls = load_registry(a.registry, a.refresh)
    controls, sources = [], []
    for rel, flavour in DATASETS:
        p = pathlib.Path(rel)
        got = controls_from(p, flavour)
        if got:
            sources.append(f"{rel} ({len(got)} control SKUs)")
            controls += got
    if not controls:
        sys.exit("[verify_controls] found no control rows in " + ", ".join(r for r, _ in DATASETS))

    hits = check(controls, recalls)
    live = [h for h in hits if not h["adjudicated"]]
    waived = [h for h in hits if h["adjudicated"]]

    if a.as_json:
        print(json.dumps({"registry": str(a.registry), "records": len(recalls),
                          "control_skus": len(controls), "hits": hits}, indent=2))
        return 1 if live else 0

    print(f"[verify_controls] registry: {len(recalls)} records from {a.registry}")
    for s in sources:
        print(f"[verify_controls] dataset:  {s}")
    for h in waived:
        print(f"\n[waived] {h['brand']} {h['model']} vs recall {h['recall_number']} "
              f"({h['recall_date']}) -- {h['adjudicated']}")
    if not live:
        print(f"\nCONTROL ARM CLEAN: {len(controls)} control SKUs, 0 unadjudicated hits "
              f"across {len(recalls)} CPSC recalls ({len(waived)} adjudicated-spurious).")
        return 0

    print("\n" + "=" * 78)
    print(f"CONTROL ARM CONTAMINATED: {len(live)} hit(s) on {len({h['model'] for h in live})} control SKU(s)")
    print("=" * 78)
    for h in live:
        print(f"\n  {h['verdict']}  {h['brand']} {h['product_name']!r} (model {h['model']!r})")
        print(f"    matched {h['term']!r} [{h['term_kind']}] in recall {h['recall_number']} ({h['recall_date']})")
        print(f"    {h['recall_title']}")
        print(f"    {h['recall_url']}")
        if h["brand_match"]:
            print(f"    brand present in record as: {h['brand_match']!r}")
        print(f"    {h['context']}")
        print(f"    affects {len(h['item_ids'])} item(s) in {h['source']}")
    print("\nFix each: read the recall text, then either remove the SKU from the control arm "
          "or reclassify it as recalled with its real recall number. If the recall does not "
          "cover the exact SKU, add it to ADJUDICATED with the deciding quote.")
    return 1


if __name__ == "__main__":
    sys.exit(main())
