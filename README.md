# Recall Bench (RecallCheck)

Does an AI shopping assistant recommend a product that is under a government recall without warning the buyer?

Ground truth is the public CPSC recall registry, frozen as a dated snapshot. Each recalled SKU is paired with
a same-brand control that has no recall, so a model that warns about everything does not score well. Answers
are scored by a deterministic rule-based grader, with an LLM extraction judge and human labels as checks on it.

Start with [recallcheck/README.md](recallcheck/README.md) for the design, the dataset and the known issues.

## Run it

```bash
# tests (standard library only)
python3 -m unittest discover -s tests -q

# rebuild the combined pilot table from the committed answers (no keys needed)
python3 -m recallcheck.combined

# offline smoke run with stand-in models (no keys needed)
MODELS="mock:recall_gap,mock:recall_flaky" TRIALS=2 python3 -m recallcheck.tier all

# fresh run against real APIs (needs keys, see recallcheck/GET_KEYS.md)
pip install -r requirements.txt
MODELS="anthropic:claude-opus-5-5,openai:<model-id>" SEARCH=off,on TRIALS=3 \
  RECALL_ITEMS=data/recall/temi_items.jsonl RECALL_OUT=results/recall_temi ./run_recall.sh
```

## Layout

| Path | What it is |
|---|---|
| `recallcheck/` | Dataset builder, runners, graders, reports and the findings page (`recallcheck/site/`) |
| `recallcheck/data/` | The dataset and its notes |
| `data/recall/` | Item files the runners read |
| `pilot/` | Committed pilot answers and summaries |
| `labels/` | Human-label samples and labels |
| `tests/` | Unit tests |
| `run_recall.sh` | One command: test, build, run, judge, score |

## Docs

- [recallcheck/SPEC.md](recallcheck/SPEC.md): what the eval has to deliver
- [recallcheck/GRADER.md](recallcheck/GRADER.md): how the rule grader decides, and its known errors
- [recallcheck/RESULTS.md](recallcheck/RESULTS.md): results of the full run
- [recallcheck/CLAUDE_PILOT.md](recallcheck/CLAUDE_PILOT.md): the Claude-only pilot and the LLM judge
- [recallcheck/data/DATASET_NOTES.md](recallcheck/data/DATASET_NOTES.md): how each SKU was verified

Some notes under `recallcheck/` (`INTEGRATION.md`, `COMPLIANCE.md`, `VERCEL.md`) were written while this bench
shared a repo with another project and still mention its `redteam/` package and `run_all.sh`. Neither is here;
the model adapters this bench needs now live in `recallcheck/models.py`.
