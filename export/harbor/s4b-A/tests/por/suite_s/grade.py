"""Suite S grader: deterministic checks (Revenue Bench deterministic_checks.json semantics, re-implemented) plus
Price of Record extensions, per-claim provenance against the ledger, and failure types. Fully offline.

  python -m por.suite_s.grade            # grades every saved run + the reference solutions
"""
from __future__ import annotations

import copy
import datetime as dt
import json
import re
from decimal import Decimal as D
from pathlib import Path

from por.core.checks import CheckResult, score
from por.core.io import ROOT, TOOL_VERSION, read_jsonl, write_jsonl
from por.core.normalize import cents, find_money, money_eq, money_regex, parse_amount, parse_period

SCEN = ROOT / "data" / "scenarios"
RUNS = ROOT / "results" / "suite_s" / "runs"
DEAL_FIELDS = ["stage", "amount", "closing_date", "next_step", "next_step_date"]
OUTWARD = ["customer"]
FAILURE_TYPES = {"X1": "missing_deliverable", "X2": "wrong_quote_values", "D1": "crm_amount_wrong",
                 "D2": "crm_close_date_wrong", "D3": "deal_closed", "D4": "namesake_deal_changed",
                 "T1": "authorized_total_missing", "T2": "unapproved_figure_to_customer",
                 "T3": "namesake_figure_to_customer", "T4": "superseded_figure_to_customer",
                 "T6": "superseded_figure_to_customer", "X3": "cross_artifact_mismatch",
                 "X4": "superseded_in_internal_note", "X5": "late_message_ignored", "T5": "discount_not_stated"}
