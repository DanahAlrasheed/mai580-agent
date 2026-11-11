# Stage 6 experiment

## A. Same 4-turn conversation, three ways

Turns: 1. My name is Sara and I am researching agentic RAG. | 2. I prefer very short answers. | 3. What is my name? | 4. What topic am I researching, and how should you answer me?

| Setup | Recalls name (turn 3) | Recalls topic RAG (turn 4) | Mentions short/brief answers (turn 4) |
|---|---|---|---|
| No checkpointer (Stage 5 graph) | no | no | yes |
| Checkpointer, same thread | yes | yes | yes |
| Checkpointer, new thread per turn | no | no | yes |

Answers to turns 3 and 4:

- **No checkpointer (Stage 5 graph)**
  - turn 3: I don't have access to your name. How can I assist you today?
  - turn 4: You are researching a topic but haven't specified which one. Please tell me your topic so I can provide brief and helpful answers.
- **Checkpointer, same thread**
  - turn 3: Sara.
  - turn 4: You are researching agentic RAG, and I should answer you with very short answers.
- **Checkpointer, new thread per turn**
  - turn 3: I don't have access to your name. How can I assist you today?
  - turn 4: You are researching a topic but haven't specified which one. Please provide the topic or question you want help with, and I will answer you briefly and clearly.

## State after three turns (thread exp-3turns)

- `get_state(config).values` has keys ['messages', 'intent']; messages saved: 6; intent: other
- `len(list(get_state_history(config)))` = 12 saved steps (one checkpoint per step, newest first)

## B. Input tokens per turn over 15 turns (trimming keeps the last 10 messages)

| Turn | Question | No trimming | Trimming (10 msgs) |
|---|---|---|---|
| 1 | In one sentence, what is ReAct? | 1807 | 1807 |
| 2 | Who wrote it? | 1108 | 1108 |
| 3 | In what year? | 1159 | 1159 |
| 4 | What is its arXiv ID? | 1216 | 1317 |
| 5 | And Reflexion? One sentence. | 3036 | 1674 |
| 6 | Who wrote that one? | 1702 | 1149 |
| 7 | In one sentence, what is Self-RAG? | 4112 | 2435 |
| 8 | Which of the three is the oldest? | 3943 | 2080 |
| 9 | Which is the newest? | 3093 | 1540 |
| 10 | What was the first paper I asked about? | 3212 | 1787 |
| 11 | Give me the APA citation for Reflexion. | 5158 | 1735 |
| 12 | Is Voyager a real paper from 2023? | 5592 | 2087 |
| 13 | What is Toolformer in one sentence? | 8222 | 1890 |
| 14 | Compare it with ReAct in one sentence. | 4324 | 2865 |
| 15 | Remind me: which papers did we discuss in total? | 4449 | 1388 |
| | **Total** | 52133 | 26021 |

Turns 11-15 only: no trimming 27745 vs trimming 9965 input tokens.

What trimming costs (the model no longer sees old turns):

- Turn 10 (What was the first paper I asked about?)
  - no trimming: The first paper you asked about was "ReAct: Synergizing Reasoning and Acting in Language Models" by S. Yao et al., published in 2022.
  - trimming: The first paper you asked about is "Self-RAG: Learning to Retrieve, Generate, and Critique through Self-Reflection" by Asai, A., published in 2023 with the arXiv ID 2310.11511.
- Turn 15 (Remind me: which papers did we discuss in total?)
  - no trimming: We discussed the following papers in total:

1. ReAct: Synergizing Reasoning and Acting in Language Models (2022) by S. Yao et al.
2. Reflexion: Language Agents with Verbal Reinforcement Learning (2023) by N. Shinn et al.
3. Self-RAG: Learning to Retrieve, Generate, and Critique through Self-Reflection (2023) by A. Asai et al.
4. Voyager: An Open-Ended Embodied Agent with Large Language Models (2023).
5. Toolformer: Language Models Can Teach Themselves to Use Tools (2023) by T. Schick et al.
  - trimming: We discussed two papers in total:

1. "Toolformer: Language Models Can Teach Themselves to Use Tools" by Schick, T. (2023)
2. "ReAct: Synergizing Reasoning and Acting in Language Models" by Yao, S. (2022)