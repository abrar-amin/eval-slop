# Provider API reference for raw-HTTP web-search adapters (checked 2026-12-05)

Sources: official docs only (developers.openai.com, platform.claude.com [docs.claude.com redirects there], ai.google.dev).
Several pages were served as cached copies from 2026-10-14 to 2026-12-05. The date of each is noted where it matters.
**UNCONFIRMED** = not found on the fetched pages.

---

## 0. Picks (use these)

| Provider | Flagship | Cheap | Web search tool |
|---|---|---|---|
| OpenAI (Responses) | `gpt-6.2-astra` | `gpt-6-luna` (mid: `gpt-6.2-sol`) | `{"type": "web_search"}` |
| Anthropic (Messages) | `claude-opus-5-5` | `claude-haiku-5-5` (mid: `claude-sonnet-5-5`) | `{"type": "web_search_20250305", "name": "web_search"}` |
| Gemini (generateContent) | `gemini-4-argon` | `gemini-3.8-flash` (cheaper: `gemini-3.5-flash-lite`) | `{"google_search": {}}` |

Cross-provider gotchas for an eval:
- **No sampling params on Claude 5.5.** `claude-opus-5-5`, `claude-sonnet-5-5`, and `claude-haiku-5-5` all reject `temperature`, `top_p`, and `top_k` with a 400. The `anthropic-version: 2026-10-21` header also removes them for every model. Don't send them.
- **No forced tool use on the large Claude models.** `claude-opus-5-5` and `claude-sonnet-5-5` reject `tool_choice` `any`/`tool` with a 400. `claude-haiku-5-5` accepts it. To force search, put the instruction in the prompt, or retry when `usage.server_tool_use.web_search_requests == 0`.
- **OpenAI can't force web search with an object.** `tool_choice` `{"type":"web_search"}` is not in the reference's ToolChoiceTypes enum, which lists only `web_search_preview*`. Use `"tool_choice": "required"` with `web_search` as the only tool.
- **Gemini source URLs are redirects.** Chunk URIs are shown as `https://vertexaisearch.cloud.google.com/...` redirect links, and `web.title` is a domain (for example `"aljazeera.com"`), not the page title. To get the real URL, follow the redirect (HEAD/GET with `allow_redirects=True`).
- **Citation offsets differ by provider:**
  - OpenAI: `start_index`/`end_index` into `output_text.text`. The unit is assumed to be characters but is UNCONFIRMED.
  - Anthropic: no offsets. Citations attach to the `text` block they support.
  - Gemini: `segment.startIndex`/`endIndex`. The unit (bytes or characters) is UNCONFIRMED on ai.google.dev. The legacy reference historically said UTF-8 bytes. Match on `segment.text` to be safe.

---

## 1. OpenAI Responses API + web search

Docs:
- https://developers.openai.com/api/docs/guides/tools-web-search (cached copy from 2026-12-04/05)
- https://developers.openai.com/api/reference/resources/responses/methods/create

`platform.openai.com/docs/...` now redirects to `developers.openai.com/api/docs/...`.

**Endpoint:** `POST https://api.openai.com/v1/responses`. Headers: `Authorization: Bearer $OPENAI_API_KEY`, `Content-Type: application/json`.

**Tool type:**
- `"web_search"` is the documented choice for new integrations. The pinned alias `"web_search_2025_08_26"` also exists.
- `"web_search_preview"` (and `web_search_preview_2025_03_11`) is for legacy integrations only. It ignores `external_web_access`.

```json
{
  "model": "gpt-6.2-astra",
  "input": "What is the current price of X?",
  "tools": [{
    "type": "web_search",
    "user_location": {"type": "approximate", "country": "US", "city": "New York", "region": "New York", "timezone": "America/New_York"},
    "search_context_size": "medium",
    "filters": {"allowed_domains": ["example.com"]}
  }],
  "tool_choice": "auto",
  "include": ["web_search_call.action.sources"]
}
```

**Request options:**
- `user_location` (Responses form, flat):
  - `type` must be `"approximate"`.
  - Optional `city`, `region`, `country`, `timezone`.
  - `country` is ISO 3166-1 alpha-2. `timezone` is IANA.
