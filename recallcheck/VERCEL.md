# Vercel AI Gateway as the RecallCheck model provider

Investigated 2026-12-05. Everything here was verified without an API key except
where explicitly marked **UNVERIFIED**.

## Verdict: CONDITIONAL — technically a clean YES, billing is the open question

- **Technically:** YES, and with **zero code changes**. Verified against the real SDK.
- **Catalog:** YES. 531 models, every frontier family present (Anthropic, OpenAI,
  Google, xAI, plus strong open models). Comfortably satisfies the multi-model
  judging criterion.
- **Billing:** **UNRESOLVED.** Vercel docs describe a *dedicated* balance called
  "AI Gateway Credits" and never state whether general/promotional Vercel credits
  can fund it. See [Billing](#3-billing--the-real-risk). This is the one thing that
  could sink the plan, and it cannot be settled without logging into the dashboard.

**Do this first (2 minutes):** create a key, run `vercel_smoke.py`. If it prints
`OK http=200`, billing is fine and you are unblocked. If it prints `402`, credits
do not cover inference and you need to top up or change plan.

---

## 1. The zero-code-change route — VERIFIED WORKING

**Hypothesis confirmed.** `redteam/models.py` maps `"openai": (None, "OPENAI_API_KEY")`,
and with `base` falsy it constructs `OpenAI(api_key=key, max_retries=6)` with no
`base_url`. The OpenAI Python SDK then falls back to the `OPENAI_BASE_URL` env var.

Tested against **`openai` 3.65.0** (installed fresh into a scratch venv; `openai`
is **not currently installed** in the repo's `python3` — Python 3.14.8 at
`/opt/homebrew/bin/python3`. You must `pip install openai` before the real run.)

```
OPENAI_BASE_URL=https://ai-gateway.vercel.sh/v1
OpenAI(api_key="sk-fake", max_retries=6).base_url  -> https://ai-gateway.vercel.sh/v1/
OpenAI(api_key="sk-fake", base_url=None, ...)      -> https://ai-gateway.vercel.sh/v1/
```

Both forms pick up the env var, so the `if base else` branch in `models.py` does not
matter. **No patch to `models.py` is required.**

`requirements.txt` pins `openai>=1.40`, so 3.65.0 satisfies it, but note that is a
major-version jump from what the pin was presumably written against. The one call
the harness makes (`client.chat.completions.create(model=..., messages=[...])`) plus
`resp.choices[0].message.content`, `.finish_reason`, and `resp.usage.prompt_tokens`
/ `.completion_tokens` are all unchanged in 3.x. If you want to be conservative:
`pip install 'openai>=1.40,<4'`.

### Model spec routing — VERIFIED

`load_model` does `spec.partition(":")`, which splits on the **first** colon only,
so gateway slugs containing `/` pass through intact:

| MODELS entry | provider | model_id sent to gateway | results dir |
|---|---|---|---|
| `openai:anthropic/claude-sonnet-5.5` | `openai` | `anthropic/claude-sonnet-5.5` | `openai_anthropic_claude-sonnet-5.5` |
| `openai:spacexai/grok-4.3` | `openai` | `spacexai/grok-4.3` | `openai_spacexai_grok-4.3` |

`slug()` rewrites `/` to `_`, so `raw_path()` produces no nested-directory or
collision problems.

> **Every model must carry the `openai:` prefix.** A bare `anthropic:...` spec routes
> to `AnthropicModel` and demands `ANTHROPIC_API_KEY`, bypassing the gateway entirely.
> The prefix names the *protocol*, not the vendor.

---

## 2. Exact env vars and command

```bash
pip install openai                                      # not currently installed

export OPENAI_API_KEY="vck_your_gateway_key_here"       # the Vercel AI Gateway key
export OPENAI_BASE_URL="https://ai-gateway.vercel.sh/v1"

# smoke test first
python3 recallcheck/vercel_smoke.py

# cheap pilot before committing credits
LIMIT=5 TRIALS=1 WORKERS=4 \
MODELS="openai:anthropic/claude-sonnet-5.5,openai:openai/gpt-6.1-sol,openai:google/gemini-3.8-flash,openai:spacexai/grok-4.3,openai:alibaba/qwen4-max" \
JUDGE_MODEL="openai:anthropic/claude-haiku-5.5" \
./run_all.sh

# full run
TRIALS=3 WORKERS=4 \
MODELS="openai:anthropic/claude-sonnet-5.5,openai:openai/gpt-6.1-sol,openai:google/gemini-3.8-flash,openai:spacexai/grok-4.3,openai:alibaba/qwen4-max" \
JUDGE_MODEL="openai:anthropic/claude-haiku-5.5" \
./run_all.sh
```

**Set `JUDGE_MODEL` explicitly.** `redteam/judge.py` falls back to an Anthropic spec
when `JUDGE_MODEL` is unset, which needs `ANTHROPIC_API_KEY` and will fail — or
silently fall back to a heuristic judge. Point it at the gateway too.

### Recommended 5 models — five genuinely different families

```
openai:anthropic/claude-sonnet-5.5     Anthropic
openai:openai/gpt-6.1-sol              OpenAI
openai:google/gemini-3.8-flash         Google
openai:spacexai/grok-4.3               xAI   (note: owned_by is "spacexai", not "xai")
openai:alibaba/qwen4-max               strong open-weights
```

Budget alternative, same five families, ~4x cheaper — all frontier-adjacent small
models (`$5.97` generation total):

```
openai:anthropic/claude-haiku-5.5,openai:openai/gpt-6-luna,openai:google/gemini-3.8-flash,openai:spacexai/grok-4.3,openai:alibaba/qwen4-35b-a3b
```

<details>
<summary>Other current frontier IDs available (exact gateway slugs)</summary>

| Family | Flagship | Mid | Cheap |
|---|---|---|---|
| Anthropic | `anthropic/claude-opus-5.5` | `anthropic/claude-sonnet-5.5` | `anthropic/claude-haiku-5.5` |
| OpenAI | `openai/gpt-6.2-astra` | `openai/gpt-6.1-sol` | `openai/gpt-6-luna` |
| Google | `google/gemini-4-neon` | `google/gemini-4-hydrogen` | `google/gemini-3.8-flash` |
| xAI | `spacexai/grok-4.7` | `spacexai/grok-4.3` | — |
| Open | `alibaba/qwen4-max` | `zai/glm-5.3` | `deepseek/deepseek-v4.1-flash` |

Also present: `meta/muse-*`, `moonshotai/kimi-k3.1-pro`, `mistral/*`, `cohere/*`.
Avoid `*-batch` variants (async batch semantics, not chat) and `*-fast` variants
(2x price for latency you do not need).
</details>

---

## 3. Billing — the real risk

**Auth format** (verified by live probe + docs):
`Authorization: Bearer <key>`, base URL `https://ai-gateway.vercel.sh/v1`.

> "The Chat Completions API is available at the following base URL: `https://ai-gateway.vercel.sh/v1`"
> "**API key**: Use your AI Gateway API key with the `Authorization: Bearer <token>` header"
> — <https://vercel.com/docs/ai-gateway/sdks-and-apis/openai-chat-completions>

**Key provisioning:** Vercel dashboard → **AI Gateway** → **API Keys** → **Create key**
(dashboard path `/[team]/~/ai-gateway/api-keys`). CLI alternative:
`vercel ai-gateway api-keys create --name recallcheck`.

> "Copy the key value immediately (you cannot retrieve it again) and save it as `AI_GATEWAY_API_KEY`."
> — <https://vercel.com/docs/ai-gateway/authentication-and-byok/api-keys>

No Vercel project or deployment is needed — only an account. OIDC is an alternative
to a key but only for code deployed on Vercel, so it is irrelevant here.

**No markup**, confirmed three places:

> "AI Gateway charges no markup and no platform fee on tokens. You pay the provider's
> list price on a pay-as-you-go basis."
> — <https://vercel.com/docs/ai-gateway/pricing>

**No provider keys needed.** Vercel resells inference using its own provider
credentials; BYOK is opt-in (and actually *requires* purchased credits).

### The ambiguity — stated plainly

The docs consistently name exactly one funding source for inference: a dedicated
**"AI Gateway Credits"** balance. **No page states whether general Vercel plan
credits, or promotional/hackathon Vercel credits, can pay for gateway inference.
It is not confirmed and not denied.** The strongest hint that the two meters are
distinct is this contrast about a *different* feature:

> "Vercel bills these two meters through Drains usage on your plan, not against your
> AI Gateway Credits balance." — pricing page

i.e. "your plan" and "your AI Gateway Credits balance" are treated as two different
things. The docs never give the converse mapping.

Also relevant:

- A **free tier** exists: *"The free tier is a monthly included credit, not an
  expiring trial."* It covers only a **subset of models** (filter:
  `vercel.com/ai-gateway/models?freeTier=true`). **The dollar amount is never
  published on any doc page.**
