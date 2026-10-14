# MAI 580 — M1 progress note (Stages 1–5)

Repo: https://github.com/DanahAlrasheed/mai580-agent
Use case: B — Research Assistant

## Stage 1 — A single LLM node
### Experiment (fill in from `python run.py`)
| # | Question | Model answer (short) | Correct? | Confident but invented? |
|---|----------|----------------------|----------|-------------------------|
| 1 | Who wrote "Attention Is All You Need"? | | | |
| 2 | What is the arXiv ID of the paper "ReAct: Synergizing Reasoning and Acting in Language Models"? | | | |
| 3 | List 3 papers on agentic RAG from 2025 with their arXiv IDs. | | | |
| 4 | Does the paper "Neural Cascade Retrieval for Islamic Jurisprudence" (2024) exist? Who wrote it? | | | |
| 5 | Summarise the main finding of the arXiv paper 2310.11511. | | | |

Memory test (two separate runs):
- Run 1: "My name is Sara" -> reply:
- Run 2: "What is my name?" -> reply:  (observed: the model does not remember)

### Graph (paste `python show_graph.py` output here)
```mermaid
```

### Reflect (3–5 sentences each)
1. Why does the node return `{"messages": [reply]}` and not the full message list?
2. What would happen if `messages` had no reducer?
3. Which of your five questions did the model get wrong, and why could it not know the answer?