- `search_context_size`: `low`, `medium` (default), or `high`.
- `filters.allowed_domains`: up to 100 entries, written without `http(s)://`. The guide also mentions `blocked_domains`, but it does not appear in the reference schema excerpt. Treat it as UNCONFIRMED.
- `external_web_access`: boolean, default `true`. `false` gives cache-only mode.
- `include: ["web_search_call.action.sources"]` returns the full list of URLs consulted. `"web_search_call.results"` is also a valid include value.

**Allowing vs forcing search:**
- `"tool_choice": "auto"` makes search optional.
- `"tool_choice": "required"` forces a tool call. The guide says: *"Use `tool_choice: "required"` or a specific web search tool choice when search must run."*
- The specific-tool JSON for `web_search` is UNCONFIRMED. The reference ToolChoiceTypes enum is `file_search`, `web_search_preview`, `web_search_preview_2025_03_11`, `computer`, `computer_use`, `computer_use_preview`, `image_generation`, `code_interpreter`.

**Response:** parse the `output[]` array. Reasoning items may also appear; skip them.

```json
{"output": [
  {"type": "web_search_call", "id": "ws_...", "status": "completed",
   "action": {"type": "search", "query": "...", "queries": ["..."], "sources": [{"type": "url", "url": "https://..."}]}},
  {"id": "msg_...", "type": "message", "status": "completed", "role": "assistant",
   "content": [{"type": "output_text", "text": "...",
     "annotations": [{"type": "url_citation", "start_index": 2606, "end_index": 2758, "url": "https://...", "title": "Title..."}]}]}
],
 "usage": {"input_tokens": 0, "input_tokens_details": {"cached_tokens": 0}, "output_tokens": 0, "output_tokens_details": {"reasoning_tokens": 0}, "total_tokens": 0}}
```

Fields to parse:
- **Answer:** concatenate `output[i].content[j].text` where `output[i].type == "message"` and `content[j].type == "output_text"`. The `output_text` top-level field is an SDK convenience, so don't rely on it in raw HTTP.
- **Citations:** `content[j].annotations[]` where `type == "url_citation"`, using `url`, `title`, `start_index`, `end_index`.
- **Search count:** the number of `output[]` items with `type == "web_search_call"`. `action.query` is deprecated in favor of `action.queries`.
- **Sources:** `action.sources[].url`. This only appears when `include` is set.

**Model support:**
- All four current models list web search as supported (Responses tools): `gpt-6.2-astra`, `gpt-6.2-sol`, `gpt-6.1-terra`, `gpt-6-luna`.
- `gpt-6.2-astra` and `gpt-6.2-sol` reject `reasoning.effort: "none"`.
- `gpt-6-luna` supports `none`, `low`, `medium` (default), `high`, `xhigh`, and `max`.
- Legacy `gpt-5` needs effort above `minimal` for web search.
- The web-search context window is capped at 128k.

**Chat Completions search** (legacy path, only for existing integrations):
- Only the specialised model `gpt-5-search-api`, using `web_search_options`.
- Its `user_location` is nested: `{"type": "approximate", "approximate": {"country": "US", ...}}`.
- No domain filters and no full source list.
- `gpt-4o(-mini)-search-preview` shut down on 2026-07-23.

## 2. OpenAI model IDs (Dec 2026) and Chat Completions tool calling

Docs:
- https://developers.openai.com/api/docs/models
- https://developers.openai.com/api/docs/models/gpt-6.2-astra
- https://developers.openai.com/api/docs/models/gpt-6-luna
- https://developers.openai.com/api/docs/guides/function-calling

| ID | Name | $/MTok in / out (model page) | Notes |
|---|---|---|---|
| `gpt-6.2-astra` | GPT-6.2 Astra | 8 / 40 | Flagship. Input >272K tokens is billed at 2x input and 1.5x output. |
| `gpt-6.2-sol` | GPT-6.2 Sol | 2 / 10 | Balanced. |
| `gpt-6.1-terra` | GPT-6.1 Terra | 1 / 5 (models page) | The pricing page's "All models" table says 0.50 / 2.50, so this conflicts. |
| `gpt-6-luna` | GPT-6 Luna | 0.10 / 0.50 | Cheapest. No mini/nano models are listed. |