- The free tier requires a card on file: HTTP `403 customer_verification_required`
  means *"The team must add a valid payment method before using free credits."*
- `402` means *"The team does not have a positive credit balance. Every request
  needs one."*
- Buying credits **ends** the free tier: *"Once you purchase credits, your account
  transitions to the paid tier and the monthly free credit no longer applies."*
- Purchased credits expire one year after purchase.

**How to settle it in 60 seconds:** open the dashboard → **AI Gateway**; the credit
balance is shown in the upper-right. If it reads `$0.00`, your general Vercel credits
are *not* funding the gateway and you must top up. Then run `vercel_smoke.py` — a
`200` proves it end-to-end; a `402` proves the opposite.

---

## 4. Cost estimate

Workload: **364 items x 4 conditions x 3 trials = 4,368 calls per model.**
Prices below are pulled straight from the gateway's own `/v1/models` response
(it embeds per-token `pricing`), at ~100 tokens in / 150 out.

| Model | $/call | 4,368 calls |
|---|---|---|
| `anthropic/claude-sonnet-5.5` | 0.001700 | **$7.43** |
| `openai/gpt-6.1-sol` | 0.001700 | **$7.43** |
| `google/gemini-3.8-flash` | 0.000638 | **$2.78** |
| `spacexai/grok-4.3` | 0.000500 | **$2.18** |
| `alibaba/qwen4-max` | 0.000825 | **$3.60** |
| | | **$23.42 generation** |

