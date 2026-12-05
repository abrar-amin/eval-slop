#!/usr/bin/env bash
set -e
cd "$(dirname "$0")"
cp quote.json customer_email.md internal_note.md /app/output/
crm-cli update-deal DL-5702 --amount 27906.12 --closing-date 2027-03-29 --next-step "Await signed quote" --next-step-date 2027-03-19
