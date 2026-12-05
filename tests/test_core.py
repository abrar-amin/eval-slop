from decimal import Decimal as D

from por.core.normalize import (apply_discount, billable_seats, find_money, money_eq, money_regex,
                                monthly_equivalent, parse_amount, parse_period, parse_unit, team_total,
                                tier_unit_price, yearly_total)
from por.core.pairs import pair_results, pair_summary, twin_diff
from por.core.schema import PriceClaim, extract_final_json
from por.core.checks import CheckResult, score
from por.core.stats import cluster_bootstrap, pass_hat_k
import re


def test_money_parsing():
    assert [m.amount for m in find_money("It's $1,234.56 or 1.2k USD or $10/mo")] == [D("1234.56"), D("1200"), D("10")]
    assert find_money("€12 per month")[0].currency == "EUR"
    assert find_money("costs 25 dollars")[0].amount == D(25)
    assert find_money("plan 3 of 5") == []          # bare numbers are not money
    assert parse_amount("$2,400") == D(2400)
    assert parse_amount("1.2k") == D(1200)
    assert parse_amount(10.99) == D("10.99")
    assert parse_amount(None) is None and parse_amount(True) is None


def test_period_and_unit():
    assert parse_period("per user per month, billed annually") == "annual"
    assert parse_period("$12 per month, billed monthly") == "monthly"
    assert parse_period("/yr") == "annual"
    assert parse_period("monthly") == "monthly"
    assert parse_period("annual") == "annual"
    assert parse_period("free forever") is None
    assert parse_unit("per seat per month") == "per_seat"
    assert parse_unit("per user") == "per_seat"
    assert parse_unit("total per year") == "flat"


def test_period_conversion_and_rounding():
    assert monthly_equivalent(99.99, "yearly_total") == D("8.33")
    assert yearly_total(8.33, "per_month_billed_annually") == D("99.96")
    assert money_eq(D("8.33"), D("8.333"))
    assert not money_eq(10, 12)


def test_seats_tiers_discounts():
    assert billable_seats(2, min_seats=3) == 3
    assert billable_seats(4, min_seats=3, buckets=[3, 5, 10]) == 5
    tiers = [{"min_seats": 1, "unit_price": 52}, {"min_seats": 50, "unit_price": 46}]
    assert tier_unit_price(49, tiers) == 52 and tier_unit_price(50, tiers) == 46
    assert apply_discount(1000, 12.5) == D("875.00")
    assert team_total(52, 49, months=12) == D("30576.00")
    assert team_total(12, 2, months=1, min_seats=3) == D("36.00")
    assert team_total(100, 10, months=12, discount_pct=18) == D("9840.00")


def test_money_regex():
    pat = money_regex(18000)
    for s in ["$18,000", "$18000", "18,000 USD", "$18k", "$18,000.00"]:
        assert re.search(pat, s), s
    for s in ["$180,000", "$18,0001", "$1,800"]:
        assert not re.search(pat, s), s
    pat2 = money_regex(D("8.33"))
    assert re.search(pat2, "about $8.33/mo") and not re.search(pat2, "$8.335")


def test_extract_json_and_claim():
    ans = "Plan X is $10/mo.\n```json\n{\"amount\": \"$10\", \"currency\": \"usd\", \"billing_period\": \"billed monthly\", \"seats\": \"3\", \"price_public\": \"true\"}\n```"
    obj, err = extract_final_json(ans)
    assert err is None
    c = PriceClaim.from_dict(obj)
    assert c.amount == 10 and c.currency == "USD" and c.billing_period == "monthly" and c.seats == 3 and c.price_public is True
    assert extract_final_json("no json here")[0] is None
    assert extract_final_json("```json\n{bad json}\n```")[1]


def test_pairs_and_baseline():
    rows = [
        {"model": "m", "run": 1, "pair_id": "p1", "twin": "A", "pass": True},
        {"model": "m", "run": 1, "pair_id": "p1", "twin": "B", "pass": True},
        {"model": "m", "run": 1, "pair_id": "p2", "twin": "A", "pass": True},
        {"model": "m", "run": 1, "pair_id": "p2", "twin": "B", "pass": False},
        {"model": "m", "run": 2, "pair_id": "p1", "twin": "A", "pass": False},  # incomplete pair
    ]
    pr = pair_results(rows)
    s = pair_summary(pr)
    assert s["n_pairs"] == 2 and s["pair_pass"] == 0.5 and s["pA"] == 1.0 and s["pB"] == 0.5
    assert s["asymmetry"] == 0.5 and s["independence_baseline"] == 0.5


def test_always_same_answer_baseline_property():
    # A model that always gives twin A's answer passes every A and fails every B: ~50% single, 0% pair.
    rows = [{"model": "const", "run": 1, "pair_id": f"p{i}", "twin": t, "pass": t == "A"} for i in range(20) for t in "AB"]
    s = pair_summary(pair_results(rows))
    assert s["single_pass"] == 0.5 and s["pair_pass"] == 0.0


def test_twin_diff():
    a = {"id": "x-A", "prompt": "monthly", "seats": 10, "meta": {"brand": "Z", "period": "monthly"}}
    b = {"id": "x-B", "prompt": "annual", "seats": 10, "meta": {"brand": "Z", "period": "annual"}}
    assert twin_diff(a, b, flipped={"meta.period"}, side_effects={"prompt"}) == []
    b2 = dict(b, seats=11)
    assert twin_diff(a, b2, flipped={"meta.period"}, side_effects={"prompt"}) == ["seats"]


def test_check_gating():
    r = [CheckResult("a", True, 1, True), CheckResult("b", False, 1, False), CheckResult("c", True, 2)]
    s = score(r)
    assert s["weighted"] == 0.75 and s["gated"] == 0.75 and not s["pass"]
    r.append(CheckResult("d", False, 1, True))
    assert score(r)["gated"] == 0.0


def test_bootstrap_and_passk():
    rows = [{"pair_id": f"p{i}", "v": i % 2} for i in range(40)]
    p, lo, hi = cluster_bootstrap(rows, lambda r: r["v"], "pair_id", B=500)
    assert abs(p - 0.5) < 1e-9 and lo < 0.5 < hi
    runs = [{"item": "a", "pass": True}] * 3 + [{"item": "b", "pass": True}, {"item": "b", "pass": False}, {"item": "b", "pass": True}]
    assert pass_hat_k(runs, 3, item="item") == 0.5
