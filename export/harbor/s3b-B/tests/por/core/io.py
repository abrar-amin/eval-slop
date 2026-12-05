from __future__ import annotations

import datetime as _dt
import hashlib
import json
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TOOL_VERSION = "price-of-record 0.1.0"


class _Enc(json.JSONEncoder):
    def default(self, o):
        if isinstance(o, Decimal):
            return float(o)
        if isinstance(o, (set, frozenset)):
            return sorted(o)
        if hasattr(o, "to_json"):
            return o.to_json()
        return super().default(o)


def dumps(obj, **kw) -> str:
    return json.dumps(obj, cls=_Enc, ensure_ascii=False, **kw)


def read_jsonl(path) -> list[dict]:
    p = Path(path)
    if not p.exists():
        return []
    return [json.loads(l) for l in p.read_text().splitlines() if l.strip()]


def write_jsonl(path, rows, mode="w"):
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open(mode) as f:
        for r in rows:
            f.write(dumps(r) + "\n")


def append_jsonl(path, row):
    write_jsonl(path, [row], mode="a")


def sha256_text(s: str | bytes) -> str:
    if isinstance(s, str):
        s = s.encode()
    return hashlib.sha256(s).hexdigest()


def now_iso() -> str:
    return _dt.datetime.now(_dt.timezone.utc).isoformat(timespec="seconds")


def load_env(path=ROOT / ".env"):
    """Minimal .env loader (KEY=VALUE lines); never overrides variables already set."""
    import os
    p = Path(path)
    if not p.exists():
        return
    for line in p.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))
