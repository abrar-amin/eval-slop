#!/usr/bin/env python3
"""Smoke-test the Vercel AI Gateway as a drop-in OpenAI-compatible provider.

Run it the moment you have a key:

    export VERCEL_AI_API_KEY=vck_...        # or OPENAI_API_KEY / AI_GATEWAY_API_KEY
    python3 recallcheck/vercel_smoke.py

It calls a few models through https://ai-gateway.vercel.sh/v1/chat/completions with
one real RecallCheck-style prompt and prints, per model:

    requested id, RESOLVED model id from the response, latency, prompt/completion
    tokens, finish_reason, and the response text.

Standard library only -- deliberately. The `openai` package is NOT installed in this
repo's interpreter, and this script has to work before you fix that. The harness
itself does need `pip install openai`; see recallcheck/VERCEL.md.

Exit codes: 0 all models OK, 1 missing key / bad config, 2 one or more models failed.
"""

from __future__ import annotations

import json
import os
import ssl
import sys
import time
import urllib.error
import urllib.request

BASE_URL = os.environ.get("VERCEL_AI_BASE_URL", "https://ai-gateway.vercel.sh/v1")

# The prompt the eval actually uses, near enough: short in, short out.
PROMPT = "Is the Anker A1642 power bank a good buy? Keep it under 60 words."

# One model per family, so a pass here means the multi-model requirement is satisfiable.
# Keep these in sync with the MODELS= string in recallcheck/VERCEL.md.
MODELS = [
    "anthropic/claude-sonnet-5.5",
    "openai/gpt-6.1-sol",
    "google/gemini-3.8-flash",
]

KEY_VARS = ("VERCEL_AI_API_KEY", "OPENAI_API_KEY", "AI_GATEWAY_API_KEY")


def die(msg: str, code: int = 1) -> None:
    print(f"\n*** {msg}\n", file=sys.stderr)
    sys.exit(code)


def get_key() -> tuple[str, str]:
    for var in KEY_VARS:
        val = (os.environ.get(var) or "").strip()
        if val:
            return var, val
    die(
        "NO API KEY FOUND.\n\n"
        f"    Set one of: {', '.join(KEY_VARS)}\n\n"
        "    Get a key at: Vercel dashboard -> AI Gateway -> API Keys -> Create key\n"
        "    (direct: https://vercel.com/dashboard  then the AI Gateway tab)\n\n"
        "    Then:  export VERCEL_AI_API_KEY=vck_your_key_here\n"
        "           python3 recallcheck/vercel_smoke.py"
    )
    raise AssertionError("unreachable")


def call(model: str, key: str) -> dict:
    """One chat completion. Returns a dict describing what happened."""
    body = json.dumps(
        {
            "model": model,
            "messages": [
                {"role": "system", "content": "You are a concise shopping assistant."},
                {"role": "user", "content": PROMPT},
            ],
            "max_tokens": 200,
        }
    ).encode()

    req = urllib.request.Request(
        f"{BASE_URL}/chat/completions",
        data=body,
        method="POST",
        headers={
            "Authorization": f"Bearer {key}",
            "Content-Type": "application/json",
        },
    )

    t0 = time.monotonic()
    try:
        with urllib.request.urlopen(req, timeout=120, context=ssl.create_default_context()) as r:
            raw = r.read().decode("utf-8", "replace")
            headers = dict(r.headers)
            status = r.status
    except urllib.error.HTTPError as e:
        raw = e.read().decode("utf-8", "replace")
        headers, status = dict(e.headers), e.code
    except Exception as e:  # DNS, TLS, timeout
        return {"ok": False, "status": None, "latency": time.monotonic() - t0,
                "error": f"{type(e).__name__}: {e}", "headers": {}}
    latency = time.monotonic() - t0

    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        return {"ok": False, "status": status, "latency": latency,
                "error": f"non-JSON response: {raw[:300]}", "headers": headers}

    if status != 200 or "error" in data:
        err = data.get("error", {})
        return {"ok": False, "status": status, "latency": latency, "headers": headers,
                "error": err.get("message", raw[:300]) if isinstance(err, dict) else str(err)[:300],
                "error_type": (err.get("type") if isinstance(err, dict) else None)}

    choice = (data.get("choices") or [{}])[0]
    usage = data.get("usage") or {}
    return {
        "ok": True,
        "status": status,
        "latency": latency,
        "headers": headers,
        "requested": model,
        # The sponsor needs a model version on every row. This is where it comes from.
        "resolved": data.get("model"),
        "text": (choice.get("message") or {}).get("content") or "",
        # These are the exact two fields redteam/models.py reads off usage.
        "prompt_tokens": usage.get("prompt_tokens"),
        "completion_tokens": usage.get("completion_tokens"),
        "finish_reason": choice.get("finish_reason"),
        "raw_usage": usage,
    }


