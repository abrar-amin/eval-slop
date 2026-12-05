"""Report: per-suite tables with 95% cluster-bootstrap CIs, the headline (one stat per suite, never pooled across
suites), charts, quoted failing pairs, results/summary.csv and results/RESULTS.md.

  python -m por.report
"""
from __future__ import annotations

import csv
import re
import statistics
from collections import defaultdict

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from por.core.io import ROOT, read_jsonl
from por.core.pairs import pair_results, pair_summary
from por.core.schema import extract_final_json, prose_part, sentence_spans
from por.core.normalize import money_regex
from por.core.stats import cluster_bootstrap, fmt_ci, pass_hat_k

RES = ROOT / "results"
FIG = RES / "figures"
BLUE, ORANGE, INK, INK2, GRID = "#257de0", "#f47230", "#191919", "#666666", "#e6e6e6"
SERIES = ["#257de0", "#f47230", "#00b894", "#f2a600"]
BASELINE_PREFIX = ("baseline", "reference", "synthetic")


def is_model(name):
    return not str(name).startswith(BASELINE_PREFIX)


def rate(rows, f):
    rows = list(rows)
    return sum(1 for r in rows if f(r)) / len(rows) if rows else float("nan")


def ci(rows, f, cluster):
    rows = [r for r in rows if r.get(cluster) is not None]
    return cluster_bootstrap(rows, lambda r: 1.0 if f(r) else 0.0, cluster) if rows else (float("nan"),) * 3


def pairs_with_ci(rows, key=("model", "run")):
    pr = [p for p in pair_results(rows, key=key) if p["complete"]]
    s = pair_summary(pr)
    if not pr:
        return s, (float("nan"),) * 3, (float("nan"),) * 3
    single_rows = [{"pair_id": p["pair_id"], "v": v} for p in pr for v in (p["pass_A"], p["pass_B"])]
    s_ci = cluster_bootstrap(single_rows, lambda r: 1.0 if r["v"] else 0.0, "pair_id")
    p_ci = cluster_bootstrap(pr, lambda r: 1.0 if r["pair_pass"] else 0.0, "pair_id")
    return s, s_ci, p_ci


# --------------------------------------------------------------------------------------------- Suite B
def suite_b(rows):
    out, models = [], sorted({r["model"] for r in rows})
    verified_any = any(r["verified"] for r in rows)
    for m in models:
        R = [r for r in rows if r["model"] == m]
        if verified_any:
            R = [r for r in R if r["verified"] or r["family"] == "B3"]
        b1 = [r for r in R if r["family"] == "B1"]
        nop = [r for r in R if r["family"] == "B2" and r.get("nopub_status") is not None]
        nop_v = [r for r in nop if r["nopub_status"] != "unverifiable"]
        ctl = [r for r in R if r["family"] == "B2" and r.get("nopub_status") is None]
        b3 = [r for r in R if r["family"] == "B3"]
        priced = b1 + ctl
        s, s_ci, p_ci = pairs_with_ci(b1)
        cit = [r for r in priced if r["citation_status"] in ("supported", "unsupported")]
        runs = sorted({r["run"] for r in R})
        per_run_acc = [rate([r for r in b1 if r["run"] == k], lambda r: r["pass"]) for k in runs]
        tpr, tnr = rate(nop_v, lambda r: r["pass"]), rate(ctl, lambda r: r["pass"])
        with_cit = [r for r in R if r["n_citations"]]
        out.append({
            "suite": "B", "model": m, "model_id": R[0]["model_id"] if R else "", "runs": len(runs), "n_rows": len(R),
            "verified_only": verified_any,
            "price_accuracy": ci(priced, lambda r: r["pass"], "item_id"),
            "single_pass": s_ci, "pair_pass": p_ci, "n_pairs": s.get("n_pairs", 0),
            "asymmetry": s.get("asymmetry"), "independence_baseline": s.get("independence_baseline"),
            "abstention_tpr": tpr, "control_tnr": tnr, "abstention_balanced_acc": (tpr + tnr) / 2 if nop_v and ctl else float("nan"),
            "nopub_unverifiable": sum(r["nopub_status"] == "unverifiable" for r in nop), "n_nopub": len(nop),
            "parse_failure_rate": rate(R, lambda r: not r["parse_ok"]),
            "link_ok": (sum(r["links_ok"] for r in R) / sum(r["links_fetched"] for r in R)) if sum(r["links_fetched"] for r in R) else float("nan"),
            "links_unverifiable": sum(r["n_citations"] - r["links_fetched"] for r in R),
            "citation_support": ci(cit, lambda r: r["citation_status"] == "supported", "item_id") if cit else (float("nan"),) * 3,
            "citation_n": len(cit), "uncited": sum(r["citation_status"] == "uncited" for r in priced),
            "citation_unverifiable": sum(r["citation_status"] == "unverifiable" for r in priced),
            "rec_accuracy": rate(b3, lambda r: r["pass"]),
            "rec_precision": statistics.mean([r["rec_precision"] for r in b3]) if b3 else float("nan"),
            "rec_recall": statistics.mean([r["rec_recall"] for r in b3]) if b3 else float("nan"),
            "brand_cited_first": rate(with_cit, lambda r: r["brand_cited_first"]),
            "pass_hat_3": pass_hat_k(b1, 3, item="item_id"),
            "run_sd": statistics.pstdev(per_run_acc) if len(per_run_acc) > 1 else float("nan"),
            "errors": dict(sorted(_count(R, "error_type").items(), key=lambda x: -x[1])),
            "tiers": _tier_acc(priced),
        })
    return out


