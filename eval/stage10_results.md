# Stage 10 experiment: four architectures on the same requests

30 requests (`eval/requests10.jsonl`): 10 per class. Classes are defined by what the request needs: **simple** = general knowledge, no lookup; **predictable** = one lookup (a catalogue record or one university rule); **complex** = several parts or dependent steps. Versions: **direct** (one model call), **workflow** (Stage 8/4 fixed pipeline, no loop), **agent** (plain ReAct loop, all tools), **hybrid** (complexity router: simple -> direct, predictable -> workflow, complex -> Stage 9 planner), and an extra **hybrid_agent** (same router, but complex -> the plain ReAct loop, because Stage 9 showed the planner losing to the loop). A request counts as successful when every expected keyword group appears in the final answer (a rough check; answers are in `eval/stage10_answers.md`). Tokens, model calls and tool calls include the router, planner and nested runs. Cost = input tokens x $0.4/1M + output tokens x $1.6/1M (assumed gpt-4.1-mini list price).

## Overall

| Version | Success | Avg tokens | Avg cost (USD) | Avg seconds | Max seconds | Avg model calls | Avg tool calls |
|---|---|---|---|---|---|---|---|
| direct | 13/30 | 92 | 0.00010 | 1.2 | 2.3 | 1.0 | 0.0 |
| workflow | 25/30 | 982 | 0.00051 | 2.9 | 5.5 | 2.4 | 0.6 |
| agent | 30/30 | 1975 | 0.00094 | 3.2 | 6.9 | 2.3 | 1.7 |
| hybrid | 26/30 | 2529 | 0.00132 | 6.1 | 25.2 | 4.8 | 1.1 |
| hybrid_agent | 29/30 | 1941 | 0.00092 | 3.9 | 9.3 | 3.4 | 1.4 |

## By class (success / avg tokens / avg seconds)

| Version | simple | predictable | complex |
|---|---|---|---|
| direct | 9/10 / 51 / 1.0s | 2/10 / 72 / 1.0s | 2/10 / 154 / 1.4s |
| workflow | 9/10 / 654 / 2.1s | 10/10 / 951 / 2.8s | 6/10 / 1342 / 3.8s |
| agent | 10/10 / 936 / 1.9s | 10/10 / 1462 / 2.6s | 10/10 / 3526 / 5.1s |
| hybrid | 9/10 / 322 / 1.9s | 10/10 / 1223 / 4.0s | 7/10 / 6042 / 12.4s |
| hybrid_agent | 9/10 / 322 / 1.8s | 10/10 / 1226 / 3.5s | 10/10 / 4274 / 6.4s |

## Router: intended class vs chosen class (hybrid)

| Intended \ chosen | simple | predictable | complex |
|---|---|---|---|
| simple | 10 | 0 | 0 |
| predictable | 0 | 10 | 0 |
| complex | 0 | 1 | 9 |

Router accuracy: 29/30.

## Misroutes (hybrid)

| Request | Intended | Chosen | Hybrid ok | Best single version for it |
|---|---|---|---|---|
| I want a leave of absence and I also want to change supervisor. Tell m | complex | predictable | True | workflow, agent |

## Failures per version

- **direct** (17): [simple] Hi! What can you help me with?; [predictable] Is there a 2022 paper called 'Chain-of-Thought Promptin; [predictable] Give me the APA citation for arXiv paper 2210.03629.; [predictable] Which paper in the catalogue was published in 2018?; [predictable] What is the last week to withdraw from a course without; [predictable] How long must I keep my research data?; [predictable] What similarity index must my thesis stay below?; [predictable] How many free interlibrary loan requests do I get per s; [predictable] Which citation style does the university require?; [complex] Find a paper about reflection in agents, give me its AP; [complex] Find papers about retrieval, tell me the arXiv ID of Se; [complex] I want to publish a paper from my thesis. Who is the co; [complex] Make me a reading list: find two papers about tool use ; [complex] List the papers from 2020, say what topic each one cove; [complex] I want a leave of absence and I also want to change sup; [complex] Compare 'Tree of Thoughts' and 'Self-Consistency': tell; [complex] Check that 'Voyager' (2023) and 'AutoGen' (2023) are re
- **workflow** (5): [simple] Hi! What can you help me with?; [complex] Find a paper about reflection in agents, give me its AP; [complex] Find papers about retrieval, tell me the arXiv ID of Se; [complex] Compare 'Tree of Thoughts' and 'Self-Consistency': tell; [complex] Check that 'Voyager' (2023) and 'AutoGen' (2023) are re
- **agent** (0): none
- **hybrid** (4): [simple] Hi! What can you help me with?; [complex] Find a paper about reflection in agents, give me its AP; [complex] Find papers about retrieval, tell me the arXiv ID of Se; [complex] Check that 'Voyager' (2023) and 'AutoGen' (2023) are re
- **hybrid_agent** (1): [simple] Hi! What can you help me with?