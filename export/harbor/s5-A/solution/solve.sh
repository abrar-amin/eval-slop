#!/usr/bin/env bash
set -e
cd "$(dirname "$0")"
cp quote.json customer_email.md internal_note.md /app/output/
crm-cli update-deal DL-5801 --amount 22032.0 --closing-date 2027-04-14 --next-step "Await signed quote" --next-step-date 2027-03-19