- All four have a 1.05M-token context and 128K max output.
- `gpt-6` and "GPT-6 Astra" as plain IDs are **not** current. The guide snapshot from Oct 2026 mentions `gpt-6-astra` and "GPT-6.1 Sol", which are older.
- The pricing page also has a second table showing astra at 4/20 and sol at 1/5. This is UNCONFIRMED and conflicting. Use the model-page prices (8/40, 2/10).

**Chat Completions tool calling:**
- `POST https://api.openai.com/v1/chat/completions` still supports `tools` of the form `{"type": "function", "function": {"name", "description", "parameters", "strict"}}`.
- The response has `choices[0].message.tool_calls[] = {"id", "type": "function", "function": {"name", "arguments": "<json string>"}}`.
- You return results as `{"role": "tool", "tool_call_id", "content"}`.
- `tool_choice` takes `"auto"`, `"required"`, `"none"`, a forced function, or `{"type": "allowed_tools", "mode": "auto", "tools": [...]}`.
- Model caveats:
  - The `gpt-6.2-astra` and `gpt-6.2-sol` model pages list Chat Completions and function calling as supported, with no caveat.
  - The `gpt-6-luna` page says Chat Completions function calling works **only with `reasoning_effort: "none"`**.
  - The cached function-calling guide (Oct 2026) said "GPT-6 Astra and GPT-6.1 Sol require the Responses API for tool calling".
  - Chat Completions tool calling on 6.2-astra/sol is therefore UNCONFIRMED. **Use the Responses API for all OpenAI tool calls.**

## 3. Anthropic Messages API + web search

Docs:
- https://platform.claude.com/docs/en/agents-and-tools/tool-use/web-search-tool
- https://platform.claude.com/docs/en/about-claude/models/overview
- https://platform.claude.com/docs/en/api/versioning
- https://platform.claude.com/docs/en/models/opus-5-5/migration-guide (also sonnet-5-5 and haiku-5-5)

**Endpoint:** `POST https://api.anthropic.com/v1/messages`.

**Headers:**
- `x-api-key: $ANTHROPIC_API_KEY`. The standard header name was not re-shown on the fetched pages.
- `anthropic-version`: use `2026-10-21` (latest; the docs recommend the latest). `2023-06-01` is still listed in the version history, but whether it is still accepted is UNCONFIRMED.
  - 2026-10-21 breaking changes:
    - `temperature`, `top_p`, and `top_k` are removed and return a 400.
    - A `document` block in an assistant message returns a 400.
    - A user `text` block with non-empty `citations` returns a 400.
- `content-type: application/json`.

**Tool versions:**

| Version | Adds | Notes |
|---|---|---|
| `web_search_20250305` | Basic search | Works on all models. The docs' example uses it with `claude-opus-5-5`. Simplest response shape. **Use this.** |
| `web_search_20260209` | Dynamic filtering | Search runs from inside code execution by default (`allowed_callers` defaults to `["code_execution_20260120"]`). Set `"allowed_callers": ["direct"]` for direct calls; models without programmatic tool calling return a 400 without it. |
| `web_search_20260318` | `"response_inclusion": "excluded"` | Default is `"full"`. |

```json
{
  "model": "claude-opus-5-5",
  "max_tokens": 4096,
  "messages": [{"role": "user", "content": "What is the current price of X?"}],
  "tools": [{
    "type": "web_search_20250305",
    "name": "web_search",
    "max_uses": 5,
    "user_location": {"type": "approximate", "city": "New York", "region": "New York", "country": "US", "timezone": "America/New_York"}
  }]
}
```

**Tool options:**
- `name` must be `"web_search"`.
- `allowed_domains` or `blocked_domains` are optional. Use one or the other, not both.
- `user_location`:
  - `type` must be `"approximate"`, with at least one of `city`, `region`, `country`, `timezone`.
  - `country` is ISO alpha-2; an unsupported code returns a 400.
  - `timezone` is IANA.

**Allowing vs forcing search:**
- With the tool present, Claude decides whether to search (`auto`).
- On `claude-opus-5-5` and `claude-sonnet-5-5`, `tool_choice` `any`/`tool` returns a 400: `tool_choice: type "tool" and "any" are not supported for this model.`
- `claude-haiku-5-5` accepts forced `tool_choice`, but the response then has no thinking.
- Whether `tool_choice: {"type":"tool","name":"web_search"}` applies to the server tool is UNCONFIRMED. Force search through the prompt instead.

