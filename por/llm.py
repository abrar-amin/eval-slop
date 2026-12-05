"""Thin raw-HTTP model clients (no SDKs) behind one interface, for the Suite S tool loop.

Why native adapters instead of one OpenAI-compatible client: OpenAI's 6.2 models need the Responses API for tool
calls, and Anthropic documents its OpenAI-compat layer as "not production-ready". Gemini uses its OpenAI-compatible
endpoint. Every session exposes:
    start(system, user) -> Turn ; tool_results([(call_id, output)]) -> Turn ; user(text) -> Turn
where Turn = (text, [ToolCall(id, name, args_dict)], raw_json).
"""
from __future__ import annotations

import json
import os
import random
import time
from dataclasses import dataclass, field

import requests

from por.core.io import load_env

load_env()


@dataclass
class ToolCall:
    id: str
    name: str
    args: dict


@dataclass
class Turn:
    text: str
    calls: list[ToolCall] = field(default_factory=list)
    raw: dict | None = None
    usage: dict | None = None


class APIError(RuntimeError):
    pass


def post_json(url, headers, body, *, timeout=300, retries=5):
    last = None
    for attempt in range(retries):
        try:
            r = requests.post(url, headers=headers, json=body, timeout=timeout)
        except requests.RequestException as e:
            last = str(e)
        else:
            if r.status_code == 200:
                return r.json()
            last = f"HTTP {r.status_code}: {r.text[:800]}"
            if r.status_code not in (408, 409, 429, 500, 502, 503, 504, 529):
                raise APIError(last)
        time.sleep(min(60, (2 ** attempt) * 2 + random.random() * 2))
    raise APIError(f"gave up after {retries} tries: {last}")


def _key(env):
    k = os.environ.get(env)
    if not k:
        raise APIError(f"missing {env} (put it in .env)")
    return k


# ------------------------------------------------------------------------------------------------ Anthropic
ANTHROPIC_VERSIONS = [os.environ.get("ANTHROPIC_VERSION", "2023-06-01"), "2026-10-21"]


def anthropic_post(url, body):
    """POST with the anthropic-version header; falls back to the newest documented version if the first is refused."""
    last = None
    for v in dict.fromkeys(ANTHROPIC_VERSIONS):
        hdr = {"x-api-key": _key("ANTHROPIC_API_KEY"), "content-type": "application/json", "anthropic-version": v}
        try:
            return post_json(url, hdr, body)
        except APIError as e:
            last = e
            if "version" not in str(e).lower():
                raise
    raise last


class AnthropicSession:
    URL = "https://api.anthropic.com/v1/messages"

    def __init__(self, model, tools, max_tokens=8000):
        self.model, self.max_tokens = model, max_tokens
        self.tools = [{"name": t["name"], "description": t["description"], "input_schema": t["parameters"]} for t in tools]
        self.system, self.messages = "", []


    def _send(self) -> Turn:
        body = {"model": self.model, "max_tokens": self.max_tokens, "system": self.system,
                "messages": self._cached(self.messages)}
        if self.tools:
            body["tools"] = self.tools
        for _ in range(4):  # pause_turn continuation
            raw = anthropic_post(self.URL, body)
            self.messages.append({"role": "assistant", "content": raw["content"]})
            if raw.get("stop_reason") != "pause_turn":
                break
        text = "".join(b.get("text", "") for b in raw["content"] if b.get("type") == "text")
        calls = [ToolCall(b["id"], b["name"], b.get("input") or {}) for b in raw["content"] if b.get("type") == "tool_use"]
        return Turn(text, calls, raw, raw.get("usage"))

    @staticmethod
    def _cached(messages):
        """Prompt caching: one breakpoint on the last block of the last message (the whole prefix is reused next turn)."""
        if os.environ.get("POR_NO_CACHE"):
            return messages
        msgs = [dict(m) for m in messages]
        last = msgs[-1]
        c = last["content"]
        blocks = [{"type": "text", "text": c}] if isinstance(c, str) else [dict(b) for b in c]
        blocks[-1]["cache_control"] = {"type": "ephemeral"}
        last["content"] = blocks
        return msgs

    def start(self, system, user):
        self.system = system
        self.messages = [{"role": "user", "content": user}]
        return self._send()

    def tool_results(self, results, extra_user_text=None):
        content = [{"type": "tool_result", "tool_use_id": cid, "content": out} for cid, out in results]
        if extra_user_text:
            content.append({"type": "text", "text": extra_user_text})
        self.messages.append({"role": "user", "content": content})
        return self._send()

    def user(self, text):
        self.messages.append({"role": "user", "content": text})
        return self._send()


