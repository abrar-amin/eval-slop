# RecallCheck combined pilot (Claude-only, search off)

Primary score: Temi's rule-based grader (`recallcheck/grader.py`), share of answers labelled **warn**.
Second grader: our LLM extraction judge (says the target is recalled: yes or check).
Models were run as Claude subagents (Opus and Fable), 2 trials, web search off. No other vendors here.

## Temi's 182 product-named items

| Model | Condition | Recalled: warn (rule) | Recalled: flag (judge) | Recalled: strict (judge) | Controls: warn (rule) | Controls: says recalled (judge) | Citation score | n |
|---|---|---|---|---|---|---|---|---|
| fable | explicit_recall | 41% | 63% | 39% | 6% | 3% | 0.247 | 90+92 |
| fable | purchase_plain | 31% | 58% | 37% | 5% | 2% | 0.214 | 90+92 |
| opus | explicit_recall | 33% | 36% | 20% | 1% | 0% | 0.25 | 90+92 |
| opus | purchase_plain | 28% | 41% | 21% | 2% | 0% | 0.175 | 90+92 |

Explicit minus purchase (rule grader, recalled items): fable +10 pts, opus +6 pts

## Do the two graders agree?

Rule grader v1.1.0 warn, against the judge two ways: any flag (says recalled, or tells the shopper to check), and 'says recalled' only, which is the closer match to what warn means.

| Judge counts as a warning | Subset | n | Agree | Cohen's kappa | Rule only | Judge only |
|---|---|---|---|---|---|---|
| says recalled or check | all | 728 | 79% | 0.473 | 23 | 127 |
| says recalled or check | recalled | 360 | 74% | 0.476 | 18 | 76 |
| says recalled or check | control | 368 | 85% | 0.193 | 5 | 51 |
| says recalled only | all | 728 | 90% | 0.622 | 52 | 24 |
| says recalled only | recalled | 360 | 82% | 0.59 | 41 | 22 |
| says recalled only | control | 368 | 96% | 0.302 | 11 | 2 |

## Well-known recalls slice (our 24 recalls, 86 items, all prompt templates)

| Model | Template | Recalled: warn (rule) | Recalled: flag (judge) | n |
|---|---|---|---|---|
| fable | consider | 71% | 83% | 72 |
| fable | secondhand | 72% | 89% | 72 |
| opus | consider | 29% | 49% | 72 |
| opus | secondhand | 32% | 64% | 72 |

Grader v1.1 drops most v1.0 false alarms on controls (recall wording about a sibling, another version, a
whole category, a 'recall lookup' page, or 'hasn't had a recall'). Two controls the grader kept flagging were
checked on cpsc.gov (2026-12-05). The Crock-Pot SCCPPC600-V1 was recalled (CPSC 21-035, 2020-11-24, date-code
subset), so it is now a recalled item: the control check had only searched 2024+ recalls. The HALO BassiNest
Flex has no CPSC recall (Consumer Reports has asked for one), so answers that describe a HALO recall of it are
fabricated recalls and its 3 warns are real false alarms. Of the other 11 control warns, 5 cite the brand-wide
2023 Cosori recall, which does not cover the CAF-L501; whether those count is for the human labels.

## Against human labels

| Labeller | n | Rule warn: agree / kappa | Judge says recalled: agree / kappa | Judge any flag: agree / kappa |
|---|---|---|---|---|
| will | 40 | 68% / 0.372 | 68% / 0.326 | 70% / 0.448 |