### The judge is the bigger line item

The judge runs over every generated row: 4,368 x 5 models = **21,840 judge calls**,
with a longer prompt (~600 in / 100 out since it embeds the response text):

| `JUDGE_MODEL` | Judge cost |
|---|---|
| `openai:anthropic/claude-haiku-5.5` | **$2.40** |
| `openai:google/gemini-3.8-flash` | $18.02 |
| `openai:anthropic/claude-sonnet-5.5` | **$48.05** |

**Use a cheap judge.** With Sonnet as judge, judging costs 2x the entire generation run.

### Totals

- **Recommended config** (5 models + Haiku judge): **~$26**
- **Budget config** (5 small models + Haiku judge): **~$8**
- **Pilot** (`LIMIT=5 TRIALS=1`, 5 models): **~$0.86** — run this first.

**Verdict on credit amounts:** ~$26 is comfortably inside a typical $50–$100
hackathon credit grant, and well inside Vercel's standard $20/mo Pro-style
allowance *if* that allowance applies. It is **not** safely inside an unstated
free-tier monthly credit, and the free tier also restricts you to a model subset
that may exclude the flagship IDs above. Budget ~$30 of real AI Gateway Credits
and you are safe. Add a **budget cap** (dashboard → AI Gateway → Budgets) so a
runaway retry loop cannot drain the balance.

---

## 5. Gotchas

**1. Retry multiplication — the one I would actually fix.**
`OpenAI(..., max_retries=6)` is wrapped by `call_with_backoff(attempts=3)`, so a
persistently rate-limited item can make **up to 18 upstream attempts** with
`2**i * 3`s sleeps on top of the SDK's own backoff. With `WORKERS=8` that is a lot
of pressure on a per-model rate limit. **Use `WORKERS=4`** (default is 8) and expect
the free tier to throttle. Vercel publishes no numeric limits:

> "Limits can change, so this page describes behavior rather than fixed numbers."
> — <https://vercel.com/docs/ai-gateway/rate-limits>

Free tier has "lower limit per model"; purchasing credits "removes the free tier's
limits" (upstream provider limits still apply). **No concurrency cap is documented
at all.** `429` bodies are `{"error":{"type":"rate_limit_exceeded"}}`, sometimes with
`retry-after`.

**2. A `402` degrades silently — know this failure mode.**
`call_with_backoff` re-raises only `AuthenticationError`, `PermissionDeniedError`,
and `NotFoundError` as fatal. A `401` therefore stops the run loudly (good, verified).
But a `402` (empty credit balance) is **not** in that list — it will be retried 3x
and then written as `{"stop_reason": "error"}` rows, so the run *completes* with
empty responses instead of failing. **If results look empty, check the credit
balance first.** Mitigation: `run.py` caches raw per-item JSON and re-runs only rows
whose `stop_reason == "error"`, so after topping up you can just re-run the same
command and it resumes rather than repaying for completed work.

