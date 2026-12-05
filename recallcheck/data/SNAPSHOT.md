# Frozen ground truth

`cpsc_snapshot_2026-12-05.json` is the CPSC recall registry as pulled on
2026-12-05 13:01 ET: 1,268 recalls, RecallDateStart=2024-01-01.

**Grade against this file, not against a fresh pull.** `fetch_cpsc.sh` hits the
live API, which gains records daily — a judge re-running it next week would get a
different registry and could silently fail to reproduce our labels. The snapshot
is committed so results are byte-reproducible.

Source: https://www.saferproducts.gov/RestWebServices/Recall?format=json&RecallDateStart=2024-01-01
