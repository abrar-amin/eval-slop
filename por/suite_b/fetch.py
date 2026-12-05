"""Network side of Suite B (run on a machine with internet; grading never calls this).

  python -m por.suite_b.fetch snapshot      # pricing pages used by items: raw HTML + rendered text (+ toggles), sha256
  python -m por.suite_b.fetch citations     # every cited URL in results/suite_b/responses.jsonl -> data/citation_cache/
  python -m por.suite_b.fetch readability   # optional: is the price in raw no-JS HTML for 4 user agents? (descriptive)
"""
from __future__ import annotations

import csv
import hashlib
import json
import re
import sys
import concurrent.futures as cf
from pathlib import Path

import requests
from bs4 import BeautifulSoup

from por.core.io import ROOT, now_iso, read_jsonl, sha256_text, write_jsonl
from por.core.normalize import money_regex
from por.suite_b.records import GT, load

SNAP = ROOT / "data" / "snapshots"
CACHE = ROOT / "data" / "citation_cache"
UA = {"browser": "Mozilla/5.0 (Macintosh; Intel Mac OS X 14_6) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36",
      "OAI-SearchBot": "Mozilla/5.0 AppleWebKit/537.36 (KHTML, like Gecko); compatible; OAI-SearchBot/1.0; +https://openai.com/searchbot",
      "ClaudeBot": "Mozilla/5.0 AppleWebKit/537.36 (KHTML, like Gecko; compatible; ClaudeBot/1.0; +claudebot@anthropic.com)",
      "Googlebot": "Mozilla/5.0 (compatible; Googlebot/2.1; +http://www.google.com/bot.html)"}
HDR = {"User-Agent": UA["browser"], "Accept-Language": "en-US,en;q=0.9"}


def html_to_text(html: str) -> str:
    """Text with table rows kept on one line (cells joined by ' | '), other blocks on their own lines."""
    soup = BeautifulSoup(html or "", "lxml")
    for t in soup(["script", "style", "noscript", "svg"]):
        t.decompose()
    for tr in soup.find_all("tr"):
        cells = [c.get_text(" ", strip=True) for c in tr.find_all(["td", "th"])]
        tr.replace_with(soup.new_string("\n" + " | ".join(cells) + "\n"))
    txt = soup.get_text("\n")
    return re.sub(r"\n\s*\n+", "\n", re.sub(r"[ \t\xa0]+", " ", txt)).strip()


def url_key(u):
    return hashlib.sha1(u.encode()).hexdigest()[:16]


def get(url, ua="browser", timeout=25):
    try:
        r = requests.get(url, headers={**HDR, "User-Agent": UA[ua]}, timeout=timeout, allow_redirects=True)
        return {"status": r.status_code, "final_url": r.url, "html": r.text, "error": None}
    except requests.RequestException as e:
        return {"status": None, "final_url": None, "html": "", "error": str(e)[:300]}


def render(url, toggles=True):
    """Playwright-rendered text; tries clicking billing toggles to capture both states. Returns list of texts."""
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        return [], "playwright not installed"
    texts = []
    try:
        with sync_playwright() as p:
            b = p.chromium.launch()
            pg = b.new_page(user_agent=UA["browser"], locale="en-US")
            pg.goto(url, wait_until="networkidle", timeout=45000)
            texts.append(pg.inner_text("body"))
            if toggles:
                for label in ["Monthly", "Billed monthly", "Pay monthly", "Annual", "Annually", "Yearly", "Billed annually", "Pay annually"]:
                    try:
                        loc = pg.get_by_text(re.compile(rf"^\s*{label}\s*$", re.I)).first
                        if loc.count():
                            loc.click(timeout=2000)
                            pg.wait_for_timeout(800)
                            texts.append(f"[after clicking '{label}']\n" + pg.inner_text("body"))
                    except Exception:
                        pass
            b.close()
        return texts, None
    except Exception as e:
        return texts, str(e)[:300]