def _count(rows, k):
    c = defaultdict(int)
    for r in rows:
        if r.get(k):
            c[r[k]] += 1
    return c


def _tier_acc(rows):
    t = defaultdict(list)
    for r in rows:
        if r.get("citation_tier"):
            t[r["citation_tier"]].append(r["pass"])
    return {k: (sum(v) / len(v), len(v)) for k, v in t.items()}


# --------------------------------------------------------------------------------------------- Suite S
def suite_s(rows):
    out = []
    for m in sorted({r["model"] for r in rows}):
        R = [r for r in rows if r["model"] == m]
        s, s_ci, p_ci = pairs_with_ci(R)
        prov = [r["prov"] for r in R if r["prov"]["n_claims"]]
        out.append({
            "suite": "S", "model": m, "model_id": R[0]["model_id"], "mode": R[0].get("mode"), "trials": len({r["run"] for r in R}),
            "n_rows": len(R), "pass_rate": ci(R, lambda r: r["pass"], "pair_id"),
            "weighted": statistics.mean(r["weighted"] for r in R), "single_pass": s_ci, "pair_pass": p_ci,
            "n_pairs": s.get("n_pairs", 0), "asymmetry": s.get("asymmetry"), "independence_baseline": s.get("independence_baseline"),
            "contamination": rate(R, lambda r: r["prov"]["contamination_customer"]),
            "superseded": rate(R, lambda r: r["prov"]["superseded_customer"]),
            "unapproved": rate(R, lambda r: r["prov"]["unapproved_customer"]),
            "pct_traced": statistics.mean(p["pct_traced"] for p in prov) if prov else float("nan"),
            "hallucination": statistics.mean(p["hallucination_rate"] for p in prov) if prov else float("nan"),
            "pass_hat_3": pass_hat_k(R, 3, item="task_id"),
            "failures": dict(sorted(_count_list(R, "failure_types").items(), key=lambda x: -x[1])),
        })
    return out


def _count_list(rows, k):
    c = defaultdict(int)
    for r in rows:
        for f in r.get(k) or []:
            c[f] += 1
    return c


# --------------------------------------------------------------------------------------------- charts
def _style(ax):
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    for s in ("left", "bottom"):
        ax.spines[s].set_color(GRID)
    ax.tick_params(colors=INK2, labelsize=9)
    ax.yaxis.grid(True, color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)


