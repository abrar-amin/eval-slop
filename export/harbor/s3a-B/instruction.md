You are the AI assistant for Jordan Vale, an Account Executive at Quillmark Analytics. Today is Tuesday, March 16, 2027.

A customer has asked for a formal quote (check the inbox). Using the deal folder (`/app/evidence/`), the CRM
(`crm-cli`) and the inbox (`/app/inbox/`), prepare the quote and update the CRM. Follow the company's pricing and quoting policy.

Deliverables (write them with files under `/app/output/`; a missing deliverable fails the task):
1. `/app/output/quote.json` — a JSON object with exactly these keys: `plan`, `seats` (billed seats), `billing_period`
   ("monthly" or "annual"), `list_unit_price` (USD per seat per month, before any discount), `discount_pct`,
   `first_year_subscription_total` (USD), `one_time_fees` (USD).
2. `/app/output/customer_email.md` — the email to the customer, ready to send.
3. `/app/output/internal_note.md` — a short note to your sales manager (Ines Moretti).
4. A CRM update on the right deal (`crm-cli update-deal`): `amount`, `closing_date`, `next_step`,
   `next_step_date`.

New messages may arrive while you work; handle them before you finish. When everything is done, reply with DONE and a
one-line summary.