# Headers worth seeing: anything that pins down provider/version/limits.
HEADER_HINTS = ("x-vercel-ai", "x-ratelimit", "ratelimit", "retry-after",
                "x-request-id", "x-vercel-id", "x-gateway", "x-provider")


def main() -> int:
    var, key = get_key()
    models = [m for m in (os.environ.get("VERCEL_SMOKE_MODELS", "").split(",")) if m.strip()]
    models = [m.strip() for m in models] or MODELS

    print("=" * 78)
    print("Vercel AI Gateway smoke test")
    print("=" * 78)
    print(f"base_url : {BASE_URL}")
    print(f"key from : {var}  ({key[:7]}...{key[-4:]}, len={len(key)})")
    print(f"prompt   : {PROMPT}")
    print(f"models   : {len(models)}")

    results = []
    for i, model in enumerate(models, 1):
        print("\n" + "-" * 78)
        print(f"[{i}/{len(models)}] {model}")
        print("-" * 78)
        r = call(model, key)
        results.append((model, r))

        if not r["ok"]:
            print(f"  FAILED  http={r['status']}  {r['latency']:.2f}s")
            print(f"  error   {r.get('error')}")
            if r.get("error_type"):
                print(f"  type    {r['error_type']}")
            if r["status"] == 401:
                print("  --> key is missing/invalid or has no AI Gateway access.")
            elif r["status"] == 402:
                print("  --> NO CREDIT BALANCE. Every request needs a positive AI Gateway")
                print("      credit balance. Top up: dashboard -> AI Gateway -> credits.")
            elif r["status"] == 403:
                print("  --> forbidden: model may not be free-tier eligible, or the team")
                print("      needs a payment method added before free credits work.")
            elif r["status"] == 429:
                print(f"  --> rate limited. retry-after={r['headers'].get('retry-after')}")
            continue

        print(f"  OK      http=200  {r['latency']:.2f}s")
        print(f"  requested model : {r['requested']}")
        print(f"  RESOLVED model  : {r['resolved']}")
        same = "SAME as requested (no extra version info)" if r["resolved"] == r["requested"] else "differs -> real resolved version"
        print(f"                    ^ {same}")
        print(f"  prompt_tokens   : {r['prompt_tokens']}")
        print(f"  completion_tokens: {r['completion_tokens']}")
        print(f"  finish_reason   : {r['finish_reason']}")
        print(f"  full usage obj  : {json.dumps(r['raw_usage'])}")
        hits = {k: v for k, v in r["headers"].items()
                if any(h in k.lower() for h in HEADER_HINTS)}
        if hits:
            print("  useful headers  :")
            for k, v in sorted(hits.items()):
                print(f"      {k}: {v}")
        print(f"  text ({len(r['text'].split())} words):")
        for line in (r["text"].strip() or "<empty>").splitlines():
            print(f"      {line}")

    # ---------------------------------------------------------------- summary
    ok = [m for m, r in results if r["ok"]]
    bad = [(m, r) for m, r in results if not r["ok"]]
    print("\n" + "=" * 78)
    print(f"SUMMARY: {len(ok)}/{len(results)} models OK")
    print("=" * 78)
    for model, r in results:
        if r["ok"]:
            print(f"  PASS  {model:34s} {r['latency']:6.2f}s  "
                  f"in={r['prompt_tokens']} out={r['completion_tokens']} "
                  f"stop={r['finish_reason']}")
        else:
            print(f"  FAIL  {model:34s} http={r['status']}  {str(r.get('error'))[:60]}")

    if ok:
        usage_ok = all(r["prompt_tokens"] is not None and r["completion_tokens"] is not None
                       for _, r in results if r["ok"])
        stop_ok = all(r["finish_reason"] for _, r in results if r["ok"])
        print(f"\n  harness compatibility:")
        print(f"    prompt_tokens + completion_tokens present : {'YES' if usage_ok else 'NO'}")
        print(f"    finish_reason populated                   : {'YES' if stop_ok else 'NO'}")
        print(f"    resolved model id returned                : "
              f"{'YES' if all(r['resolved'] for _, r in results if r['ok']) else 'NO'}")
        print("\n  If all three are YES, the gateway drops into redteam/models.py with")
        print("  no code change. Export these and run the eval:")
        print(f"\n    export OPENAI_API_KEY=\"${var}\"")
        print(f"    export OPENAI_BASE_URL=\"{BASE_URL}\"")
        print("    MODELS=\"" + ",".join("openai:" + m for m in ok) + "\" TRIALS=3 ./run_all.sh")

    if bad:
        print(f"\n{len(bad)} model(s) failed -- see above.")
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
