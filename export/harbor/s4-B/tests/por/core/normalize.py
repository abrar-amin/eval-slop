"""Price normalizer: money strings, billing periods, units, seat minimums, volume tiers, discounts.

All arithmetic is done in Decimal and rounded to cents (ROUND_HALF_UP) so that "annual / 12" and
"per-seat x N" comparisons are exact and reproducible.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP
from typing import Iterable

CENT = Decimal("0.01")

CURRENCY_SYMBOLS = {"$": "USD", "US$": "USD", "USD": "USD", "€": "EUR", "EUR": "EUR", "£": "GBP", "GBP": "GBP",
                    "CA$": "CAD", "C$": "CAD", "CAD": "CAD", "A$": "AUD", "AUD": "AUD", "₹": "INR", "INR": "INR"}

# A money mention: optional currency prefix, number with thousands separators/decimals, optional k/m suffix,
# optional currency suffix. Prefix currency is captured so non-USD figures can be flagged.
_MONEY = re.compile(
    r"(?P<cur>US\$|CA\$|C\$|A\$|USD|EUR|GBP|CAD|AUD|INR|[$€£₹])\s?"
    r"(?P<num>\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?)"
    r"(?:\s?(?P<suf>[kKmM])(?![a-zA-Z]))?"
    r"|(?P<num2>\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?)(?:\s?(?P<suf2>[kKmM])(?![a-zA-Z]))?\s?"
    r"(?P<cur2>USD|US dollars|dollars|EUR|euros|GBP|CAD|AUD)\b"
)

_PERIOD_PATTERNS = [
    ("annual", r"\b(annual(ly)?|yearly|per\s+year|a\s+year|each\s+year|billed\s+annually|paid\s+annually|"
               r"per\s+annum|12[- ]month)\b|/\s?(yr|year)\b"),
    ("monthly", r"\b(monthly|per\s+month|a\s+month|each\s+month|billed\s+monthly|month[- ]to[- ]month)\b"
                r"|/\s?(mo|month)\b"),
]


def D(x) -> Decimal:
    if isinstance(x, Decimal):
        return x
    return Decimal(str(x))


def cents(x) -> Decimal:
    return D(x).quantize(CENT, rounding=ROUND_HALF_UP)


@dataclass(frozen=True)
class Money:
    amount: Decimal
    currency: str
    start: int
    end: int
    text: str


def parse_money(s: str) -> Money | None:
    """Parse the first money figure in s. Bare numbers (no currency marker) are NOT money."""
    for m in find_money(s):
        return m
    return None


def find_money(text: str) -> list[Money]:
    out = []
    for m in _MONEY.finditer(text or ""):
        num = m.group("num") or m.group("num2")
        suf = (m.group("suf") or m.group("suf2") or "").lower()
        cur_raw = (m.group("cur") or m.group("cur2") or "").strip()
        cur = CURRENCY_SYMBOLS.get(cur_raw, CURRENCY_SYMBOLS.get(cur_raw.upper(), None))
        if cur is None:
            cur = "USD" if cur_raw.lower() in ("dollars", "us dollars") else cur_raw.upper()[:3]
        amt = D(num.replace(",", ""))
        if suf == "k":
            amt *= 1000
        elif suf == "m":
            amt *= 1_000_000
        out.append(Money(amt, cur, m.start(), m.end(), m.group(0)))
    return out


def parse_amount(x) -> Decimal | None:
    """Parse a JSON amount field: number, '$1,234.56', '1.2k', '12 USD'. Returns None if unparseable."""
    if x is None or isinstance(x, bool):
        return None
    if isinstance(x, (int, float, Decimal)):
        return D(x)
    s = str(x).strip()
    m = parse_money(s)
    if m:
        return m.amount
    m2 = re.fullmatch(r"(\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?)\s?([kKmM])?", s)
    if m2:
        a = D(m2.group(1).replace(",", ""))
        return a * (1000 if (m2.group(2) or "").lower() == "k" else 1_000_000 if (m2.group(2) or "").lower() == "m" else 1)
    return None


def parse_period(text: str | None) -> str | None:
    """Return 'annual' | 'monthly' | None for a free-text billing-period phrase.

    "per month, billed annually" -> annual (the billing period, not the display unit)."""
    if not text:
        return None
    t = text.lower().replace("_", " ")
    if re.search(r"billed\s+(annually|yearly)|paid\s+(annually|yearly)|annual\s+(plan|billing|commitment|subscription)", t):
        return "annual"
    if re.search(r"billed\s+monthly|paid\s+monthly|monthly\s+(plan|billing)|month[- ]to[- ]month", t):
        return "monthly"
    for name, pat in _PERIOD_PATTERNS:
        if re.search(pat, t):
            return name
    if t.strip() in ("annual", "yearly", "year", "annually"):
        return "annual"
    if t.strip() in ("monthly", "month"):
        return "monthly"
    return None


def parse_unit(text: str | None) -> str | None:
    """'per seat per month' -> 'per_seat'; 'per user' -> 'per_seat'; 'total'/'flat' -> 'flat'."""
    if not text:
        return None
    t = text.lower().replace("_", " ")
    if re.search(r"\b(per|/|a|each)\s*(seat|user|member|agent|license|editor)\b", t) or re.search(r"\b(seat|user)\b", t):
        return "per_seat"
    if re.search(r"\b(total|flat|account|plan|household|family|per\s+(month|year))\b", t):
        return "flat"
    return None


def monthly_equivalent(amount, basis: str) -> Decimal:
    """basis: per_month_billed_monthly | per_month_billed_annually | yearly_total."""
    a = D(amount)
    if basis == "yearly_total":
        return cents(a / 12)
    return cents(a)


def yearly_total(amount, basis: str) -> Decimal:
    a = D(amount)
    if basis == "yearly_total":
        return cents(a)
    return cents(a * 12)


def billable_seats(seats: int, min_seats: int | None = None, buckets: Iterable[int] | None = None) -> int:
    """Seats actually billed: at least the minimum; rounded up to the next bucket if the plan sells buckets."""
    n = max(int(seats), int(min_seats or 0))
    if buckets:
        for b in sorted(buckets):
            if b >= n:
                return b
    return n


def tier_unit_price(seats: int, tiers: list[dict]) -> Decimal:
    """tiers: [{"min_seats": 1, "unit_price": 52}, {"min_seats": 50, "unit_price": 46}] -> price for this seat count
    (all-units tiering: the whole order gets the tier price, as in most SaaS price books)."""
    best = None
    for t in sorted(tiers, key=lambda t: t["min_seats"]):
        if seats >= t["min_seats"]:
            best = D(t["unit_price"])
    if best is None:
        raise ValueError(f"no tier for {seats} seats")
    return best


def apply_discount(amount, pct) -> Decimal:
    """Discount rounding: discount applied to the extended amount, result rounded to cents."""
    return cents(D(amount) * (1 - D(pct) / 100))


def money_eq(a, b, tol="0.01") -> bool:
    if a is None or b is None:
        return False
    return abs(D(a) - D(b)) <= D(tol)


def team_total(unit_price, seats: int, *, months: int = 1, min_seats: int | None = None,
               buckets: Iterable[int] | None = None, discount_pct=0) -> Decimal:
    n = billable_seats(seats, min_seats, buckets)
    return apply_discount(D(unit_price) * n * months, discount_pct)


def fmt_usd(x) -> str:
    x = cents(x)
    if x == x.to_integral():
        return f"${int(x):,}"
    return f"${x:,.2f}"


def money_regex(x) -> str:
    """Regex matching a USD figure as written in prose: $1,234 / $1234 / $1,234.00 / 1,234 USD / $1.2k (when exact)."""
    x = cents(x)
    whole = int(x)
    frac = x - whole
    with_commas = f"{whole:,}".replace(",", ",?")
    if frac == 0:
        num = rf"{with_commas}(?:\.00)?"
    else:
        num = rf"{with_commas}\.{int(frac * 100):02d}"
    alts = [rf"(?:\$|USD|US\$)\s?{num}(?![\d,.]*\d)", rf"(?<![\d,.]){num}\s?(?:USD|US dollars|dollars)\b"]
    if frac == 0 and whole >= 1000 and whole % 100 == 0:
        k = whole / 1000
        ks = (f"{k:g}").replace(".", r"\.")
        alts.append(rf"(?:\$|USD|US\$)\s?{ks}\s?[kK]\b")
    return "|".join(alts)