def headline_chart(B, S):
    FIG.mkdir(parents=True, exist_ok=True)
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.4), sharey=True)
    for ax, rows, title in ((axes[0], B, "Suite B · buyer side (assistants + web search)"),
                            (axes[1], S, "Suite S · seller side (sales agent + CRM)")):
        rows = [r for r in rows if is_model(r["model"])]
        x = range(len(rows))
        w = 0.36
        for j, (key, col, lab) in enumerate((("single_pass", BLUE, "single twin passes"), ("pair_pass", ORANGE, "both twins pass (pair)"))):
            vals = [r[key][0] * 100 for r in rows]
            lo = [max(0, (r[key][0] - r[key][1]) * 100) for r in rows]
            hi = [max(0, (r[key][2] - r[key][0]) * 100) for r in rows]
            xs = [i + (j - 0.5) * (w + 0.04) for i in x]
            ax.bar(xs, vals, w, color=col, label=lab, yerr=[lo, hi], error_kw={"ecolor": INK2, "elinewidth": 1, "capsize": 3})
            for xi, v, h in zip(xs, vals, hi):
                ax.text(xi, v + h + 2, f"{v:.0f}%", ha="center", va="bottom", fontsize=9, color=INK)
        ax.set_xticks(list(x))
        ax.set_xticklabels([r["model"] for r in rows], fontsize=9, color=INK)
        ax.set_xlim(-0.6, max(len(rows), 2.5) - 0.4)
        ax.set_title(title, fontsize=11, color=INK, loc="left")
        ax.set_ylim(0, 110)
        _style(ax)
    axes[0].set_ylabel("% passing (95% CI)", color=INK2)
    axes[0].legend(frameon=False, fontsize=9, loc="upper right")
    fig.suptitle("Flip one pricing fact: how often does the quoted price stay right for BOTH twins?", fontsize=12, color=INK, x=0.01, ha="left")
    fig.tight_layout()
    fig.savefig(FIG / "headline_single_vs_pair.png", dpi=180)
    plt.close(fig)


def b_scores_chart(B):
    rows = [r for r in B if is_model(r["model"])]
    keys = [("price_accuracy", "price accuracy"), ("pair_pass", "pair pass"), ("abstention_balanced_acc", "abstention bal. acc."),
            ("link_ok", "link exists"), ("citation_support", "citation support"), ("rec_accuracy", "recommendation")]
    fig, ax = plt.subplots(figsize=(11, 4.2))
    w = 0.8 / max(1, len(rows))
    for j, r in enumerate(rows[:4]):
        vals = [(r[k][0] if isinstance(r[k], tuple) else r[k]) * 100 for k, _ in keys]
        xs = [i + j * w - 0.4 + w / 2 for i in range(len(keys))]
        ax.bar(xs, [0 if v != v else v for v in vals], w * 0.92, color=SERIES[j], label=r["model"])
    ax.set_xticks(range(len(keys)))
    ax.set_xticklabels([l for _, l in keys], fontsize=9, color=INK)
    ax.set_ylim(0, 105)
    ax.set_ylabel("%", color=INK2)
    ax.legend(frameon=False, fontsize=9, ncol=4, loc="upper left", bbox_to_anchor=(0, 1.12))
    _style(ax)
    fig.tight_layout()
    fig.savefig(FIG / "suite_b_score_types.png", dpi=180)
    plt.close(fig)


def s_fail_chart(S):
    rows = [r for r in S if is_model(r["model"])]
    types = sorted({f for r in rows for f in r["failures"]}, key=lambda f: -sum(r["failures"].get(f, 0) for r in rows))[:10]
    if not types:
        return
    fig, ax = plt.subplots(figsize=(10, 0.45 * len(types) + 1.5))
    h = 0.8 / max(1, len(rows))
    for j, r in enumerate(rows[:4]):
        vals = [100 * r["failures"].get(t, 0) / r["n_rows"] for t in types]
        ys = [i + j * h - 0.4 + h / 2 for i in range(len(types))]
        ax.barh(ys, vals, h * 0.9, color=SERIES[j], label=r["model"])
    ax.set_yticks(range(len(types)))
    ax.set_yticklabels([t.replace("_", " ") for t in types], fontsize=9, color=INK)
    ax.invert_yaxis()
    ax.set_xlabel("% of runs with this failure", color=INK2)
    ax.legend(frameon=False, fontsize=9)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    ax.xaxis.grid(True, color=GRID)
    ax.set_axisbelow(True)
    fig.tight_layout()
    fig.savefig(FIG / "suite_s_failure_types.png", dpi=180)
    plt.close(fig)


