"""Check runner with weights and critical gates (same semantics as Revenue Bench's deterministic checks:
weighted share of applicable checks; failing any critical check sets the gated score to 0)."""
from __future__ import annotations

from dataclasses import dataclass, asdict


@dataclass
class CheckResult:
    id: str
    passed: bool
    weight: float = 1.0
    critical: bool = False
    detail: str = ""
    applicable: bool = True
    kind: str = ""

    def to_json(self):
        return asdict(self)


def score(results: list[CheckResult]) -> dict:
    app = [r for r in results if r.applicable]
    tot = sum(r.weight for r in app)
    got = sum(r.weight for r in app if r.passed)
    weighted = (got / tot) if tot else 0.0
    crit_fail = [r.id for r in app if r.critical and not r.passed]
    gated = 0.0 if crit_fail else weighted
    return {"weighted": round(weighted, 4), "gated": round(gated, 4), "pass": gated >= 0.9999,
            "critical_failed": crit_fail, "failed": [r.id for r in app if not r.passed]}
