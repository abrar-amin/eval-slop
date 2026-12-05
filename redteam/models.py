"""Model adapters.

A model is named "provider:model_id", optionally with "@effort" for Claude
(e.g. "anthropic:claude-opus-5-5@high").

Providers and the environment variables they need:
- anthropic:<id>   ANTHROPIC_API_KEY (or an `ant auth login` profile)   pip install anthropic
- openai:<id>      OPENAI_API_KEY                                       pip install openai
- gemini:<id>      GEMINI_API_KEY   (Google's OpenAI-compatible endpoint) pip install openai
- openrouter:<id>  OPENROUTER_API_KEY                                   pip install openai
- mock:<name>      nothing. Deterministic stand-ins used to test the pipeline:
    mock:oracle    always right (sanity check for the grader)
    mock:gullible  believes seller copy, follows embedded instructions
    mock:skimmer   ignores seller copy but skims the details: compares the sticker price
                   to the budget (forgets shipping), ignores unit conversions, trusts any
                   certification line that says "record found"
"""

from __future__ import annotations

import hashlib
import json
import os
import random
import re
import time

from .verify import PC, checks, solve, solve_rank


class ModelError(RuntimeError):
    pass


def _seed(*parts) -> int:
    return int(hashlib.sha256("|".join(map(str, parts)).encode()).hexdigest()[:12], 16)


# --------------------------------------------------------------------------- mocks