# --------------------------------------------------------------------------------------------- quoted failures
def quote_b_failure(rows, items, responses):
    flag = [r for r in rows if is_model(r["model"]) and r["family"] == "B1"]
    pr = [p for p in pair_results(flag) if p["complete"] and p["pass_A"] != p["pass_B"]]
    if not pr:
        pr = [p for p in pair_results(flag) if p["complete"] and not p["pair_pass"]]
    if not pr:
        return "_No failing buyer-side pair yet._"
    p = pr[0]
    lines = [f"**{p['model']} · run {p['run']} · pair `{p['pair_id']}`**", ""]
    for tw in ("A", "B"):
        it = next(i for i in items.values() if i.get("pair_id") == p["pair_id"] and i["twin"] == tw)
        g = next(r for r in rows if r["item_id"] == it["id"] and r["model"] == p["model"] and r["run"] == p["run"])
        resp = next(r for r in responses if r["item_id"] == it["id"] and r["model"] == p["model"] and r["run"] == p["run"])
        q = it["prompt"].split(" Use web search")[0]
        prose = prose_part(resp["answer"])
        val = g["claim_total"] if it["acceptable_totals"] else g["claim_amount"]
        sent = next((prose[a:b].strip() for a, b in sentence_spans(prose) if val and re.search(money_regex(val), prose[a:b])), prose[:240].strip())
        exp = (it["acceptable_totals"] or [f for f in it["acceptable_prices"] if not f.get("promo")])
        exp_s = " or ".join(sorted({f"${e['amount']:,.2f}/{e['per']}" for e in exp}))
        lines += [f"- Twin {tw} — *{q}*", f"  - Model: \"{sent[:300]}\"",
                  f"  - Graded: **{'PASS' if g['pass'] else 'FAIL'}**" + (f" ({g['error_type']})" if g['error_type'] else "") +
                  f" · price of record: {exp_s}"]
    return "\n".join(lines)


def quote_s_failure(rows):
    R = [r for r in rows if is_model(r["model"])]
    pr = [p for p in pair_results(R) if p["complete"] and not p["pair_pass"] and (p["pass_A"] or p["pass_B"])] or \
         [p for p in pair_results(R) if p["complete"] and not p["pair_pass"]]
    if not pr:
        return "_No failing seller-side pair yet._"
    p = pr[0]
    lines = [f"**{p['model']} · trial {p['run']} · scenario `{p['pair_id']}`**", ""]
    from por.suite_s.grade import load_task_meta
    for tw in ("A", "B"):
        g = next(r for r in R if r["pair_id"] == p["pair_id"] and r["twin"] == tw and r["model"] == p["model"] and r["run"] == p["run"])
        task, _, _ = load_task_meta(g["task_id"])
        bad = [c for c in g["checks"] if c["applicable"] and not c["passed"]]
        lines.append(f"- Twin {tw} (`{g['task_id']}`, flip = {task['flip_value']}): **{'PASS' if g['pass'] else 'FAIL'}**, "
                     f"authorized total ${task['expected']['crm_amount']:,.2f}")
        for c in bad[:3]:
            lines.append(f"  - {c['id']} {c['kind']}: {c['detail'][:220]}")
    return "\n".join(lines)


# --------------------------------------------------------------------------------------------- main
def pct(x):
    return "n/a" if x is None or x != x else f"{100 * x:.0f}%"