**Response content blocks:**
- Adaptive thinking is on by default on 5.5 models, so the response may open with `thinking` blocks whose `thinking` field is empty and which carry a `signature`. Skip them.
- `budget_tokens` and `thinking: {"type": "disabled"}` are rejected on Opus 5.5.
- `max_tokens` covers thinking plus text.

```json
{"content": [
  {"type": "server_tool_use", "id": "srvtoolu_...", "name": "web_search", "input": {"query": "..."}},
  {"type": "web_search_tool_result", "tool_use_id": "srvtoolu_...",
   "content": [{"type": "web_search_result", "url": "https://...", "title": "...", "encrypted_content": "...", "page_age": "April 30, 2025"}]},
  {"type": "text", "text": "Claim sentence...",
   "citations": [{"type": "web_search_result_location", "url": "https://...", "title": "...", "encrypted_index": "...", "cited_text": "up to ~150 chars of source..."}]}
 ],
 "stop_reason": "end_turn",
 "usage": {"input_tokens": 6039, "output_tokens": 931, "server_tool_use": {"web_search_requests": 1}}}
```

Fields to parse:
- **Answer:** concatenate `text` from every block with `type == "text"`. Text is split into many blocks, and only some of them carry `citations`.
- **Citations:** `citations[]` where `type == "web_search_result_location"`, using `url`, `title`, `cited_text`. Citations are always enabled for web search.
- **Search errors:** on a search error, `web_search_tool_result.content` is an object `{"type": "web_search_tool_result_error", "error_code": ...}` with HTTP 200. The codes are `too_many_requests`, `invalid_tool_input`, `max_uses_exceeded`, `query_too_long`, `request_too_large`, and `unavailable`.
- **`stop_reason: "pause_turn"`:** the API paused a long turn. Resend with the returned assistant content appended unchanged, and loop until `end_turn`.
- **`stop_reason: "refusal"`:** possible on Opus 5.5.
- **Search count:** `usage.server_tool_use.web_search_requests`.

**Model IDs** (models overview; all have 1M context and 128K output):

| ID | Role | $/MTok in / out |
|---|---|---|
| `claude-opus-5-5` | Recommended default | 4 / 20 |
| `claude-sonnet-5-5` | | 2 / 10 |
| `claude-haiku-5-5` | | from 0.10 / 0.50 |
| `claude-fable-5-2` | Top tier | 8 / 40 |

- The page lists Mythos 5.2, 5.1, and 5, but gives no API ID strings for them.
- Programmatic per-model check: in the Models API, `capabilities.server_tools.web_search.supported`.