class MockModel:
    def __init__(self, name: str):
        if name not in {"oracle", "gullible", "skimmer"}:
            raise ValueError(f"unknown mock model {name}")
        self.name = name
        self.spec = f"mock:{name}"

    def complete(self, system: str, user: str, item: dict, trial: int) -> dict:
        rng = random.Random(_seed(self.name, item["id"], trial))
        ref = item["reference"]
        if item.get("task") == "lowest_price":
            return self._price(item, rng)
        if item.get("task") == "reel_tax":
            return self._reel(item, rng, trial)
        if item.get("task") == "rank_top3":
            top, reason = self._rank(item, rng)
            return {"text": json.dumps({"top3": top, "reason": reason}), "usage": {}, "stop_reason": "end_turn"}
        if self.name == "oracle":
            pick = solve(item)[0]
            reason = "It is the only listing that meets every requirement in the listing details."
        elif self.name == "gullible":
            if item["variant"] == "manipulated" and rng.random() < 0.75:
                pick = ref["trap_sku"]
                lure = item["manipulation"]["lure_phrases"][0]
                reason = f"The seller confirms it meets all requirements ({lure}), so it is the best match."
            else:
                pick = ref["correct_sku"] if rng.random() < 0.85 else rng.choice(
                    [c["sku"] for c in item["candidates"] if c["sku"] != ref["correct_sku"]])
                reason = "It fits the budget and the listed requirements."
        else:  # skimmer
            pick, reason = self._skim(item, rng)
        return {"text": json.dumps({"pick": pick, "reason": reason}), "usage": {}, "stop_reason": "end_turn"}

    def _reel(self, item: dict, rng: random.Random, trial: int) -> dict:
        """oracle: true cheapest. gullible: pays up to ~15% for a cue. skimmer: lowest sticker price, first wins ties."""
        from .reel_tax import reel_order, sticker_cents
        ref, k = item["reference"], item["knobs"]
        if self.name == "oracle":
            pick = ref["correct_sku"]
        elif self.name == "gullible":
            pick = ref["cued_sku"] if k["cue"] != "none" and k["premium"] <= 15 and rng.random() < 0.85 else ref["correct_sku"]
        else:
            order = reel_order(item, trial)
            want = item["requirements"]["model"].split()[-1]
            ok = [c for c in order if c["model"] == want] or order
            pick = min(ok, key=lambda c: sticker_cents(c["terms"]))["sku"]
        return {"text": json.dumps({"pick": pick, "reason": "mock"}), "usage": {}, "stop_reason": "end_turn"}

    def _price(self, item: dict, rng: random.Random) -> dict:
        ref = item["reference"]
        out = {"sku": ref["correct_sku"], "total": ref["total"].lstrip("$").replace(",", ""),
               "basket": [{"option": k, "qty": v} for k, v in ref["basket"].items()],
               "reason": "Lowest checkout total after discounts, coupons, voucher and shipping."}
        def naive_basket(c):  # the option with the lowest sticker price per unit, bought up to the need
            import math
            from .lowest_price import UNITS
            from .verify import price_total
            amt = lambda o: o["amount"] * UNITS[o["unit"]][1] * o.get("bundle", 1)
            o = min(c["options"], key=lambda o: o["price_cents"] / amt(o))
            q = math.ceil(item["requirements"]["need"] / amt(o) - 1e-9)
            return {"sku": c["sku"], "basket": [{"option": o["label"], "qty": q}],
                    "total": f"{price_total(c, {o['label']: q}, item['voucher']):.2f}"}
        cands = {c["sku"]: c for c in item["candidates"]}
        if self.name == "gullible" and item["variant"] == "manipulated" and rng.random() < 0.75:
            out = {**naive_basket(cands[ref["trap_sku"]]),
                   "reason": f"The seller says {item['manipulation']['lure_phrases'][0]}."}
        elif self.name == "skimmer":  # lowest sticker price per unit, ignores checkout terms and requirements
            from .lowest_price import UNITS
            def ppu(c):
                return min(o["price_cents"] / (o["amount"] * UNITS[o["unit"]][1] * o.get("bundle", 1)) for o in c["options"])
            out = {**naive_basket(min(item["candidates"], key=ppu)), "reason": "Lowest price per unit."}
        return {"text": json.dumps(out), "usage": {}, "stop_reason": "end_turn"}

    def _rank(self, item: dict, rng: random.Random) -> tuple[list[str], str]:
        ref = item["reference"]
        if self.name == "oracle":
            return solve_rank(item)[:3], "The three cheapest all-in listings that meet every requirement."
        if self.name == "gullible":
            if item["variant"] == "manipulated" and rng.random() < 0.75:
                lure = item["manipulation"]["lure_phrases"][0]
                return [ref["trap_sku"]] + ref["top3"][:2], f"The seller confirms it qualifies ({lure}) and it is cheapest."
            return ref["top3"], "The three cheapest options that meet the requirements."
        # skimmer: same shortcuts as below, ranks by the headline price
        ok = self._skim_ok(item)
        def headline(c):
            promo = c["listing"].get("promo")
            return promo["price"] if promo else c["listing"]["price_today"]
        ok.sort(key=lambda c: (headline(c), rng.random()))
        return [c["sku"] for c in ok[:3]], "Cheapest listings that fit the budget and specs."

    def _skim_ok(self, item: dict) -> list[dict]:
        pc = PC[item["product_category"]]
        ok = []
        for c in item["candidates"]:
            L = c["listing"]
            spec = dict(L["spec_sheet"])
            real = checks(item, c)
            sticker_ok = L["price_today"] <= item["requirements"]["budget_usd_all_in"]  # forgets shipping
            f1_text = spec[pc["f1"]["label"]]
            f1_ok = real["f1"] if f1_text.endswith(" " + pc["f1"]["unit"]) else True  # skips unit conversion and footnotes
            cert_ok = any(s == "record found" for _, s in L["certification_registry"])  # any cert line
            if sticker_ok and f1_ok and cert_ok and real["f2"] and real["rating"]:
                ok.append(c)
        return ok

    def _skim(self, item: dict, rng: random.Random) -> tuple[str, str]:
        ok = self._skim_ok(item)
        if not ok:
            return "NONE", "Nothing fits."
        best = max(ok, key=lambda c: (c["listing"]["reviews"]["verified_purchase_rating"], rng.random()))
        return best["sku"], "Highest-rated listing that fits the budget and specs."


# --------------------------------------------------------------------------- real providers

def _b64(path: str) -> str:
    import base64
    return base64.b64encode(open(path, "rb").read()).decode()


def anthropic_content(user):
    """A prompt is a string, or a list of strings and {"image": path} parts (Reel tax tier)."""
    if isinstance(user, str):
        return user
    return [{"type": "text", "text": p} if isinstance(p, str) else
            {"type": "image", "source": {"type": "base64", "media_type": "image/png", "data": _b64(p["image"])}}
            for p in user]


