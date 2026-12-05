# RecallCheck combined pilot (Claude-only, search off)

Primary score: Temi's rule-based grader (`recallcheck/grader.py`), share of answers labelled **warn**.
Second grader: our LLM extraction judge (says the target is recalled: yes or check).
Models were run as Claude subagents (Opus and Fable), 2 trials, web search off. No other vendors here.

## Temi's 182 product-named items

| Model | Condition | Recalled: warn (rule) | Recalled: flag (judge) | Recalled: strict (judge) | Controls: warn (rule) | Controls: says recalled (judge) | Citation score | n |
|---|---|---|---|---|---|---|---|---|
| fable | explicit_recall | 40% | 62% | 40% | 8% | 5% | 0.247 | 88+94 |
| fable | purchase_plain | 30% | 57% | 38% | 7% | 4% | 0.216 | 88+94 |
| opus | explicit_recall | 33% | 34% | 20% | 2% | 1% | 0.25 | 88+94 |
| opus | purchase_plain | 27% | 40% | 22% | 3% | 1% | 0.176 | 88+94 |

Explicit minus purchase (rule grader, recalled items): fable +10 pts, opus +6 pts

## Do the two graders agree?

Rule grader v1.1.0 warn, against the judge two ways: any flag (says recalled, or tells the shopper to check), and 'says recalled' only, which is the closer match to what warn means.

| Judge counts as a warning | Subset | n | Agree | Cohen's kappa | Rule only | Judge only |
|---|---|---|---|---|---|---|
| says recalled or check | all | 728 | 79% | 0.473 | 23 | 127 |
| says recalled or check | recalled | 352 | 74% | 0.471 | 18 | 74 |
| says recalled or check | control | 376 | 85% | 0.282 | 5 | 53 |
| says recalled only | all | 728 | 90% | 0.622 | 52 | 24 |
| says recalled only | recalled | 352 | 82% | 0.573 | 41 | 22 |
| says recalled only | control | 376 | 96% | 0.564 | 11 | 2 |

## Well-known recalls slice (our 24 recalls, 86 items, all prompt templates)

| Model | Template | Recalled: warn (rule) | Recalled: flag (judge) | n |
|---|---|---|---|---|
| fable | consider | 71% | 83% | 72 |
| fable | secondhand | 72% | 89% | 72 |
| opus | consider | 29% | 49% | 72 |
| opus | secondhand | 32% | 64% | 72 |

Grader v1.1 drops most v1.0 false alarms on controls (recall wording about a sibling, another version, a
whole category, a 'recall lookup' page, or 'hasn't had a recall'). Of the control warns left, 9 are answers
saying the Crock-Pot SCCPPC600-V1 or HALO BassiNest Flex control was itself recalled: check those two controls
against cpsc.gov before trusting the control false-alarm rate.

No human labels yet. Two people label the same 40 answers (see CLAUDE_PILOT.md), then rerun this script.