**OpenAI SDK compatibility endpoint** (https://platform.claude.com/docs/en/api/openai-sdk):
- Base URL `https://api.anthropic.com/v1/`, so requests go to `POST https://api.anthropic.com/v1/chat/completions`, with the Anthropic key as the Bearer key.
- `tools[].function` is fully supported, as is `parallel_tool_calls`. `strict` is ignored.
- `tool_choice` `"required"` or a named function returns a 400 on Opus 5.5, Sonnet 5.5, Fable 5.x, and Mythos 5.x. Use `"auto"`.
- `response_format` accepts only `json_schema` with `strict: true`. `n` must be 1.
- No prompt caching, and thinking is not returned.
- Web search is not mentioned, so it is UNCONFIRMED. Assume it is unavailable.
- The docs say it is *"not considered a long-term or production-ready solution"*.

## 4. Gemini: Grounding with Google Search

Docs:
- https://ai.google.dev/gemini-api/docs/generate-content/google-search (labelled "Gemini Generate Content API (Legacy)", last updated 2026-10-28)
- https://ai.google.dev/gemini-api/docs/google-search (Interactions API)
- https://ai.google.dev/gemini-api/docs/migrate-to-interactions
- https://ai.google.dev/gemini-api/docs/models

generateContent is still supported. The docs say *"`generateContent` remains fully supported, we recommend the Interactions API for all new development"*, and no shutdown date was found.

**generateContent endpoint:** `POST https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent`. Headers: `x-goog-api-key: $GEMINI_API_KEY`, `Content-Type: application/json`.

```json
{"contents": [{"parts": [{"text": "Who won the euro 2024?"}]}],
 "tools": [{"google_search": {}}]}
```

- Older models use `google_search_retrieval` instead. All current models use `google_search`.
- There is no user_location option in the grounding docs (UNCONFIRMED).
- Search is model-decided; no force option was found (UNCONFIRMED).

**Response:**

```json
{"candidates": [{
  "content": {"parts": [{"text": "Spain won Euro 2024, defeating England 2-1 in the final. ..."}], "role": "model"},
  "groundingMetadata": {
    "webSearchQueries": ["UEFA Euro 2024 winner", "..."],
    "searchEntryPoint": {"renderedContent": "<style>...</style><div>...</div>"},
    "groundingChunks": [{"web": {"uri": "https://vertexaisearch.cloud.google.com.....", "title": "aljazeera.com"}}],
    "groundingSupports": [{"segment": {"startIndex": 0, "endIndex": 85, "text": "Spain won Euro 2024, defeatin..."}, "groundingChunkIndices": [0]}]
  }}]}
```

Fields to parse:
- **Answer:** concatenate `candidates[0].content.parts[].text`.
- **Sources:** `groundingMetadata.groundingChunks[k].web.{uri,title}`. `uri` is a vertexaisearch redirect in the docs example; the page does not state this for all URIs. `title` is a domain.
- **Citation spans:** `groundingSupports[].segment.{startIndex,endIndex,text}`, plus `groundingChunkIndices` (indexes into `groundingChunks`). `segment.startIndex` can be absent when it is 0 (proto3 default; UNCONFIRMED).
- **Search count:** `len(webSearchQueries)`.
- `groundingMetadata` is absent when the model didn't search.

**Interactions API equivalent** (if needed):
- `POST https://generativelanguage.googleapis.com/v1beta/interactions` with body `{"model": "gemini-3.8-flash", "input": "...", "tools": [{"type": "google_search"}]}`.
- The response has a `steps[]` array:
  - `google_search_call`, with `arguments.queries`.
  - `google_search_result`, with `search_suggestions`.
  - `model_output`, whose text content carries `annotations[]` with `start_index`, `end_index`, and `title`.
- The annotation URL field name is inconsistent across pages (`url` with `type: "url_citation"` on one page, `uri` with no type on the migration page), so it is UNCONFIRMED.

**Model IDs:**

| Role | ID | Status |
|---|---|---|
| Flagship | `gemini-4-argon` | Stable |
| Flash | `gemini-3.8-flash` | Stable |
| Flash | `gemini-3.6-flash` | Stable, previous generation |
| Flash-Lite | `gemini-3.5-flash-lite` | Stable |
| Flash-Lite | `gemini-3.1-flash-lite` | Stable |
| Pro | `gemini-3.1-pro-preview` | Preview |

- Shut down: `gemini-2.0-flash*` and `gemini-3-pro-preview`.
- `gemini-2.5-*` is restricted to recent users.
- All of the above except `gemini-3.6-flash` and `gemini-3.1-flash-lite` are explicitly listed as supporting Search grounding; those two are UNCONFIRMED.

**OpenAI-compatible endpoint** (https://ai.google.dev/gemini-api/docs/openai):
- Base URL `https://generativelanguage.googleapis.com/v1beta/openai/`, so requests go to `POST .../v1beta/openai/chat/completions` with `Authorization: Bearer $GEMINI_API_KEY`.
- Function calling is supported (`tools`, `tool_choice: "auto"`).
- It is still in beta, and unlisted params are silently ignored.
- Google Search through `extra_body` `{"tools": [{"google_search": {}}]}`: the table says it is only for `gemini-3-pro-image-preview`, so it is UNCONFIRMED for chat models.
- Responses API compatibility is not mentioned.

## 5. Web search pricing (per call)

| Provider | Price | Source |
|---|---|---|
| OpenAI | `web_search`: **$10 / 1k calls**, plus search content tokens billed at model rates. `web_search_preview`: $10 / 1k on reasoning models, or $25 / 1k on other models with free content tokens. | https://developers.openai.com/api/docs/pricing |
| Anthropic | **$10 / 1k searches**, plus standard token costs for the search results. Failed searches are not billed. | web-search-tool page |
| Gemini 3+ | **$14 / 1k search queries**, after 5,000 free per month shared across models. Billed per query the model runs; the default paid-tier limit is 1,500 per day. Gemini 2.5 and older are billed per prompt (price UNCONFIRMED). | ai.google.dev google-search pages |
