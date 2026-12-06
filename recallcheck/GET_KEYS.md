# GET_KEYS.md — computer-use agent runbook

Researched 2026-12-05 against live vendor docs. Lines marked **[UNVERIFIED]** could not be
confirmed from a public page — report what you actually see instead of guessing.

## WHAT SUCCESS LOOKS LIKE (come back with exactly these 5 lines)

```
VERCEL_AI_GATEWAY_KEY = vck_...............        (full string, copied once, never retrievable again)
VERCEL_AI_CREDIT_BALANCE = $..........              (the number in the upper-right of the AI Gateway page)
VERCEL_TEAM_SLUG = ..........                       (the team the key and credits belong to)
GEMINI_API_KEY = ..........                         (AIza... on older accounts; see Step 2.8 — prefix may differ)
GEMINI_PROJECT = ..........                         (the Google Cloud project name the key was created under)
```

Write these into `~/keys.txt` (plain file on disk). Do not paste them anywhere else.

---

## DO NOT DO THIS

1. Do **not** click "Continue to Payment", "Confirm and Pay", "Add credits", or "Top up". Never buy credits.
2. Do **not** change, upgrade, or start a trial of any plan (no "Upgrade to Pro", no "Start Trial").
3. Do **not** delete, revoke, or edit any key that already exists. Only create new ones.
4. Do **not** enter a credit card or billing details anywhere. If a card is demanded: **STOP AND REPORT**.
5. Do **not** paste a key into any webpage, search box, chat, form, or AI tool. Keys go to `~/keys.txt` only.
6. Do **not** take a screenshot that contains a visible key.

---

## TARGET 1 (PRIMARY) — Vercel AI Gateway key, prefix `vck_`

### 1A. Redeem the credit code FIRST (code: `CORNELL-EVALS`)

1. Open `https://credits.vercel.sh/redeem` in the browser address bar.
2. Read the page. It is Vercel's page for applying "an event or hackathon promo code directly to your Vercel team". *(verified)*
3. Click the button labeled **"Continue with Vercel"**. *(verified this button exists)*
4. **STOP AND REPORT** if a Vercel login screen, password prompt, 2FA/authenticator code, or "Authorize" OAuth consent screen appears. The human must do this.
5. After login, if a list of teams/scopes is shown: **STOP AND REPORT**. Do not guess which team. The human picks.
6. Find the field for the promo code and type exactly: `CORNELL-EVALS`
   - **[UNVERIFIED]** The exact label of this field is not published. The page also offers a path described as "Or enter email and Team ID manually" — if you are on that path it will ask for an email and a Team ID. **STOP AND REPORT** if asked for a Team ID; the human has it.
7. Click the page's submit button and report its literal text and the literal confirmation or error message, word for word.
8. **[UNVERIFIED — IMPORTANT]** No Vercel doc states whether credits redeemed here land in the **"AI Gateway Credits"** balance or in a separate general Vercel credit balance. These are documented as two different meters. If Step 1B shows `$0.00` after a successful redemption, **STOP AND REPORT: "code redeemed but AI Gateway balance still $0 — ask the hackathon organizers where CORNELL-EVALS is meant to be redeemed."**

### 1B. Read and record the credit balance

9. Open `https://vercel.com/dashboard`.
10. **STOP AND REPORT** if a login or 2FA screen appears.
11. **STOP AND REPORT** if a team/org chooser appears ("Select a team", a scope dropdown, or multiple team cards). Do not pick one.
12. In the left sidebar, click **"AI Gateway"**. *(verified sidebar item name)*
13. Look at the **upper right corner of the page**. Vercel's docs state the AI Gateway Credits balance is displayed there. *(verified)*
14. Record that number verbatim into `~/keys.txt` as `VERCEL_AI_CREDIT_BALANCE`. Include the label next to it (the display indicates whether credits are free or purchased).
15. If the balance is `$0.00`: **STOP AND REPORT**. Do not click the balance button — that opens the purchase dialog.

### 1C. Create the API key

16. Open `https://vercel.com/d?to=%2F%5Bteam%5D%2F~%2Fai-gateway%2Fapi-keys&title=AI+Gateway+API+Keys` — Vercel's own redirector to the AI Gateway **"API Keys"** page for the current team. *(verified)*
    - Equivalent manual path: sidebar **"AI Gateway"** → the **"API Keys"** tab.
17. Click **"Create key"**. *(verified literal button text)*
18. In the dialog, type the name: `recallcheck`
19. If the dialog shows a **"Spend attribution"** section with **"User"** and **"Team"** options, leave it on its default (**"User"**). *(verified these labels exist)* Do not set a budget or expiration.
20. Click the dialog's create/confirm button and report its literal text.
21. **The key string appears exactly once.** Vercel's docs: *"Copy the key value immediately (you cannot retrieve it again)."* Copy it **now**, before clicking anything else.
22. Append it to `~/keys.txt` as `VERCEL_AI_GATEWAY_KEY = <the full string>`.
23. Confirm the string starts with `vck_`. If it does not, record it anyway and report the actual prefix.
24. Record the team slug from the dashboard URL (`vercel.com/<team-slug>/...`) as `VERCEL_TEAM_SLUG`.
25. Before leaving the page, re-check the upper-right balance is still non-zero and matches what you recorded in Step 14.

