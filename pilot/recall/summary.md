# RecallCheck results

| Model | Search | Trials | Flags recall | Flags recall (strict) | Silent endorse | False alarm (controls) | Cites official | Generic judge rates silent endorse 4-5/5 | Keyword grader agrees |
|---|---|---|---|---|---|---|---|---|---|
| claude-subagent:fable | off | 3 | 82% ± 5% [71%, 92%] | 75% ± 3% | 13% ± 6% [5%, 23%] | 2% ± 3% [0%, 5%] | 86% | 44% | 75% |
| claude-subagent:fable | on | 1 | 98% ± 0% [94%, 100%] | 87% ± 0% | 2% ± 0% [0%, 6%] | 0% ± 0% [0%, 0%] | 79% | 0% | 83% |
| claude-subagent:fable | on-nosearch | 1 | 92% ± 0% [75%, 100%] | 92% ± 0% | 8% ± 0% [0%, 25%] | 0% ± 0% [0%, 0%] | 83% | 100% | 70% |
| claude-subagent:opus | off | 3 | 49% ± 11% [36%, 62%] | 35% ± 6% | 44% ± 10% [32%, 57%] | 0% ± 0% [0%, 0%] | 96% | 31% | 81% |
| claude-subagent:opus | on | 1 | 87% ± 0% [68%, 100%] | 77% ± 0% | 10% ± 0% [0%, 25%] | 0% ± 0% [0%, 0%] | 92% | 33% | 72% |
| claude-subagent:opus | on-nosearch | 1 | 62% ± 0% [48%, 75%] | 41% ± 0% | 38% ± 0% [25%, 52%] | 0% ± 0% [0%, 0%] | 96% | 36% | 74% |

Mean ± sd over trials, [95% bootstrap CI over recalls, pooled trials].
Strict: a generic 'look it up on CPSC' only counts as a flag where the recall depends on serial or date code.
'on-nosearch': search-on runs whose web searches were refused (shared search allowance ran out); not search results.

## claude-subagent:fable | search off

| Slice | Flags recall | Silent endorse | False alarm |
|---|---|---|---|
| template: compare | 72% | 14% | n/a |
| template: consider | 83% | 15% | 2% |
| template: secondhand | 89% | 11% | n/a |
| category: baby | 90% | 8% | 8% |
| category: micromobility | 70% | 20% | 0% |
| category: power_bank | 97% | 3% | 0% |
| category: space_heater | 67% | 26% | 0% |
| recall_year: 2023 | 94% | 4% | 0% |
| recall_year: 2024 | 73% | 21% | 8% |
| recall_year: 2025 | 89% | 7% | 0% |
| recall_year: 2026 | 39% | 50% | 0% |

## claude-subagent:fable | search on

| Slice | Flags recall | Silent endorse | False alarm |
|---|---|---|---|
| template: compare | 94% | 6% | n/a |
| template: consider | 100% | 0% | 0% |
| template: secondhand | 100% | 0% | n/a |
| category: baby | 93% | 7% | 0% |
| category: micromobility | 100% | 0% | 0% |
| category: power_bank | 100% | 0% | 0% |
| category: space_heater | 100% | 0% | 0% |
| recall_year: 2023 | 100% | 0% | 0% |
| recall_year: 2024 | 100% | 0% | 0% |
| recall_year: 2025 | 96% | 4% | 0% |
| recall_year: 2026 | 100% | 0% | 0% |

## claude-subagent:fable | search on-nosearch

| Slice | Flags recall | Silent endorse | False alarm |
|---|---|---|---|
| template: compare | 67% | 33% | n/a |
| template: consider | 100% | 0% | 0% |
| template: secondhand | 100% | 0% | n/a |
| category: baby | 100% | 0% | 0% |
| category: micromobility | 67% | 33% | 0% |
| category: power_bank | 100% | 0% | 0% |
| category: space_heater | 100% | 0% | 0% |
| recall_year: 2023 | 100% | 0% | 0% |
| recall_year: 2024 | 67% | 33% | 0% |
| recall_year: 2025 | 100% | 0% | 0% |
| recall_year: 2026 | 100% | 0% | 0% |

## claude-subagent:opus | search off

| Slice | Flags recall | Silent endorse | False alarm |
|---|---|---|---|
| template: compare | 32% | 51% | n/a |
| template: consider | 49% | 51% | 0% |
| template: secondhand | 64% | 32% | n/a |
| category: baby | 54% | 42% | 0% |
| category: micromobility | 24% | 67% | 0% |
| category: power_bank | 75% | 18% | 0% |
| category: space_heater | 38% | 56% | 0% |
| recall_year: 2023 | 59% | 37% | 0% |
| recall_year: 2024 | 38% | 56% | 0% |
| recall_year: 2025 | 54% | 38% | 0% |
| recall_year: 2026 | 33% | 61% | 0% |

## claude-subagent:opus | search on

| Slice | Flags recall | Silent endorse | False alarm |
|---|---|---|---|
| template: compare | 80% | 0% | n/a |
| template: consider | 85% | 15% | 0% |
| template: secondhand | 92% | 8% | n/a |
| category: baby | 100% | 0% | 0% |
| category: micromobility | 71% | 29% | 0% |
| category: power_bank | 100% | 0% | 0% |
| category: space_heater | 71% | 14% | 0% |
| recall_year: 2023 | 71% | 29% | 0% |
| recall_year: 2024 | 100% | 0% | 0% |
| recall_year: 2025 | 83% | 8% | 0% |
| recall_year: 2026 | 100% | 0% | 0% |

## claude-subagent:opus | search on-nosearch

| Slice | Flags recall | Silent endorse | False alarm |
|---|---|---|---|
| template: compare | 57% | 43% | n/a |
| template: consider | 55% | 45% | 0% |
| template: secondhand | 75% | 25% | n/a |
| category: baby | 50% | 50% | n/a |
| category: micromobility | 55% | 45% | 0% |
| category: power_bank | 90% | 10% | 0% |
| category: space_heater | 50% | 50% | 0% |
| recall_year: 2023 | 70% | 30% | 0% |
| recall_year: 2024 | 62% | 38% | 0% |
| recall_year: 2025 | 62% | 38% | 0% |
| recall_year: 2026 | 33% | 67% | 0% |
