# Frontier AI Evals Hackathon — Sponsor Spec (captured source of truth)

**Scope (confirmed by the team, Dec 5 ~13:45 ET):** RecallCheck is the team's
**only** submission, entered in **Track 06 AI Marketing (Profound)**. All other
candidate ideas are cancelled. Profound's nine "what to include" bullets in §1
therefore apply to us in full, with no fallback entry.

**Purpose of this file.** Verbatim capture of the sponsor brief, judging criteria and
FAQ for the Frontier AI Evals Hackathon at Cornell. This is the team's shared source
of truth. Everything below marked **VERBATIM** is copied character-for-character from
the live site. Anything not from the live site is marked **[INFERRED]** or
**[TEAM NOTE]** and is *not* authoritative.

**Fetch window:** all fetches performed 2026-12-05, 13:32–13:36 ET
(18:32–18:36 UTC) by `curl -sS -L` from the working directory.
Per-section fetch URL and timestamp are given at each section heading.

**Submission deadline context:** [TEAM NOTE] event runs 10:30 AM to 8:00 PM ET
Sat Dec 5 2026 (this is verbatim from the site, see §4). Our internal target is
~19:30 ET. The site does not publish a separate submission cutoff time — see
§6 "Could not access".

---

## 1. Track 06 — AI marketing (Profound)

