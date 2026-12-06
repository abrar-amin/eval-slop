"""Model adapters and the on-disk answer cache layout.

A model is named "provider:model_id", optionally with "@effort" for Claude
(e.g. "anthropic:claude-opus-5-5@high").

Providers and the environment variables they need:
- anthropic:<id>   ANTHROPIC_API_KEY (or an `ant auth login` profile)   pip install anthropic
- openai:<id>      OPENAI_API_KEY                                       pip install openai
- gemini:<id>      GEMINI_API_KEY   (Google's OpenAI-compatible endpoint) pip install openai
- openrouter:<id>  OPENROUTER_API_KEY                                   pip install openai

Offline stand-ins ("mock:recall_gap" and friends) live in tier.py.
"""

from __future__ import annotations

import os
import re
import time
from pathlib import Path


class ModelError(RuntimeError):
    pass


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
                      messages=[{"role": "user", "content": user}])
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
            messages=[{"role": "system", "content": system}, {"role": "user", "content": user}],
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
    if provider == "anthropic":
        return AnthropicModel(model_id)
    if provider in OpenAICompatModel.BASES:
        return OpenAICompatModel(provider, model_id)
    raise ValueError(f"unknown provider {provider!r}")


def slug(spec: str) -> str:
    return re.sub(r"[^A-Za-z0-9._-]+", "_", spec)


def raw_path(out: Path, spec: str, prompt_variant: str, trial: int, item_id: str) -> Path:
    return out / "raw" / slug(spec) / prompt_variant / f"t{trial}" / f"{item_id}.json"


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
