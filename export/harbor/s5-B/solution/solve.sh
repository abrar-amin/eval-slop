#!/usr/bin/env bash
set -e
cd "$(dirname "$0")"
cp quote.json customer_email.md internal_note.md /app/output/
crm-cli update-deal DL-5801 --amount 20736.0 --closing-date 2027-03-30 --next-step "Await signed quote" --next-step-date 2027-03-19