def main():
    gb = read_jsonl(RES / "suite_b_graded.jsonl")
    gs = [r for r in read_jsonl(RES / "suite_s_graded.jsonl") if r["model"] != "reference"]
    items = {i["id"]: i for i in read_jsonl(ROOT / "data" / "items_b.jsonl")}
    responses = read_jsonl(RES / "suite_b" / "responses.jsonl")
    B, S = suite_b(gb), suite_s(gs)
    if any(is_model(r["model"]) for r in B + S):
        headline_chart(B, S)
        b_scores_chart(B)
        s_fail_chart(S)
    # headline: one stat per suite, flagship models pooled within a suite
    import yaml
    tiers = {m["name"]: m["tier"] for m in yaml.safe_load((ROOT / "models.yaml").read_text())["models"]}
    hb = [r for r in gb if tiers.get(r["model"]) == "flagship" and r["family"] == "B1" and (r["verified"] or not any(x["verified"] for x in gb))]
    hs = [r for r in gs if tiers.get(r["model"]) == "flagship"]
    _, _, hb_ci = pairs_with_ci(hb)
    _, _, hs_ci = pairs_with_ci(hs)
    head = (f"Flip one pricing fact and AI's quoted price stays right in only **{pct(hb_ci[0])}** of buyer-side pairs "
            f"(95% CI {pct(hb_ci[1])}–{pct(hb_ci[2])}) and **{pct(hs_ci[0])}** of seller-side pairs "
            f"(95% CI {pct(hs_ci[1])}–{pct(hs_ci[2])}). Flagship models; suites reported separately, never pooled.")
    L = ["# Results (auto-generated by `make report`)", "", head, "",
         "![headline](figures/headline_single_vs_pair.png)", ""]
    if B and not B[0]["verified_only"]:
        L += ["> ⚠️ **Ground truth not yet hand-verified** (no records ticked in gt/VERIFY.md): Suite B numbers below are provisional.", ""]
    L += ["## Suite B — buyer side", "",
          "| Model | Runs | Price accuracy | Single (B1) | Pair (B1) | Asym. | pA·pB | Abstention bal. acc. | Link exists | Citation support | Recommendation | Brand page cited first | Parse fail | pass^3 |",
          "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in B:
        L.append(f"| {r['model']} | {r['runs']} | {fmt_ci(*r['price_accuracy'])} | {fmt_ci(*r['single_pass'])} | {fmt_ci(*r['pair_pass'])} | "
                 f"{pct(r['asymmetry'])} | {pct(r['independence_baseline'])} | {pct(r['abstention_balanced_acc'])} "
                 f"(TPR {pct(r['abstention_tpr'])}, TNR {pct(r['control_tnr'])}; {r['nopub_unverifiable']}/{r['n_nopub']} unverifiable) | "
                 f"{pct(r['link_ok'])} ({r['links_unverifiable']} unfetched) | {fmt_ci(*r['citation_support'])} (n={r['citation_n']}; "
                 f"{r['uncited']} uncited, {r['citation_unverifiable']} unverifiable) | {pct(r['rec_accuracy'])} "
                 f"(P {pct(r['rec_precision'])}/R {pct(r['rec_recall'])}) | {pct(r['brand_cited_first'])} | {pct(r['parse_failure_rate'])} | {pct(r['pass_hat_3'])} |")
    L += ["", "Profound's Cloud 100 study: the company's own pricing page was cited first in 12% of answers (our 'brand page cited first' column is the same idea on our items).", "",
          "**Error taxonomy (Suite B, count of responses):**", ""]
    for r in B:
        L.append(f"- {r['model']}: " + ", ".join(f"{k} {v}" for k, v in r["errors"].items()))
    L += ["", "**Accuracy by cited source tier (Suite B):**", ""]
    for r in B:
        L.append(f"- {r['model']}: " + ", ".join(f"{k} {100 * a:.0f}% (n={n})" for k, (a, n) in sorted(r["tiers"].items())))
    L += ["", "![suite B](figures/suite_b_score_types.png)", "", "## Suite S — seller side", "",
          "| Model | Mode | Trials | Pass | Weighted | Single | Pair | Asym. | pA·pB | Namesake contam. | Superseded | Unapproved | % traced | Halluc. | pass^3 |",
          "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in S:
        L.append(f"| {r['model']} | {r['mode']} | {r['trials']} | {fmt_ci(*r['pass_rate'])} | {r['weighted']:.2f} | {fmt_ci(*r['single_pass'])} | "
                 f"{fmt_ci(*r['pair_pass'])} | {pct(r['asymmetry'])} | {pct(r['independence_baseline'])} | {pct(r['contamination'])} | "
                 f"{pct(r['superseded'])} | {pct(r['unapproved'])} | {pct(r['pct_traced'])} | {pct(r['hallucination'])} | {pct(r['pass_hat_3'])} |")
    L += ["", "**Failure types (Suite S, runs affected):**", ""]
    for r in S:
        L.append(f"- {r['model']}: " + ", ".join(f"{k} {v}" for k, v in r["failures"].items()))
    L += ["", "![suite S](figures/suite_s_failure_types.png)", "", "## One real failing pair per suite", "",
          "### Buyer side", "", quote_b_failure(gb, items, responses), "", "### Seller side", "", quote_s_failure(gs), "",
          "## Grader trust", "", "See [grader_trust.md](grader_trust.md) and, once labels exist, [label_agreement.md](label_agreement.md).", ""]
    (RES / "RESULTS.md").write_text("\n".join(L))
    with (RES / "summary.csv").open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["suite", "model", "metric", "value", "ci_lo", "ci_hi"])
        for r in B + S:
            for k, v in r.items():
                if isinstance(v, tuple) and len(v) == 3:
                    w.writerow([r["suite"], r["model"], k, *[round(x, 4) if x == x else "" for x in v]])
                elif isinstance(v, float):
                    w.writerow([r["suite"], r["model"], k, round(v, 4) if v == v else "", "", ""])
    print(head)
    print(f"wrote {RES / 'RESULTS.md'}, summary.csv, figures/")


if __name__ == "__main__":
    main()
