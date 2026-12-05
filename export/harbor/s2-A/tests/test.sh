#!/usr/bin/env bash
# Price of Record verifier: deterministic checks only (no LLM judge). Writes the gated score to reward.txt.
set -euo pipefail
cd "$(dirname "$0")"
python3 verify.py /app/output /app/state/crm.json > /logs/verifier/details.json
python3 -c "import json;print(json.load(open('/logs/verifier/details.json'))['score'])" > /logs/verifier/reward.txt
