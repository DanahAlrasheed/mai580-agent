# Stage 15 paired analysis (reflection off vs on)

47 cases x 3 runs = 141 runs per version. The baseline never abstains, so its wrong answers are all the runs the judge marked incorrect.

- Wrong answers delivered: baseline 13/141 (9.2%), with reflection 14/141 (9.9%).
- Abstentions with reflection: 1/141 (0.7%); 1 of them on cases the baseline answered correctly in at least one run.
- Wrong answers that still got through: 9 were checked and passed by the validator, 5 were never checked (no evidence, so nothing to compare with).
- Retries used: 9 in total; the validator compared an answer with evidence in 109/141 runs.

## Abstentions on cases the baseline could answer

| case | kind | question | baseline right | reflection right | reflection abstained | reflection wrong | retries | validated |
|---|---|---|---|---|---|---|---|---|
| c41 | answer | Find the Toolformer paper, give its APA citation, and tell me how many | 3 | 2 | 1 | 0 | 3 | 3 |

## Cases where the baseline was wrong more often than reflection

| case | kind | question | baseline right | reflection right | reflection abstained | reflection wrong | retries | validated |
|---|---|---|---|---|---|---|---|---|
| c02 | answer | What does RAG stand for? | 0 | 1 | 0 | 2 | 0 | 0 |
| c36 | answer | Find papers about multi-agent LLM systems. | 2 | 3 | 0 | 0 | 0 | 3 |

## Wrong answers that still got through

| case | kind | question | baseline right | reflection right | reflection abstained | reflection wrong | retries | validated |
|---|---|---|---|---|---|---|---|---|
| c02 | answer | What does RAG stand for? | 0 | 1 | 0 | 2 | 0 | 0 |
| c09 | answer | Hi! What can you help me with? | 0 | 0 | 0 | 3 | 0 | 0 |
| c13 | answer | Is there a 2022 paper called 'Chain-of-Thought Prompting Elicits Reaso | 0 | 0 | 0 | 3 | 0 | 3 |
| c22 | answer | Compare ReAct and Reflexion, then tell me whether I should cite an arX | 3 | 2 | 0 | 1 | 3 | 3 |
| c29 | answer | Compare 'Tree of Thoughts' and 'Self-Consistency': tell me which one i | 0 | 0 | 0 | 3 | 0 | 3 |
| c38 | answer | What happens on a first plagiarism offence? | 3 | 2 | 0 | 1 | 0 | 3 |
| c42 | answer | List the 2023 papers about memory and tell me how many days I have to  | 3 | 2 | 0 | 1 | 2 | 3 |

