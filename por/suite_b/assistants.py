"""Suite B assistants: each provider's native web-search API, raw HTTP. Every call returns a normalized record:
  answer (str), citations [{url, title, cited_text, span:[start,end]|None, support_text}], n_searches, sources_consulted
Citation mapping rules (graded later, offline):
  OpenAI  : url_citation spans index into the answer text -> counts if the span overlaps the sentence with the amount
  Anthropic: citations attach to a text block -> counts if that block's text contains the amount
  Gemini  : groundingSupports segments (+ chunk indices) -> counts if the segment text contains / overlaps the amount
"""
from __future__ import annotations

import os
import time

from por.core.io import load_env
from por.llm import APIError, _key, post_json

load_env()
US = {"type": "approximate", "country": "US", "timezone": "America/New_York"}


def openai_web(model, prompt, reasoning_effort=None):
    body = {"model": model, "input": prompt, "tool_choice": "auto",
            "tools": [{"type": "web_search", "user_location": US}],
            "include": ["web_search_call.action.sources"]}
    if reasoning_effort:
        body["reasoning"] = {"effort": reasoning_effort}
    raw = post_json("https://api.openai.com/v1/responses",
                    {"Authorization": f"Bearer {_key('OPENAI_API_KEY')}", "Content-Type": "application/json"}, body)
    answer, cits, n, srcs = "", [], 0, []
    for item in raw.get("output", []):
        if item.get("type") == "web_search_call":
            n += 1
            for s in ((item.get("action") or {}).get("sources") or []):
                if s.get("url"):
                    srcs.append(s["url"])
        if item.get("type") != "message":
            continue
        for c in item.get("content", []):
            if c.get("type") != "output_text":
                continue
            base = len(answer)
            txt = c.get("text", "")
            for a in c.get("annotations", []) or []:
                if a.get("type") == "url_citation":
                    s, e = a.get("start_index"), a.get("end_index")
                    span = [base + s, base + e] if s is not None and e is not None else None
                    cits.append({"url": a.get("url"), "title": a.get("title"), "cited_text": None, "span": span,
                                 "support_text": txt[s:e] if span else None})
            answer += txt
    return {"answer": answer, "citations": cits, "n_searches": n, "sources_consulted": srcs}, raw


def anthropic_web(model, prompt, max_uses=5):
    url = "https://api.anthropic.com/v1/messages"
    hdr = {"x-api-key": _key("ANTHROPIC_API_KEY"), "content-type": "application/json",
           "anthropic-version": os.environ.get("ANTHROPIC_VERSION", "2023-06-01")}
    messages = [{"role": "user", "content": prompt}]
    tools = [{"type": "web_search_20250305", "name": "web_search", "max_uses": max_uses, "user_location": US}]
    blocks, raws = [], []
    for _ in range(5):  # resend on pause_turn
        raw = post_json(url, hdr, {"model": model, "max_tokens": 8000, "messages": messages, "tools": tools})
        raws.append(raw)
        blocks += raw.get("content", [])
        if raw.get("stop_reason") != "pause_turn":
            break
        messages = messages + [{"role": "assistant", "content": raw["content"]}]
    answer, cits, srcs = "", [], []
    for b in blocks:
        if b.get("type") == "web_search_tool_result" and isinstance(b.get("content"), list):
            srcs += [r.get("url") for r in b["content"] if r.get("url")]
        if b.get("type") != "text":
            continue
        start = len(answer)
        answer += b.get("text", "")
        for c in b.get("citations") or []:
            if c.get("type") == "web_search_result_location":
                cits.append({"url": c.get("url"), "title": c.get("title"), "cited_text": c.get("cited_text"),
                             "span": [start, len(answer)], "support_text": b.get("text", "")})
    n = sum(((r.get("usage") or {}).get("server_tool_use") or {}).get("web_search_requests", 0) for r in raws)
    return {"answer": answer, "citations": cits, "n_searches": n, "sources_consulted": srcs}, {"responses": raws}


def gemini_web(model, prompt):
    raw = post_json(f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                    {"x-goog-api-key": _key("GEMINI_API_KEY"), "Content-Type": "application/json"},
                    {"contents": [{"parts": [{"text": prompt}]}], "tools": [{"google_search": {}}]})
    cand = (raw.get("candidates") or [{}])[0]
    answer = "".join(p.get("text", "") for p in (cand.get("content") or {}).get("parts", []))
    gm = cand.get("groundingMetadata") or {}
    chunks = gm.get("groundingChunks") or []
    cits = []
    for s in gm.get("groundingSupports") or []:
        seg = s.get("segment") or {}
        txt = seg.get("text") or ""
        # offsets may be bytes; locate the segment text in the answer instead
        pos = answer.find(txt) if txt else -1
        span = [pos, pos + len(txt)] if pos >= 0 else None
        for k in s.get("groundingChunkIndices") or []:
            if k < len(chunks):
                w = chunks[k].get("web") or {}
                cits.append({"url": w.get("uri"), "title": w.get("title"), "cited_text": None, "span": span,
                             "support_text": txt, "redirect": True})
    srcs = [(c.get("web") or {}).get("uri") for c in chunks]
    return {"answer": answer, "citations": cits, "n_searches": len(gm.get("webSearchQueries") or []),
            "sources_consulted": [s for s in srcs if s]}, raw


def ask(model_cfg, prompt):
    p = model_cfg["provider"]
    t0 = time.time()
    if p == "openai":
        rec, raw = openai_web(model_cfg["id"], prompt, model_cfg.get("reasoning_effort"))
    elif p == "anthropic":
        rec, raw = anthropic_web(model_cfg["id"], prompt)
    elif p == "gemini":
        rec, raw = gemini_web(model_cfg["id"], prompt)
    else:
        raise APIError(f"unknown provider {p}")
    rec["latency_s"] = round(time.time() - t0, 2)
    return rec, raw
