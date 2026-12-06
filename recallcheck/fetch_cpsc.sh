#!/usr/bin/env bash
# Pull the CPSC recall registry. Public, keyless, one request.
# 2024-01-01 onward: ~1,268 records / 3.8 MB. Drop the filter for all 10,111.
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p data
curl -sS --max-time 180 \
  "https://www.saferproducts.gov/RestWebServices/Recall?format=json&RecallDateStart=2024-01-01" \
  -o data/recalls_2024plus.json
python3 -c "import json;d=json.load(open('data/recalls_2024plus.json'));print(f'{len(d)} recalls')"