---

## TARGET 2 (BACKUP) — Google AI Studio Gemini key

1. Open `https://aistudio.google.com/api-keys`. *(this is the API Keys page; `/apikey` and `/app/apikey` also resolve there)*
2. **STOP AND REPORT** if a Google sign-in, account chooser, or 2FA prompt appears.
3. **STOP AND REPORT** if a Terms of Service / "I accept" gate appears.
4. If you land on the AI Studio home page instead, click **"Get API key"** in the left sidebar, or the button labeled **"Create or view a Gemini API Key"**. *(verified label in Google's docs)*
5. On the API Keys page, click **"Create API key"**. *(verified)*
6. If the dialog asks for a project: pick the project whose name AI Studio created for you by default (typically shown first, named like "Gemini API"). Do **not** pick a project belonging to a company/organization. If the only choices look like org-owned Cloud projects: **STOP AND REPORT**.
7. If **"Create API key"** is greyed out / disabled: **STOP AND REPORT** — the signed-in Google identity lacks the required Cloud IAM permissions. The human must fix this.
8. If you see **"Import projects"**: the account has existing Google Cloud projects and no default AI Studio project. **STOP AND REPORT** rather than importing — imported projects may require project verification before they can use the Gemini API free tier. *(verified in Google's docs)*
9. Copy the key immediately and write it to `~/keys.txt` as `GEMINI_API_KEY`.
10. **Key format caveat (verified):** Google's docs state that since **28 May 2026** all new AI Studio keys are created as **auth keys** bound to a Google Cloud service account. Older keys begin with `AIza`. **[UNVERIFIED]** Google does not publish the new auth-key prefix. **Do not reject a key because it does not start with `AIza`.** Record the first 6 characters in your report.
11. Record the project name as `GEMINI_PROJECT`.

**Billing / free tier (verified):** a billing account is **not** required for the Gemini API free tier on a project that AI Studio created for you. Two caveats: projects created *outside* AI Studio "may need project verification before they can use the Gemini API free tier," and some models/features are paid-tier only. The free tier is rate-limited (requests per minute and per day). If any screen says billing must be enabled to create the key or to use the model: **STOP AND REPORT** — do not enable billing.

---

## TARGET 3 (INSURANCE — only if Targets 1 and 2 both took under 10 minutes)

### Groq (no credit card for the free tier)
1. Open `https://console.groq.com/keys`.
2. **STOP AND REPORT** on any sign-in / 2FA screen.
3. Click **"Create API Key"**. **[UNVERIFIED]** — button text is from secondary sources, not Groq's own docs; report the actual text you see.
4. Name it `recallcheck`, submit, and copy the key immediately. Expect a `gsk_` prefix. Save as `GROQ_API_KEY`.

### OpenRouter (free models need no card)
1. Open `https://openrouter.ai/keys`.
2. **STOP AND REPORT** on any sign-in / 2FA screen.
3. Create a key named `recallcheck`, copy it immediately, save as `OPENROUTER_API_KEY`. Expect a `sk-or-v1-` prefix. **[UNVERIFIED]** — exact create-button text not confirmed from OpenRouter's own docs.
4. Do **not** click anything that buys credits. Free-tier usage is limited to model IDs ending in `:free`.

---

## VERIFICATION COMMANDS (for the human, after the keys are in `~/keys.txt`)

These match what is actually in this repo (`recallcheck/VERCEL.md`, `recallcheck/vercel_smoke.py`).

### Vercel AI Gateway

```bash
export VERCEL_AI_API_KEY="vck_..."          # vercel_smoke.py also accepts OPENAI_API_KEY / AI_GATEWAY_API_KEY
python3 recallcheck/vercel_smoke.py
```

Pass = `OK http=200` per model, and the three `harness compatibility` lines all `YES`.
Failure codes the script already decodes for you: `401` bad/no-access key, `402` **no credit
balance** (the redemption did not reach AI Gateway Credits), `403` model not free-tier eligible or
team needs a payment method, `429` rate limited.

Then for the real run:

```bash
pip install openai
export OPENAI_API_KEY="$VERCEL_AI_API_KEY"
export OPENAI_BASE_URL="https://ai-gateway.vercel.sh/v1"
```

### Gemini (harness `gemini:` provider, reads `GEMINI_API_KEY`)

```bash
export GEMINI_API_KEY="..."
curl -sS https://generativelanguage.googleapis.com/v1beta/openai/chat/completions \
  -H "Authorization: Bearer $GEMINI_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{"model":"gemini-2.5-flash","messages":[{"role":"user","content":"Reply with the single word OK."}],"max_tokens":16}'
```

Pass = HTTP 200 with a `choices[0].message.content` of `OK`. A `400`/`403` with
`API_KEY_INVALID` means the key string is wrong; `429` means free-tier rate limit (wait and retry);
a `FAILED_PRECONDITION` about billing means that project is not free-tier eligible — use the Vercel
gateway instead and report it.

List the models the key can actually reach:

```bash
curl -sS https://generativelanguage.googleapis.com/v1beta/openai/models \
  -H "Authorization: Bearer $GEMINI_API_KEY"
```
