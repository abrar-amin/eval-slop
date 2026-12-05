#!/usr/bin/env bash
# One command reruns everything: build the dataset, verify every answer,
# run every model for every trial, grade, judge, and write the reports.
#
#   ./run_all.sh                                   # mock models, no keys needed
#   MODELS="anthropic:claude-opus-5-5,openai:<model-id>,gemini:<model-id>" TRIALS=3 ./run_all.sh
#   LIMIT=5 MODELS=... ./run_all.sh                # pilot: 5 pairs per category
#
# Env: MODELS, PROMPTS (plain,guarded), TIERS (reel,price,frontier,hard,standard), TRIALS, LIMIT, WORKERS, JUDGE_MODEL, OUT
# Keys: ANTHROPIC_API_KEY, OPENAI_API_KEY, GEMINI_API_KEY, OPENROUTER_API_KEY
set -euo pipefail
cd "$(dirname "$0")"
python3 -m unittest discover -s tests -q
python3 -m redteam all --out "${OUT:-results}" "$@"