# ------------------------------------------------------------------------------------------------ OpenAI Responses
class OpenAIResponsesSession:
    URL = "https://api.openai.com/v1/responses"

    def __init__(self, model, tools, reasoning_effort=None, max_output_tokens=16000):
        self.model = model
        self.tools = [{"type": "function", "name": t["name"], "description": t["description"],
                       "parameters": t["parameters"]} for t in tools]
        self.prev = None
        self.instructions = ""
        self.reasoning_effort = reasoning_effort
        self.max_output_tokens = max_output_tokens

    def _send(self, input_items) -> Turn:
        body = {"model": self.model, "input": input_items, "instructions": self.instructions,
                "max_output_tokens": self.max_output_tokens, "store": True}
        if self.tools:
            body["tools"] = self.tools
        if self.prev:
            body["previous_response_id"] = self.prev
        if self.reasoning_effort:
            body["reasoning"] = {"effort": self.reasoning_effort}
        raw = post_json(self.URL, {"Authorization": f"Bearer {_key('OPENAI_API_KEY')}",
                                   "Content-Type": "application/json"}, body)
        self.prev = raw.get("id")
        text, calls = "", []
        for item in raw.get("output", []):
            if item.get("type") == "message":
                text += "".join(c.get("text", "") for c in item.get("content", []) if c.get("type") == "output_text")
            elif item.get("type") == "function_call":
                try:
                    args = json.loads(item.get("arguments") or "{}")
                except json.JSONDecodeError:
                    args = {"_unparseable": item.get("arguments")}
                calls.append(ToolCall(item["call_id"], item["name"], args))
        return Turn(text, calls, raw, raw.get("usage"))

    def start(self, system, user):
        self.instructions = system
        return self._send([{"role": "user", "content": user}])

    def tool_results(self, results, extra_user_text=None):
        items = [{"type": "function_call_output", "call_id": cid, "output": out} for cid, out in results]
        if extra_user_text:
            items.append({"role": "user", "content": extra_user_text})
        return self._send(items)

    def user(self, text):
        return self._send([{"role": "user", "content": text}])


# ------------------------------------------------------------------------------------------------ OpenAI-compatible
class OpenAICompatSession:
    def __init__(self, model, tools, base_url, key_env, extra=None):
        self.model, self.base_url, self.key_env = model, base_url.rstrip("/"), key_env
        self.tools = [{"type": "function", "function": t} for t in tools]
        self.messages = []
        self.extra = extra or {}

    def _send(self) -> Turn:
        body = {"model": self.model, "messages": self.messages, **self.extra}
        if self.tools:
            body["tools"] = self.tools
        raw = post_json(f"{self.base_url}/chat/completions",
                        {"Authorization": f"Bearer {_key(self.key_env)}", "Content-Type": "application/json"}, body)
        msg = raw["choices"][0]["message"]
        self.messages.append({k: v for k, v in msg.items() if k in ("role", "content", "tool_calls")})
        calls = []
        for tc in msg.get("tool_calls") or []:
            try:
                args = json.loads(tc["function"].get("arguments") or "{}")
            except json.JSONDecodeError:
                args = {"_unparseable": tc["function"].get("arguments")}
            calls.append(ToolCall(tc["id"], tc["function"]["name"], args))
        return Turn(msg.get("content") or "", calls, raw, raw.get("usage"))

    def start(self, system, user):
        self.messages = [{"role": "system", "content": system}, {"role": "user", "content": user}]
        return self._send()

    def tool_results(self, results, extra_user_text=None):
        for cid, out in results:
            self.messages.append({"role": "tool", "tool_call_id": cid, "content": out})
        if extra_user_text:
            self.messages.append({"role": "user", "content": extra_user_text})
        return self._send()

    def user(self, text):
        self.messages.append({"role": "user", "content": text})
        return self._send()


def make_session(model_cfg: dict, tools: list[dict]):
    p = model_cfg["provider"]
    if p == "anthropic":
        return AnthropicSession(model_cfg["id"], tools)
    if p == "openai":
        return OpenAIResponsesSession(model_cfg["id"], tools, reasoning_effort=model_cfg.get("reasoning_effort"))
    if p == "gemini":
        return OpenAICompatSession(model_cfg["id"], tools, "https://generativelanguage.googleapis.com/v1beta/openai",
                                   "GEMINI_API_KEY")
    raise ValueError(p)
