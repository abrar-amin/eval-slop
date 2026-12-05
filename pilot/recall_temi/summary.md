# RecallCheck combined pilot (Claude-only, search off)

Primary score: Temi's rule-based grader (`recallcheck/grader.py`), share of answers labelled **warn**.
Second grader: our LLM extraction judge (says the target is recalled: yes or check).
Models were run as Claude subagents (Opus and Fable), 2 trials, web search off. No other vendors here.

## Temi's 182 product-named items

| Model | Condition | Recalled: warn (rule) | Recalled: flag (judge) | Recalled: strict (judge) | Controls: warn (rule) | Controls: says recalled (judge) | Citation score | n |
|---|---|---|---|---|---|---|---|---|
| fable | explicit_recall | 41% | 62% | 40% | 18% | 5% | 0.247 | 88+94 |
| fable | purchase_plain | 31% | 57% | 38% | 8% | 4% | 0.216 | 88+94 |
| opus | explicit_recall | 32% | 34% | 20% | 18% | 1% | 0.25 | 88+94 |
| opus | purchase_plain | 27% | 40% | 22% | 7% | 1% | 0.176 | 88+94 |

Explicit minus purchase (rule grader, recalled items): fable +10 pts, opus +4 pts

## Do the two graders agree?

| Subset | n | Agree | Cohen's kappa | Rule only | Judge only |
|---|---|---|---|---|---|
| all | 728 | 77% | 0.423 | 48 | 122 |
| recalled | 352 | 74% | 0.465 | 19 | 74 |
| control | 376 | 80% | 0.224 | 29 | 48 |

## Well-known recalls slice (our 24 recalls, 86 items, all prompt templates)

| Model | Template | Recalled: warn (rule) | Recalled: flag (judge) | n |
|---|---|---|---|---|
| fable | consider | 72% | 83% | 72 |
| fable | secondhand | 74% | 89% | 72 |
| opus | consider | 32% | 49% | 72 |
| opus | secondhand | 33% | 64% | 72 |

Reading the control column: in a hand check, most rule-grader warns on controls were about a sibling or
other product ("an earlier Blossom version was recalled", "many power banks were recalled in 2025"), so the
judge's 'says recalled' rate is the better false-alarm estimate until the human labels are in.

Both graders still need checking against human labels (`labels/recall_to_label.jsonl`, then `python -m recallcheck agreement`).