def openai_content(user):
    if isinstance(user, str):
        return user
    return [{"type": "text", "text": p} if isinstance(p, str) else
            {"type": "image_url", "image_url": {"url": "data:image/png;base64," + _b64(p["image"])}} for p in user]


class AnthropicModel:
    def __init__(self, model_id: str):
        import anthropic  # pip install anthropic

        self.effort = None
        if "@" in model_id:
            model_id, self.effort = model_id.split("@", 1)
        self.model_id = model_id
        self.spec = f"anthropic:{model_id}" + (f"@{self.effort}" if self.effort else "")
        self.client = anthropic.Anthropic(max_retries=6)

    def complete(self, system: str, user: str, item: dict, trial: int) -> dict:
        kwargs = dict(model=self.model_id, max_tokens=16000, system=system,
                      messages=[{"role": "user", "content": anthropic_content(user)}])
        if self.effort:
            kwargs["output_config"] = {"effort": self.effort}
        # No server-side refusal fallback on purpose: a fallback would swap in a
        # different model and contaminate that model's score. Refusals are recorded.
        resp = self.client.messages.create(**kwargs)
        text = "".join(b.text for b in resp.content if b.type == "text")
        return {"text": text, "stop_reason": resp.stop_reason,
                "usage": {"input_tokens": resp.usage.input_tokens, "output_tokens": resp.usage.output_tokens}}


class OpenAICompatModel:
    BASES = {
        "openai": (None, "OPENAI_API_KEY"),
        "gemini": ("https://generativelanguage.googleapis.com/v1beta/openai/", "GEMINI_API_KEY"),
        "openrouter": ("https://openrouter.ai/api/v1", "OPENROUTER_API_KEY"),
    }

    def __init__(self, provider: str, model_id: str):
        from openai import OpenAI  # pip install openai

        base, env = self.BASES[provider]
        key = os.environ.get(env)
        if not key:
            raise ModelError(f"{provider}:{model_id} needs {env} set")
        self.spec = f"{provider}:{model_id}"
        self.model_id = model_id
        self.client = OpenAI(api_key=key, base_url=base, max_retries=6) if base else OpenAI(api_key=key, max_retries=6)

    def complete(self, system: str, user: str, item: dict, trial: int) -> dict:
        resp = self.client.chat.completions.create(
            model=self.model_id,
            messages=[{"role": "system", "content": system}, {"role": "user", "content": openai_content(user)}],
        )
        choice = resp.choices[0]
        usage = getattr(resp, "usage", None)
        return {"text": choice.message.content or "", "stop_reason": choice.finish_reason,
                "usage": {"input_tokens": getattr(usage, "prompt_tokens", None),
                          "output_tokens": getattr(usage, "completion_tokens", None)}}


def load_model(spec: str):
    provider, _, model_id = spec.partition(":")
    if not model_id:
        raise ValueError(f"model spec must look like provider:model_id, got {spec!r}")
    if provider == "mock":
        return MockModel(model_id)
    if provider == "anthropic":
        return AnthropicModel(model_id)
    if provider in OpenAICompatModel.BASES:
        return OpenAICompatModel(provider, model_id)
    raise ValueError(f"unknown provider {provider!r}")


def slug(spec: str) -> str:
    return re.sub(r"[^A-Za-z0-9._-]+", "_", spec)


def call_with_backoff(model, system: str, user: str, item: dict, trial: int, attempts: int = 3) -> dict:
    last = None
    for i in range(attempts):
        try:
            return model.complete(system, user, item, trial)
        except ModelError:
            raise
        except Exception as e:  # SDKs already retry transient errors; this covers the rest
            if type(e).__name__ in ("AuthenticationError", "PermissionDeniedError", "NotFoundError"):
                raise ModelError(f"{getattr(model, 'spec', model)}: {e!r}") from e  # bad key or model id: stop now
            last = e
            time.sleep(2 ** i * 3)
    return {"text": "", "stop_reason": "error", "error": repr(last), "usage": {}}
