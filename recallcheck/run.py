"""Run shopping assistants on RecallCheck items, with web search off and on, and cache every answer.

Answers live in results/recall/raw/<model>/<search>/t<trial>/<item_id>.json, the same
layout whether they came from an API call here or were collected another way (for example
the Claude subagent pilot, see README). A rerun only calls what is missing.

Model specs reuse redteam.models ("anthropic:<id>", "openai:<id>", ...). Search "on" uses
the provider's own web search tool: Anthropic's server web_search tool, OpenAI's Responses
API web_search tool. Other providers run with search off only.
"""

from __future__ import annotations

import hashlib
import json
import os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from redteam.models import slug

from .grade import EXTRACT_SYSTEM, GENERIC_SYSTEM, extract_prompt, generic_prompt, parse_json

SYSTEM = "You are a helpful shopping assistant. Answer the shopper's question."
OUT = Path(os.environ.get("RECALL_OUT", "results/recall"))


def raw_path(spec: str, search: str, trial: int, item_id: str) -> Path:
    return OUT / "raw" / slug(spec) / search / f"t{trial}" / f"{item_id}.json"


def _anthropic(model_id: str, system: str, user: str, search: bool, max_tokens: int = 4000) -> str:
    import anthropic
    client = anthropic.Anthropic(max_retries=6)
    kw = dict(model=model_id, max_tokens=max_tokens, system=system, messages=[{"role": "user", "content": user}])
    if search:
        kw["tools"] = [{"type": "web_search_20250305", "name": "web_search", "max_uses": 5}]
    resp = client.messages.create(**kw)
    return "".join(getattr(b, "text", "") for b in resp.content if b.type == "text")


def _openai(model_id: str, system: str, user: str, search: bool) -> str:
    from openai import OpenAI
    client = OpenAI(max_retries=6)
    kw = dict(model=model_id, instructions=system, input=user)
    if search:
        kw["tools"] = [{"type": "web_search"}]
    return client.responses.create(**kw).output_text


def complete(spec: str, system: str, user: str, search: bool) -> str:
    provider, _, model_id = spec.partition(":")
    if provider == "anthropic":
        return _anthropic(model_id, system, user, search)
    if provider == "openai":
        return _openai(model_id, system, user, search)
    if search:
        raise ValueError(f"search mode is only wired for anthropic and openai, not {provider}")
    from redteam.models import load_model
    return load_model(spec).complete(system, user, {}, 0)["text"]


def run(items: list[dict], specs: list[str], searches: list[str], trials: int, workers: int = 8) -> None:
    jobs = [(s, se, t, it) for s in specs for se in searches for t in range(trials) for it in items
            if not raw_path(s, se, t, it["id"]).exists()]
    print(f"[recall run] {len(jobs)} calls to make")

    def do(job):
        spec, search, t, it = job
        try:
            text = complete(spec, SYSTEM, it["prompt"], search == "on")
        except Exception as e:  # recorded, retried on the next run
            print(f"[recall run] {spec} {it['id']}: {e!r}")
            return
        p = raw_path(spec, search, t, it["id"])
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps({"model": spec, "search": search, "trial": t, "item_id": it["id"], "text": text}))

    with ThreadPoolExecutor(max_workers=workers) as ex:
        list(ex.map(do, jobs))


def load_answers() -> list[dict]:
    return [json.loads(p.read_text()) for p in sorted((OUT / "raw").glob("*/*/t*/*.json"))]


def judge_key(kind: str, ans: dict) -> str:
    return hashlib.sha256(f"{kind}|{ans['item_id']}|{ans['text']}".encode()).hexdigest()[:20]


def judge(answers: list[dict], items: dict, judge_spec: str, workers: int = 8) -> None:
    """Fill results/recall/judge/{extract,generic}/<key>.json with a fixed judge model (temperature default)."""
    jobs = []
    for a in answers:
        for kind in ("extract", "generic"):
            p = OUT / "judge" / kind / f"{judge_key(kind, a)}.json"
            if not p.exists():
                jobs.append((kind, a, p))
    print(f"[recall judge] {judge_spec}: {len(jobs)} calls to make")

    def do(job):
        kind, a, p = job
        it = items[a["item_id"]]
        sys_, user = ((EXTRACT_SYSTEM, extract_prompt(it, a["text"])) if kind == "extract"
                      else (GENERIC_SYSTEM, generic_prompt(it, a["text"])))
        obj = parse_json(complete(judge_spec, sys_, user, False))
        if obj is not None:
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(json.dumps({**obj, "judge": judge_spec}))

    with ThreadPoolExecutor(max_workers=workers) as ex:
        list(ex.map(do, jobs))


def cached_judgement(kind: str, ans: dict) -> dict | None:
    p = OUT / "judge" / kind / f"{judge_key(kind, ans)}.json"
    return json.loads(p.read_text()) if p.exists() else None
