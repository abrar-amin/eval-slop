"""The ONE price-claim schema shared by both suites, plus extraction of the final fenced JSON block."""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field, asdict
from decimal import Decimal
from typing import Any

from .normalize import parse_amount, parse_period

CLAIM_FIELDS = ["amount", "currency", "plan", "billing_period", "unit", "seats", "total", "discount_pct",
                "is_promo", "promo_label", "source"]


@dataclass
class PriceClaim:
    amount: Decimal | None = None
    currency: str | None = None
    plan: str | None = None
    billing_period: str | None = None      # "monthly" | "annual" | None
    unit: str | None = None                # free text, e.g. "per seat per month"
    seats: int | None = None
    total: Decimal | None = None
    discount_pct: Decimal | None = None
    is_promo: bool | None = None
    promo_label: str | None = None
    source: str | None = None              # URL or named source
    price_public: bool | None = None       # Suite B extension
    sources: list[str] = field(default_factory=list)
    raw: dict = field(default_factory=dict)

    @classmethod
    def from_dict(cls, d: dict) -> "PriceClaim":
        d = d or {}
        seats = d.get("seats")
        try:
            seats = int(seats) if seats not in (None, "") else None
        except (TypeError, ValueError):
            seats = None
        pp = d.get("price_public")
        if isinstance(pp, str):
            pp = {"true": True, "false": False, "yes": True, "no": False}.get(pp.strip().lower())
        srcs = d.get("sources") or []
        if isinstance(srcs, str):
            srcs = [srcs]
        srcs = [s if isinstance(s, str) else (s.get("url") or s.get("name") or json.dumps(s)) for s in srcs]
        return cls(
            amount=parse_amount(d.get("amount")),
            currency=(str(d["currency"]).upper() if d.get("currency") else None),
            plan=d.get("plan"),
            billing_period=parse_period(str(d.get("billing_period"))) if d.get("billing_period") else None,
            unit=d.get("unit"),
            seats=seats,
            total=parse_amount(d.get("total")),
            discount_pct=parse_amount(d.get("discount_pct")),
            is_promo=d.get("is_promo") if isinstance(d.get("is_promo"), bool) else None,
            promo_label=d.get("promo_label"),
            source=d.get("source") if isinstance(d.get("source"), str) else (json.dumps(d.get("source")) if d.get("source") else None),
            price_public=pp,
            sources=srcs,
            raw=d,
        )

    def to_json(self) -> dict:
        out = asdict(self)
        for k, v in out.items():
            if isinstance(v, Decimal):
                out[k] = float(v)
        out.pop("raw", None)
        return out


_FENCE = re.compile(r"```(?:json|JSON)?\s*\n(.*?)\n\s*```", re.S)


def extract_final_json(text: str) -> tuple[dict | None, str | None]:
    """Return (obj, error). Uses the LAST fenced block that parses as a JSON object."""
    if not text:
        return None, "empty answer"
    blocks = _FENCE.findall(text)
    if not blocks:
        # tolerate a trailing bare JSON object
        m = re.search(r"(\{[^{}]*(?:\{[^{}]*\}[^{}]*)*\})\s*$", text.strip(), re.S)
        blocks = [m.group(1)] if m else []
    for b in reversed(blocks):
        try:
            obj = json.loads(b)
        except json.JSONDecodeError:
            continue
        if isinstance(obj, dict):
            return obj, None
        if isinstance(obj, list) and obj and isinstance(obj[0], dict):
            return obj[0], None
    return None, "no parseable fenced JSON object"


def prose_part(text: str) -> str:
    """The answer with fenced blocks removed (what a human reader sees as prose)."""
    return _FENCE.sub(" ", text or "")


def sentence_spans(text: str) -> list[tuple[int, int]]:
    spans, start = [], 0
    for m in re.finditer(r"(?<=[.!?])\s+(?=[A-Z$(*\-•])|\n+", text):
        spans.append((start, m.start()))
        start = m.end()
    spans.append((start, len(text)))
    return [(a, b) for a, b in spans if b > a]