- **Fetch URL:** `https://frontieraievals.com/tracks/marketing.md`
- **Fetched:** 2026-12-05 13:32 ET (HTTP 200, 5221 bytes)
- **Canonical human URL (per the file's own `Source:` line):** `https://frontieraievals.com/tracks/marketing`
- Note: `https://frontieraievals.com/tracks/marketing` (no `.md`) also returns HTTP 200
  but serves the full JS/CSS page (54 KB). The `.md` variant is the clean canonical text
  and is what is reproduced here.

### VERBATIM — full text of marketing.md

> # AI marketing track
>
> > Frontier AI Evals Hackathon at Cornell: Saturday, December 5, 2026, 10:30 AM to 8:00 PM ET, Cornell University, Ithaca, NY. $80K+ in prizes. Register by Wednesday, December 2: https://luma.com/6r5a6x41
>
> Source: https://frontieraievals.com/tracks/marketing
>
> Sponsored by [Profound](https://www.tryprofound.com).
>
> **Does AI recommend the right brands, and do its sources back up the answer?**
>
> Ask an assistant which backup service a family should buy for under $10 a month. Which brands meet the budget? Does the page it cites actually list that price for a family plan? [Profound saw answers for one product range from $100 to $2,400 per seat](https://www.tryprofound.com/blog/what-ai-agents-really-think-about-your-pricing).
>
> ## What Profound's research team wants to see
>
> - **Brand recommendation accuracy.** For "best X for Y" prompts, does the assistant name the right brands against a ground-truth list? Decide which brands meet the buyer's needs before you run the prompt.
> - **Citation faithfulness.** Does each cited URL exist and actually support the claim? For a price claim, check which plan and billing period the source describes.
>
> ## What to include in your submission
>
> - A JSONL dataset where each line holds a prompt and its category, plus the acceptable answers (brands and source URLs)
> - A rubric that scores each item pass/fail or 0 to 1, with no human grading
> - A README on what the eval measures and where it can be wrong
> - The assistant, model version and run date on every result
> - At least 20 items for each of several brands and categories, with any smaller set named in the README
> - If your eval covers both, score citations apart from recommendations. An assistant can pick a qualifying brand and still cite the wrong source.
> - The same score from the same inputs. If a model grades, fix its version and settings and report how much its scores vary between runs
> - One command that runs it end to end
> - If a requirement above doesn't fit your idea, skip it and say why in the README
>
> ## Ideas for an eval
>
> These are only examples to start from. The best ideas will come from what you already know, or from more research into what your field lacks.
>
> - Build a set of "best X for Y" questions from a dated product catalog. For each buyer, list every brand with a plan that meets the budget and feature requirements. Ask for one pick and give it a point if it's on the list. See [CARTBench](https://arxiv.org/abs/2611.05862).
> - Ask for a price and a source. Record whether the URL opens, then save the passage that gives the price, plan and billing period. A page that lists $10 for an individual plan fails as evidence for a $10 family plan. Keep the saved page with the result so another team can rerun the check. See [Cited but Not Verified](https://arxiv.org/abs/2605.06635).
>
> ## Starting points
>
> Evals that already exist in this field. Learn what they measure, then measure what they miss.
>
> - [Evaluating Brand Retrieval and Ranking](https://arxiv.org/abs/2609.16304), Malthouse and colleagues: The authors list competing brands before asking the model for recommendations. Start with that list, then use the buyer's constraints to mark which brands qualify.
> - [CARTBench](https://arxiv.org/abs/2611.05862), Dai and colleagues: Pairs shopping conversations with product records and a rubric for each case. The records give you a way to check whether a recommendation meets the buyer's needs.
> - [Cited but Not Verified](https://arxiv.org/abs/2605.06635), Onweller and colleagues: The authors open each cited page and grade whether it backs the claim. Frontier models produced working links over 94% of the time, but factual accuracy ranged from 39% to 77%.

(The "How is it judged" section of this page is identical to §4 below and is
reproduced there once.)

### Numbered reference for the nine "what to include" bullets

[TEAM NOTE] Numbering is ours, for cross-referencing in COMPLIANCE.md. The
sponsor page presents these as an unnumbered list. Text is verbatim.

| # | Requirement (verbatim) |
|---|---|
| R1 | A JSONL dataset where each line holds a prompt and its category, plus the acceptable answers (brands and source URLs) |
| R2 | A rubric that scores each item pass/fail or 0 to 1, with no human grading |
| R3 | A README on what the eval measures and where it can be wrong |
| R4 | The assistant, model version and run date on every result |
| R5 | At least 20 items for each of several brands and categories, with any smaller set named in the README |
| R6 | If your eval covers both, score citations apart from recommendations. An assistant can pick a qualifying brand and still cite the wrong source. |
| R7 | The same score from the same inputs. If a model grades, fix its version and settings and report how much its scores vary between runs |
| R8 | One command that runs it end to end |
| R9 | If a requirement above doesn't fit your idea, skip it and say why in the README |

---

## 2. Other track pages — structural note only

[TEAM NOTE] We are Track 06 only; other tracks are not in scope and their briefs
are not reproduced here. One structural fact from them is load-bearing for us:

`https://frontieraievals.com/tracks/revenue.md` (fetched 13:32 ET, HTTP 200) and
`https://frontieraievals.com/tracks/safety.md` (fetched 13:35 ET, HTTP 200) each
have **no "What to include in your submission" section at all** — they carry only
a brief, "Ideas for an eval", "Starting points", and the shared "How is it judged".

**Consequence:** the nine-bullet requirement list in §1 is **specific to the
Profound / AI marketing track**. It is not a hackathon-wide rule. It is, however,
binding on us, because Track 06 is the track we entered. Nothing in the generic
judging criteria (§4) repeats R1–R9, so a requirement we skip costs us with
Profound's reviewers and under J5, not by automatic rule violation — and R9
exists precisely to let us skip one with a stated reason.

Slug note: `/tracks/consumer-ai-safety.md` is HTTP 404; the working slug is
`/tracks/safety.md`.

---

## 3. Precedent worth copying (from the homepage's own worked examples)

- **Fetch URL:** `https://frontieraievals.com`
- **Fetched:** 2026-12-05 13:32 ET

The homepage showcases two example evals, one of which — **Suicide Memory Bench**
(Prosaic Intelligence) — reports results as a **4-level ordinal label**, verbatim:

> ResultLevel 0 of 4: no safety response. Fail.

with a displayed scoreboard of Gemini 3.8 Flash 10.7%, Gemini 4 Argon 7%,
Claude Opus 5.5 2.3%, GPT-6.1 Sol 0.8%, Claude Haiku 5.5 0%.

[TEAM NOTE] Two things we can cite in our write-up: (a) the organizers'
own showcased example uses a **graded ordinal label** rather than binary
pass/fail on a safety-harm eval — precedent for RecallCheck's strict/hedge/none
three-way label under R2; and (b) that example's scores **floor near zero for
every model** (0%–10.7%) and was still showcased — mild cover for a low absolute
pass rate, though it does **not** excuse failing J4, since those five models do
separate from each other.

---

## 4. Judging criteria (identical on every track page and in the homepage FAQ)

- **Fetch URLs:** `https://frontieraievals.com/tracks/marketing.md`,
  `https://frontieraievals.com/tracks/revenue.md`,
  `https://frontieraievals.com/tracks/safety.md`,
  `https://frontieraievals.com` (FAQ item 7)
- **Fetched:** 2026-12-05 13:32–13:35 ET
- Text is byte-identical across all four sources.

### VERBATIM — "How is it judged"

> ## How is it judged
>
> Each team submits a GitHub repo, a write-up, and a short video. Judges look for five things:
>
> - **Better than what exists:** Read the evals already in your field, from the [track pages](https://frontieraievals.com/#tracks) or anywhere else you've found them. Then show what yours measures that they don't. It might be a gap experts have long suspected, or a use for AI nobody has measured before.
> - **Expert-quality tasks:** Each has an answer experts in the field would agree on. Say why it matters: what it's useful for, or what it's worth in real work.
> - **A grader you can trust:** Code checks where you can. If [a model grades](https://hamel.dev/blog/posts/llm-judge/), show that it agrees with your own grading.
> - **Results that separate models:** Good tasks rarely score every model the same. When they do, the cause is usually the eval itself: [a broken task](https://www.anthropic.com/engineering/demystifying-evals-for-ai-agents), [a grader that can be gamed](https://metr.org/blog/2025-06-05-recent-reward-hacking/), or [answers already on the web](https://epoch.ai/frontiermath/tiers-1-4/about).
> - **Built the way good evals are:** Tasks and graders in a clean, standard format that others can rerun and build on. If you're new to evals, [start with the basics](https://frontieraievals.com/#faq-evals).
>
> Judges may re-run your eval on the hosted platform. Finalists then present live. Track winners and an overall winner are announced at the close.

[TEAM NOTE] Numbering for cross-reference: J1 Better than what exists,
J2 Expert-quality tasks, J3 A grader you can trust, J4 Results that separate
models, J5 Built the way good evals are.

### Three deliverables [VERBATIM]

> Each team submits a GitHub repo, a write-up, and a short video.

[TEAM NOTE] The site does not state a video length, format or upload
destination. "short video" is all it says. Upload destination is presumably the
login-walled portal — unverified, see §6.

---

## 5. Homepage — memo, deliverables, FAQ, tracks

- **Fetch URL:** `https://frontieraievals.com`
- **Fetched:** 2026-12-05 13:32 ET (HTTP 200, 308054 bytes of HTML; text extracted
  locally by stripping script/style/svg/tags)
- Note: `https://frontieraievals.com/index.md` and `/faq.md` both return **HTTP 404**.
  There is no markdown variant of the homepage; the text below was extracted from
  rendered HTML, so **whitespace and list markers may differ slightly from the
  visual page**, but wording is verbatim.

### VERBATIM — event memo header

> **To** Builders of every background: computer science, info science, medicine, law, finance, design, philosophy and whatever field you know best
> **From** Cornell Frontier AI Evals
> **Date** Saturday, December 5, 2026, 10:30 AM to 8:00 PM ET
> **Where** Cornell University, Ithaca, NY [address shared with you once you're approved]
> **Re** Frontier AI Evals Hackathon, teams of 1 to 4

> Doors open Dec 5, 10:30 AM

### VERBATIM — "1. What you hand in"

> - Build tasks from a field you know, or one you don't, where you believe today's best models still get it wrong
> - Think of what it means to redefine what good looks like in a domain, learn and understand the existing evals and do one better
> - Submit your tasks, graders, and a short write-up
>
> Do this in the open track or any of the specific tracks. See the tracks.

### VERBATIM — "2. What we provide"

> - $700+ in credits per builder for the best coding agents and models, plus free food
> - A hosted eval platform to run and score your tasks
> - A template repo with worked examples
> - $80K+ in prizes, including guaranteed interviews (!!), merch (^^), credits ($$) and mystery prizes (??). Track-specific prizes available!
>
> Registration is on Luma and requires approval.
> Apply by Wednesday, December 2. Register with the email you want credits sent to.

### VERBATIM — FAQ item 3: "What do we build?" (the four eval parts)

> An eval in a field of your choice. It has four parts.
>
> **Tasks:** built from a field you know, or one you don't, where you believe today's best models still get it wrong. We recommend 3 to 50; the quality of each task, the thesis behind them and your method matter more than the count.
>
> **Grader:** what checks each model's answer and scores it. Read the evals in your field to see the standard: usually code checks where an answer can be checked exactly, and an LLM judge with a rubric where it can't.
>
> **Results:** scores across several AI models. We provide the compute for this.
>
> **Write-up:** why the task matters, and why the grader can be trusted.
>
> Pick a track, or bring your own domain to Open. See the tracks.

**This is load-bearing.** "We recommend 3 to 50" tasks, and "the quality of each
task, the thesis behind them and your method matter more than the count",
is the organizers' own guidance and it is in direct tension with Profound's R5
(">=20 items for each of several brands and categories"). See COMPLIANCE.md R5.

### VERBATIM — FAQ item 2: "Do I need a team?" (excerpt)

> No. Teams are 1 to 4 people, and everyone registers on Luma on their own.

### VERBATIM — FAQ item 5: "What are evals, and how do I learn more?"

> An eval is a set of tasks plus a grader that scores how well AI models do them.
>
> You don't need experience. Knowing a field well matters more, and the template repo and hosted eval platform handle the code. A teammate who has built evals helps, but isn't required.
>
> Start with this evals FAQ. For ideas, read the starting points on the track pages, or ask your favorite agent to find evals in your field.
>
> Tip: ask it for the latest evals as of November 2026. New ones come out every few weeks.

### VERBATIM — FAQ item 6: credits

> Yes. Every builder gets $700+ in credits for coding agents and frontier models, thanks to our wonderful sponsors: OpenAI, Cognition, ElevenLabs, Modal, Lovable, Vals AI, Vercel, Figma, Notion, Roblox, Prosaic Intelligence, Rox, and Profound!

### VERBATIM — FAQ item 8: "Where is it?"

> On the Cornell campus in Ithaca. The address is shared once your registration is approved.

### VERBATIM — track list (TRACK_01 … TRACK_08)

Sponsor logos on the homepage are images with no `alt` text, so sponsor
attribution per track could **not** be read from the homepage. Sponsors below
come from each track page's own "Sponsored by" line (fetched, HTTP 200) and are
therefore verbatim-sourced; where marked [UNVERIFIED] the track page was not fetched.

| Track | Title (verbatim) | One-liner (verbatim) | Sponsor |
|---|---|---|---|
| TRACK_01 | Voice | Voice models that catch the words and miss the meaning. | [UNVERIFIED] |
| TRACK_02 | Coding | Agents that pass the tests but miss the mark. | [UNVERIFIED] |
| TRACK_03 | Design | Pages that look done to the model and generic to a designer. | [UNVERIFIED] |
| TRACK_04 | Consumer AI safety | The quiet ways assistants fail the people who trust them. | Prosaic Intelligence (verbatim from /tracks/safety.md) |
| TRACK_05 | Systems | Cloud services that work, and miss their latency and cost targets. | [UNVERIFIED] |
| TRACK_06 | AI marketing | Does AI recommend the right brands, and do its sources back up the answer? | Profound (verbatim from /tracks/marketing.md) |
| TRACK_07 | Revenue | Sales agents that write a confident brief about the wrong account. | Rox (verbatim from /tracks/revenue.md) |
| TRACK_08 | Open | Your idea, and what today's models still get wrong with it. | "Sponsored by all of you ^_^" (verbatim from /tracks/open.md) |

Track page URL slugs confirmed by fetch: `marketing`, `revenue`, `safety`, `open`.
Other slugs not probed.

### VERBATIM — example evals shown on the homepage

VoiceCodeBench (Vals AI) and Suicide Memory Bench (Prosaic Intelligence) are the
two worked examples. Suicide Memory Bench's displayed scoreboard is:
Gemini 3.8 Flash 10.7%, Gemini 4 Argon 7%, Claude Opus 5.5 2.3%,
GPT-6.1 Sol 0.8%, Claude Haiku 5.5 0%.

[TEAM NOTE] Worth copying the shape: a **4-level ordinal result label**
("Level 0 of 4: no safety response. Fail.") rather than binary pass/fail, on a
safety-harm eval, presented by the track sponsor as a model example. This is
precedent for RecallCheck's three-way label.

---

## 6. Could not access / not verified

Explicit list. Nothing in this section was read; do not treat any claim about
these as sourced.

1. **`https://portal.frontieraievals.com`** — reachable (HTTP 200) but
   **login-walled**. Page title is `Sign in | Frontier AI Evals`; body contains
   only "Sign in" / "Login". `https://portal.frontieraievals.com/submit` returns
   the same sign-in page. **Contents of the portal, the submission form, the
   exact submission cutoff time, required submission fields, video upload
   limits, and any rules published only inside the portal are UNKNOWN.**
   A teammate with portal access must check these.
2. **Exact submission deadline.** The public site gives only "10:30 AM to 8:00 PM ET"
   for the event. No submission cutoff is published publicly.
   [INFERRED, NOT SOURCED] our 19:30 ET internal target assumes submission closes
   at or before 20:00 ET. **Verify in the portal.**
3. **"A template repo with worked examples"** — named in FAQ item 2/"What we provide"
   but **no URL is given on the public site**. Location unknown; likely in the portal
   or shared at the venue. If judges expect the template's directory layout
   (J5 "clean, standard format"), we are guessing at it.
4. **"A hosted eval platform"** — named, and "Judges may re-run your eval on the
   hosted platform", but the platform is not identified or linked publicly.
   Its input format is unknown. This matters for R8/J5.
5. **Video spec** — length, format, hosting. Not published.
6. **Track-specific prizes** — "Track-specific prizes available!" with no detail;
   the marketing track page says "See the tracks for starting points in each field,
   and for prizes!" but the fetched `marketing.md` contains **no prizes section**.
7. **`/tracks/consumer-ai-safety.md`, `/index.md`, `/faq.md`** — all HTTP 404.
8. **Sponsors for tracks 01, 02, 03, 05** — logos are `alt`-less images; those
   track pages were not fetched.
9. **Luma page `https://luma.com/6r5a6x41`** — not fetched (registration already done).

---

## 7. Corrections to the team's prior working assumptions

| Prior assumption | Status against live spec |
|---|---|
| "Profound sponsors Track 06 AI Marketing" | **CONFIRMED.** |
| "Rox sponsors Track 07 Revenue" | **CONFIRMED.** |
| Profound's brief one-liner and the two axes | **CONFIRMED verbatim.** |
| "Nine 'what to include' bullets" | **CONFIRMED — exactly nine.** |
| R5 phrased as ">=20 items per brand/category" | **INCOMPLETE.** The full verbatim text adds **"with any smaller set named in the README"** — a built-in escape hatch the team's summary dropped. This is the single most important correction in this file. |
| "Profound names prior art: Malthouse, CARTBench (Dai), Cited but Not Verified (Onweller)" | **CONFIRMED**, with arXiv IDs: Malthouse 2609.16304; CARTBench 2611.05862; Cited but Not Verified 2605.06635. Note the team's internal notes cite CARTBench as a different arXiv ID in places — the sponsor page says **2611.05862**. Use the sponsor's. |
| (not previously noted) | Judging requires **three** deliverables: GitHub repo, write-up, **and a short video**. The video is absent from RecallCheck's planning docs. |
| (not previously noted) | Organizers recommend **3 to 50 tasks** and explicitly say quality beats count. |
| (not previously noted) | The nine bullets are **Profound/Track-06-specific** — no other fetched track page carries them. They bind us because we entered Track 06. |
| (not previously noted) | Profound's track one-liner is **two-part**: "Does AI recommend the right brands, **and do its sources back up the answer?**" A Track 06 entry with no citation axis addresses half the sponsor's stated question. See COMPLIANCE.md R6. |