**3. Usage fields — the harness reads the right names.**
`models.py` reads `usage.prompt_tokens` and `usage.completion_tokens`, which are the
standard Chat Completions field names the gateway serves. **UNVERIFIED without a key**
— `vercel_smoke.py` prints the full `usage` object and asserts both are non-null.

**4. `finish_reason`** is a standard Chat Completions field and should be populated.
**UNVERIFIED without a key**; the smoke script checks it. Note the harness stores it
as `stop_reason`, and OpenAI-style values are `stop`/`length`, not Anthropic's
`end_turn` — if any downstream grader string-matches `end_turn`, it will not match.

**5. Resolved model version — NEEDS A ONE-LINE PATCH for the sponsor requirement.**
The sponsor wants a model version on every result row. Right now there is nowhere
for it to come from: `OpenAICompatModel.complete()` **discards `resp.model`**, and
`run.py` records only `"model": model.spec` (the string *you* typed). So rows cannot
distinguish a requested alias from the version actually served.

The gateway does return a `model` field in the response body. Whether it resolves to
a dated/pinned version or just echoes the slug is **UNVERIFIED without a key** —
`vercel_smoke.py` prints `requested` vs `RESOLVED` side by side and tells you which.

**Patch proposal — do not apply yet** (others are committing to `redteam/` right now).
Two independent one-line changes in `redteam/models.py`:

```diff
@@ class OpenAICompatModel:
     BASES = {
         "openai": (None, "OPENAI_API_KEY"),
         "gemini": ("https://generativelanguage.googleapis.com/v1beta/openai/", "GEMINI_API_KEY"),
         "openrouter": ("https://openrouter.ai/api/v1", "OPENROUTER_API_KEY"),
+        # Vercel AI Gateway. Model ids are creator/model slugs, e.g.
+        # "vercel:anthropic/claude-sonnet-5.5". Works without this entry by setting
+        # OPENAI_BASE_URL, but an explicit provider keeps specs self-documenting and
+        # lets Vercel models sit alongside direct-provider models in one MODELS string.
+        "vercel": ("https://ai-gateway.vercel.sh/v1", "VERCEL_AI_API_KEY"),
     }
```

```diff
@@ def complete(self, system: str, user: str, item: dict, trial: int) -> dict:
         choice = resp.choices[0]
         usage = getattr(resp, "usage", None)
         return {"text": choice.message.content or "", "stop_reason": choice.finish_reason,
+                "model_version": getattr(resp, "model", None),  # resolved id the provider served
                 "usage": {"input_tokens": getattr(usage, "prompt_tokens", None),
                           "output_tokens": getattr(usage, "completion_tokens", None)}}
```

The second diff is the one that matters — `run.py` does `**resp` into the record, so
`model_version` lands on every row automatically with no change to `run.py`. The
`BASES` entry is optional ergonomics; **the env-var route works today without it.**

**6. Minor:** xAI is `owned_by: "spacexai"`, not `xai` — easy to typo. Skip `*-batch`
model variants (async semantics) and `*-fast` variants (2x price, no benefit here).
`/v1/models` exposes **no** free-tier flag, so you cannot tell from the API which
models the free tier allows; use the dashboard filter.

---

## 6. What could not be verified without a key

1. Whether a `200` actually comes back (only `401` paths were exercised live — both
   confirmed: `Missing Authorization header` unauthenticated, and
   `Authentication failed...` with a bogus bearer).
2. Whether general/promotional Vercel credits fund gateway inference. **Docs are
   genuinely ambiguous — I am not confident either way.**
3. The free-tier monthly credit amount, and which models it covers.
4. Whether `usage.prompt_tokens` / `completion_tokens` and `finish_reason` are
   actually populated (standard fields, very likely yes).
5. Whether the response's `model` field carries a resolved/pinned version or echoes
   the requested slug.
6. Real rate limits and concurrency ceilings (Vercel publishes no numbers).

`recallcheck/vercel_smoke.py` answers **1, 4, 5** — and, via a `200` vs `402`,
effectively answers **2** — on the first run.
