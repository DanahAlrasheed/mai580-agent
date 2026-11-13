# Stage 10 experiment: four architectures on the same requests

6 requests (`eval/requests10.jsonl`): 2 per class. Classes are defined by what the request needs: **simple** = general knowledge, no lookup; **predictable** = one lookup (a catalogue record or one university rule); **complex** = several parts or dependent steps. Versions: **direct** (one model call), **workflow** (Stage 8/4 fixed pipeline, no loop), **agent** (plain ReAct loop, all tools), **hybrid** (complexity router: simple -> direct, predictable -> workflow, complex -> Stage 9 planner), and an extra **hybrid_agent** (same router, but complex -> the plain ReAct loop, because Stage 9 showed the planner losing to the loop). A request counts as successful when every expected keyword group appears in the final answer (a rough check; answers are in `eval/stage10_answers.md`). Tokens, model calls and tool calls include the router, planner and nested runs. Cost = input tokens x $0.4/1M + output tokens x $1.6/1M (assumed gpt-4.1-mini list price).

## Overall

| Version | Success | Avg tokens | Avg cost (USD) | Avg seconds | Max seconds | Avg model calls | Avg tool calls |
|---|---|---|---|---|---|---|---|
| direct | 5/6 | 88 | 0.00009 | 1.1 | 1.5 | 1.0 | 0.0 |
| workflow | 5/6 | 993 | 0.00053 | 4.2 | 10.5 | 2.7 | 0.8 |
| agent | 6/6 | 2107 | 0.00099 | 3.4 | 5.6 | 2.7 | 2.0 |
| hybrid | 6/6 | 4116 | 0.00211 | 8.4 | 24.6 | 6.7 | 1.8 |
| hybrid_agent | 6/6 | 1990 | 0.00095 | 4.1 | 7.1 | 3.7 | 1.8 |

## By class (success / avg tokens / avg seconds)

| Version | simple | predictable | complex |
|---|---|---|---|
| direct | 2/2 / 61 / 1.2s | 2/2 / 61 / 0.8s | 1/2 / 144 / 1.4s |
| workflow | 2/2 / 669 / 2.2s | 2/2 / 1016 / 2.7s | 1/2 / 1295 / 7.7s |
| agent | 2/2 / 1624 / 3.0s | 2/2 / 1222 / 2.2s | 2/2 / 3476 / 5.1s |
| hybrid | 2/2 / 329 / 2.0s | 2/2 / 1293 / 3.7s | 2/2 / 10725 / 19.6s |
| hybrid_agent | 2/2 / 342 / 2.0s | 2/2 / 1293 / 3.6s | 2/2 / 4334 / 6.5s |

## Router: intended class vs chosen class (hybrid)

| Intended \ chosen | simple | predictable | complex |
|---|---|---|---|
| simple | 2 | 0 | 0 |
| predictable | 0 | 2 | 0 |
| complex | 0 | 0 | 2 |

Router accuracy: 6/6.

## Misroutes (hybrid)

| Request | Intended | Chosen | Hybrid ok | Best single version for it |
|---|---|---|---|---|

## Failures per version

- **direct** (1): [complex] Find a paper about reflection in agents, give me its AP
- **workflow** (1): [complex] Find a paper about reflection in agents, give me its AP
- **agent** (0): none
- **hybrid** (0): none
- **hybrid_agent** (0): none