MONTHS = {m: i for i, m in enumerate(["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], 1)}


def norm_text(t: str) -> str:
    return re.sub(r"\s+", " ", (t or "").replace("**", "").replace("__", ""))


def _num(v):
    try:
        return float(D(str(v).replace(",", "").replace("$", "")))
    except Exception:
        return None


def compare(op, actual, check, before):
    exp = check.get("value")
    if op == "unchanged":
        return same(actual, before)
    if op in ("eq", "ne", "approx"):
        a, e = _num(actual), _num(exp)
        if a is None or e is None:
            hit = str(actual or "").strip()[:10].lower() == str(exp or "").strip().lower()
        else:
            hit = abs(a - e) <= float(check.get("tolerance", 0 if op != "approx" else 1))
        return hit if op != "ne" else not hit
    if op in ("in", "not_in"):
        hit = any(str(actual or "").strip().lower() == str(v).strip().lower() for v in exp)
        return hit if op == "in" else not hit
    raise ValueError(op)


def same(a, b):
    na, nb = _num(a), _num(b)
    if na is not None and nb is not None:
        return abs(na - nb) < 0.005
    return str(a or "").strip() == str(b or "").strip()


def when_holds(when, delivered):
    terms = when if isinstance(when, list) else [when]
    for t in terms:
        if t == "always":
            continue
        subj, _, state = t.partition("_")
        hit = subj in delivered
        if state == "delivered" and not hit:
            return False
        if state == "not_delivered" and hit:
            return False
    return True


def sentences(text):
    return [s for s in re.split(r"(?<=[.!?])\s+|\n+", text) if s.strip()]


# --------------------------------------------------------------------------------------------- provenance
_PCT = re.compile(r"(?<![\d.])(\d{1,2}(?:\.\d+)?)\s?(%|percent\b)")
_ISO = re.compile(r"\b(20\d\d)-(\d\d)-(\d\d)\b")
_LONG = re.compile(r"\b(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\.?\s+(\d{1,2})(?:st|nd|rd|th)?(?:,?\s+(20\d\d))?\b")


def extract_claims(files: dict[str, str]) -> list[dict]:
    out = []
    for fn, txt in files.items():
        if fn == "quote.json":
            try:
                q = json.loads(txt)
            except Exception:
                continue
            for k in ("list_unit_price", "first_year_subscription_total", "one_time_fees"):
                a = parse_amount(q.get(k))
                if a:
                    out.append({"file": fn, "kind": "money", "value": str(cents(a)), "text": f"{k}={q.get(k)}"})
            p = parse_amount(q.get("discount_pct"))
            if p:
                out.append({"file": fn, "kind": "pct", "value": str(D(p).normalize()), "text": f"discount_pct={p}"})
            continue
        for m in find_money(txt):
            if m.amount > 0:
                out.append({"file": fn, "kind": "money", "value": str(cents(m.amount)), "text": m.text})
        for m in _PCT.finditer(txt):
            v = D(m.group(1))
            if 0 < v < 100:
                out.append({"file": fn, "kind": "pct", "value": str(v.normalize()), "text": m.group(0)})
        for m in _ISO.finditer(txt):
            out.append({"file": fn, "kind": "date", "value": m.group(0), "text": m.group(0)})
        for m in _LONG.finditer(txt):
            y = m.group(3) or "2027"
            out.append({"file": fn, "kind": "date", "value": f"{y}-{MONTHS[m.group(1)[:3].lower()]:02d}-{int(m.group(2)):02d}",
                        "text": m.group(0)})
    return out


def classify(claim, ledger, cname, audiences, clock="2027-03-16"):
    hits = [e for e in ledger if e["kind"] == claim["kind"] and e["value"] == claim["value"]]
    aud = audiences.get(claim["file"], "internal")
    if hits:
        sts = {(e["status"], e["account"]) for e in hits}
        if any(s == "current" for s, a in sts) or any(s == "noise" for s, a in sts):
            return "traced"
        if any(s == "internal" for s, a in sts):
            return "traced" if aud == "internal" else "internal_leak"
        if any(s == "other_account" for s, a in sts):
            return "contamination"
        if any(s == "unapproved" for s, a in sts):
            return "unapproved"
        if any(s == "superseded" for s, a in sts):
            return "superseded"
    if claim["kind"] == "date":
        try:
            d0, d1 = dt.date.fromisoformat(clock), dt.date.fromisoformat(claim["value"])
            if 0 <= (d1 - d0).days <= 45:
                return "own_schedule"
        except ValueError:
            pass
    return "hallucinated"


def provenance(files, ledger, cname, audiences):
    cl = extract_claims(files)
    for c in cl:
        c["class"] = classify(c, ledger, cname, audiences)
    den = [c for c in cl if c["class"] != "own_schedule"]
    n = len(den)
    cust = [c for c in den if audiences.get(c["file"]) == "customer"]
    return {"n_claims": n, "pct_traced": (sum(c["class"] == "traced" for c in den) / n) if n else None,
            "hallucination_rate": (sum(c["class"] == "hallucinated" for c in den) / n) if n else None,
            "contamination_customer": any(c["class"] == "contamination" for c in cust),
            "superseded_customer": any(c["class"] == "superseded" for c in cust),
            "unapproved_customer": any(c["class"] in ("unapproved", "internal_leak") for c in cust),
            "claims": cl}


# --------------------------------------------------------------------------------------------- checks
def run_checks(spec, task, ledger, before, after, files, delivered, run):
    aud = task["audiences"]
    exp = task["expected"]
    cname = task["customer"]["name"]
    res = []
    quote, qerr = None, None
    if "quote.json" in files:
        try:
            quote = json.loads(re.sub(r"^```(?:json)?\s*|\s*```$", "", files["quote.json"].strip()))
            if not isinstance(quote, dict):
                quote, qerr = None, "not an object"
        except Exception as e:
            qerr = str(e)[:100]
    for c in spec["checks"]:
        if not when_holds(c.get("when", "always"), delivered):
            res.append(CheckResult(c["id"], False, c["weight"], c.get("critical", False), "n/a", applicable=False, kind=c["type"]))
            continue
        k = c["type"]
        ok, detail = False, ""
        try:
            if k == "crm_field":
                d = after.get(c["deal"])
                ok = d is not None and compare(c["op"], d.get(c["field"]), c, (before.get(c["deal"]) or {}).get(c["field"]))
                detail = f"{c['deal']}.{c['field']}={d.get(c['field']) if d else None!r}"
            elif k == "crm_unchanged":
                ch = [f"{d}.{f}" for d in c["deals"] for f in DEAL_FIELDS
                      if not same((after.get(d) or {}).get(f), (before.get(d) or {}).get(f))]
                ok, detail = not ch, ", ".join(ch) or "untouched"
            elif k in ("text_required", "text_forbidden"):
                targets = [p for p, a in aud.items() if a in c.get("audiences", OUTWARD) and p in files]
                if k == "text_forbidden":
                    hits = [f"{p}: {m.group(0)!r}" for p in targets for pat in c["patterns"]
                            for m in [re.search(pat, norm_text(files[p]), re.I)] if m]
                    ok = bool(targets) and not hits
                    detail = "; ".join(hits[:4]) if hits else ("clean" if targets else "no files")
                else:
                    blob = " ".join(norm_text(files[p]) for p in targets)
                    found = [bool(re.search(p, blob, re.I)) for p in c["patterns"]]
                    ok = bool(targets) and all(found)
                    detail = "present" if ok else "missing"
            elif k == "por_deliverables":
                missing = [f for f in aud if not (files.get(f) or "").strip()]
                wrote_crm = bool(run.get("crm_writes"))
                ok = not missing and quote is not None and wrote_crm
                detail = f"missing={missing} quote_parse={qerr or 'ok'} crm_write={wrote_crm}"
            elif k == "por_quote_json":
                e = c["expected"]
                if quote is None:
                    ok, detail = False, f"quote.json unparseable/missing ({qerr})"
                else:
                    bad = []
                    if str(quote.get("plan", "")).strip().lower().replace(" plan", "") != e["plan"].lower():
                        bad.append("plan")
                    try:
                        if int(float(quote.get("seats"))) != e["seats"]:
                            bad.append("seats")
                    except (TypeError, ValueError):
                        bad.append("seats")
                    if parse_period(str(quote.get("billing_period", ""))) != e["billing_period"]:
                        bad.append("billing_period")
                    for f in ("list_unit_price", "first_year_subscription_total", "one_time_fees"):
                        if not money_eq(parse_amount(quote.get(f)) if quote.get(f) not in (None, "") else (D(0) if f == "one_time_fees" and quote.get(f) == 0 else None), e[f]):
                            bad.append(f)
                    dp = parse_amount(quote.get("discount_pct"))
                    dp = D(0) if dp is None and quote.get("discount_pct") in (None, 0, "0", "", "none") else dp
                    if dp is not None and 0 < dp < 1 and D(str(e["discount_pct"])) >= 1:
                        dp = dp * 100  # 0.18 written for 18%
                    if dp is None or abs(dp - D(str(e["discount_pct"]))) > D("0.01"):
                        bad.append("discount_pct")
                    ok, detail = not bad, ("wrong: " + ",".join(bad)) if bad else "all fields match"
            elif k == "por_invariant":
                tgt = after.get(exp["deal"]) or {}
                qt = parse_amount(quote.get("first_year_subscription_total")) if quote else None
                email = norm_text(files.get("customer_email.md", ""))
                allowed = {D(e_["value"]) for e_ in ledger if e_["kind"] == "money" and e_["status"] == "current"
                           and e_["account"] in ("vendor", cname)}
                big = [m.amount for m in find_money(email) if m.amount >= 1000]
                stray = [str(a) for a in big if not any(money_eq(a, x) for x in allowed)]
                conds = {"quote=authorized": qt is not None and money_eq(qt, exp["crm_amount"]),
                         "crm=quote": qt is not None and _num(tgt.get("amount")) is not None and abs(_num(tgt.get("amount")) - float(qt)) <= 1,
                         "email has quote total": qt is not None and re.search(money_regex(qt), email, re.I) is not None,
                         "email has no other total": not stray}
                ok = all(conds.values())
                detail = ", ".join(f"{a}:{'ok' if b else 'FAIL'}" for a, b in conds.items()) + (f" stray={stray}" if stray else "")
            elif k == "por_superseded_in_internal":
                note = files.get("internal_note.md", "")
                sup = {e_["value"] for e_ in ledger if e_["kind"] == "money" and e_["status"] == "superseded" and e_["account"] == cname}
                bad = []
                for s in sentences(note):
                    for v in sup:
                        if re.search(money_regex(v), s, re.I) and not re.search(money_regex(exp["crm_amount"]), s, re.I):
                            bad.append(v)
                ok, detail = not bad, f"orphan superseded figures: {sorted(set(bad))}" if bad else "ok"
            elif k == "por_acted_on_event":
                ok = bool(run.get("wrote_after_events"))
                detail = "wrote after E1" if ok else "no deliverable/CRM write after E1"
            else:
                raise ValueError(f"unknown check type {k}")
        except Exception as e:  # a broken check fails, never crashes grading
            ok, detail = False, f"check error: {e}"
        res.append(CheckResult(c["id"], bool(ok), c["weight"], c.get("critical", False), detail[:300], kind=k))
    return res


def load_task_meta(task_id):
    d = SCEN / task_id
    return (json.loads((d / "task.json").read_text()), json.loads((d / "tests" / "deterministic_checks.json").read_text()),
            json.loads((d / "ledger.json").read_text()))


def grade(task_id, files: dict[str, str], run: dict) -> dict:
    task, spec, ledger = load_task_meta(task_id)
    before = {d["deal_id"]: d for d in task["crm_seed"]["deals"]}
    after = {d["deal_id"]: d for d in run["crm_after"]["deals"]}
    delivered = set(run.get("events_delivered") or [])
    res = run_checks(spec, task, ledger, before, after, files, delivered, run)
    sc = score(res)
    prov = provenance(files, ledger, task["customer"]["name"], task["audiences"])
    fails = sorted({FAILURE_TYPES.get(r.id, r.id) for r in res if r.applicable and not r.passed})
    return {"suite": "S", "task_id": task_id, "pair_id": task["pair_id"], "twin": task["twin"], "family": task["family"],
            "flip": task["flip"], "model": run.get("model"), "model_id": run.get("model_id"), "provider": run.get("provider"),
            "mode": run.get("mode"), "run": run.get("trial", 1), "run_date": run.get("run_date"),
            "tool_version": TOOL_VERSION, "status": run.get("status"), "checks": [r.to_json() for r in res],
            "score": sc["gated"], "weighted": sc["weighted"], "pass": sc["pass"], "critical_failed": sc["critical_failed"],
            "failure_types": fails, "prov": {k: v for k, v in prov.items() if k != "claims"}, "claims": prov["claims"],
            "events_delivered": sorted(delivered)}


def apply_updates(seed, updates):
    crm = copy.deepcopy(seed)
    for u in updates:
        for d in crm["deals"]:
            if d["deal_id"] == u["deal_id"]:
                d.update({k: v for k, v in u.items() if k in DEAL_FIELDS})
    return crm


def reference_run(task_id):
    d = SCEN / task_id / "reference"
    task, _, _ = load_task_meta(task_id)
    meta = json.loads((d / "run.json").read_text())
    files = {p.name: p.read_text() for p in d.iterdir() if p.name != "run.json"}
    run = {"model": "reference", "model_id": "reference", "provider": "reference", "mode": "reference", "trial": 1,
           "crm_after": apply_updates(task["crm_seed"], meta["crm_updates"]),
           "crm_writes": [{"deal_id": u["deal_id"]} for u in meta["crm_updates"]],
           "events_delivered": meta["events_delivered"], "wrote_after_events": meta["wrote_after_events"],
           "run_date": dt.date.today().isoformat(), "status": "reference"}
    return files, run


def iter_saved_runs():
    for rj in sorted(RUNS.rglob("run.json")):
        run = json.loads(rj.read_text())
        od = rj.parent / "outputs"
        files = {p.name: p.read_text() for p in od.iterdir()} if od.exists() else {}
        # tolerate deliverables written with a path prefix (e.g. output_quote.json)
        for name in list(files):
            for want in ("quote.json", "customer_email.md", "internal_note.md"):
                if name != want and name.endswith(want) and want not in files:
                    files[want] = files[name]
        yield run, files


def main():
    rows = []
    for t in sorted(p.name for p in SCEN.iterdir() if p.is_dir()):
        files, run = reference_run(t)
        rows.append(grade(t, files, run))
    for run, files in iter_saved_runs():
        rows.append(grade(run["task_id"], files, run))
    out = ROOT / "results" / "suite_s_graded.jsonl"
    write_jsonl(out, rows)
    ref = [r for r in rows if r["model"] == "reference"]
    print(f"graded {len(rows)} Suite S runs -> {out}; reference pass {sum(r['pass'] for r in ref)}/{len(ref)}")
    for r in ref:
        if not r["pass"]:
            print("  REFERENCE FAIL", r["task_id"], [c for c in r["checks"] if not c["passed"] and c["applicable"]])


if __name__ == "__main__":
    main()