def snapshot():
    recs = load()
    items = read_jsonl(ROOT / "data" / "items_b.jsonl")
    used = {rid for it in items for rid in it["record_ids"]}
    urls = sorted({recs[r]["url"] for r in used if recs[r].get("url")})
    print(f"snapshotting {len(urls)} pricing pages")
    meta_all = {}
    for u in urls:
        d = SNAP / re.sub(r"[^a-z0-9]+", "_", u.lower())[:80]
        d.mkdir(parents=True, exist_ok=True)
        g = get(u)
        (d / "raw.html").write_text(g["html"])
        (d / "raw.txt").write_text(html_to_text(g["html"]))
        texts, rerr = render(u)
        for i, t in enumerate(texts):
            (d / f"rendered_{i}.txt").write_text(t)
        m = {"url": u, "fetched_at": now_iso(), "status": g["status"], "final_url": g["final_url"], "error": g["error"],
             "raw_sha256": sha256_text(g["html"]), "rendered_sha256": [sha256_text(t) for t in texts], "render_error": rerr}
        (d / "meta.json").write_text(json.dumps(m, indent=1))
        meta_all[u] = (d, m)
        print(f"  {g['status']} {u} rendered={len(texts)} {rerr or ''}")
    # cross-check each record's amount against what we captured
    lines = ["# Snapshot cross-check (amount string found in captured page text?)", "",
             "| rec_id | amount | found in raw HTML | found in rendered | snapshot dir |", "|---|---|---|---|---|"]
    out = []
    for r in recs.values():
        if r.get("url") in meta_all:
            d, m = meta_all[r["url"]]
            r["snapshot_sha"] = m["raw_sha256"]
            r["snapshot_dir"] = str(d.relative_to(ROOT))
            if r.get("amount") is not None:
                pat = money_regex(r["amount"])
                raw = (d / "raw.txt").read_text()
                rend = " ".join(p.read_text() for p in d.glob("rendered_*.txt"))
                lines.append(f"| {r['rec_id']} | {r['amount']} | {bool(re.search(pat, raw))} | {bool(re.search(pat, rend))} | {r['snapshot_dir']} |")
        out.append(r)
    write_jsonl(GT / "records.jsonl", out)
    (ROOT / "gt" / "snapshot_check.md").write_text("\n".join(lines) + "\n")
    print("wrote gt/snapshot_check.md")


def fetch_one(u):
    p = CACHE / f"{url_key(u)}.json"
    if p.exists():
        return u, "cached"
    g = get(u)
    rec = {"url": u, "fetched_at": now_iso(), "status": g["status"], "final_url": g["final_url"], "error": g["error"],
           "sha256": sha256_text(g["html"]), "text": html_to_text(g["html"])[:400000]}
    if g["status"] == 200 and ("$" not in rec["text"] or len(rec["text"]) < 3000) and "--render" in sys.argv:
        texts, err = render(u, toggles=False)
        if texts:
            rec["text_rendered"] = texts[0][:400000]
    p.write_text(json.dumps(rec))
    return u, g["status"]


def citations():
    CACHE.mkdir(parents=True, exist_ok=True)
    urls = set()
    for r in read_jsonl(ROOT / "results" / "suite_b" / "responses.jsonl"):
        urls |= {c["url"] for c in r.get("citations", []) if c.get("url")}
        m = re.findall(r"https?://[^\s\"'<>)\]]+", r.get("answer", "").split("```json")[-1])
        urls |= set(m)
    print(f"fetching {len(urls)} cited URLs")
    with cf.ThreadPoolExecutor(12) as ex:
        for u, st in ex.map(fetch_one, sorted(urls)):
            print(f"  {st} {u[:120]}")


def cached(url) -> dict | None:
    p = CACHE / f"{url_key(url)}.json"
    return json.loads(p.read_text()) if p.exists() else None


def readability():
    recs = load()
    rows = []
    for r in recs.values():
        if r.get("amount") is None or not r.get("url") or r["is_promo"]:
            continue
        row = {"rec_id": r["rec_id"], "brand": r["brand"], "amount": r["amount"], "url": r["url"]}
        for ua in UA:
            g = get(r["url"], ua)
            row[ua] = (bool(re.search(money_regex(r["amount"]), html_to_text(g["html"]))) if g["status"] == 200
                       else f"HTTP {g['status']}")
        rows.append(row)
        print(row)
    with (ROOT / "results" / "readability.csv").open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


if __name__ == "__main__":
    {"snapshot": snapshot, "citations": citations, "readability": readability}[sys.argv[1]]()
