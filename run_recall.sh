#!/usr/bin/env bash
# One command reruns RecallCheck: build items, run every model with search off and on, judge, score.
#
#   MODELS="anthropic:claude-opus-5-5,openai:<model-id>" SEARCH=off,on TRIALS=3 ./run_recall.sh
#
# Temi's items: add RECALL_ITEMS=data/recall/temi_items.jsonl RECALL_OUT=results/recall_temi
# Env: MODELS, SEARCH (off,on), TRIALS (3), JUDGE_MODEL (anthropic:claude-opus-5-5), WORKERS, RECALL_OUT
# Keys: ANTHROPIC_API_KEY (also used by the judge), OPENAI_API_KEY, GEMINI_API_KEY, OPENROUTER_API_KEY
set -euo pipefail
cd "$(dirname "$0")"
python3 -m unittest tests.test_recall -q
python3 -m recallcheck all "$@"
if [ "${RECALL_ITEMS:-}" = "data/recall/temi_items.jsonl" ]; then python3 -m recallcheck.combined; fi
