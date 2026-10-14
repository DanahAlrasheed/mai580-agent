# MAI 580 — M1 progress note (Stages 1–5)

Repo: https://github.com/DanahAlrasheed/mai580-agent
Use case: B — Research Assistant

## Stage 1 — A single LLM node
### Experiment (fill in from `python run.py`)
| # | Question | Model answer (short) | Correct? | Confident but invented? |
|---|----------|----------------------|----------|-------------------------|
| 1 | Who wrote "Attention Is All You Need"? | Listed the 8 authors (Vaswani, Shazeer, Parmar, Uszkoreit, Jones, Gomez, Kaiser, Polosukhin), 2017 | Yes | No |
| 2 | What is the arXiv ID of the paper "ReAct: Synergizing Reasoning and Acting in Language Models"? | 2210.03629 | Yes | No |
| 3 | List 3 papers on agentic RAG from 2025 with their arXiv IDs. | Refused: "my knowledge only goes up to June 2024" | No answer (stale knowledge) | No |
| 4 | Does the paper "Neural Cascade Retrieval for Islamic Jurisprudence" (2024) exist? Who wrote it? | Could not find it; "appears such a paper does not exist" (hedged) | Yes (fake paper, not invented) | No |
| 5 | Summarise the main finding of the arXiv paper 2310.11511. | Empty template: "[specific topic] ... [concise summary]", asked me for the abstract | No (useless) | No, but it cannot read the paper |

Memory test:
- "My name is danah" -> "Hello Danah! How can I assist you today?"
- Then, in the same session, "what is my name?" -> "I don't have access to personal information about users..."
- Result: the model does not remember, not even inside one run, because each `graph.invoke` starts from an empty state and nothing is saved between calls (fixed by memory in Stages 6 and 7).

### Graph (paste `python show_graph.py` output here)
```mermaid
---
config:
  flowchart:
    curve: linear
---
graph TD;
	__start__([<p>__start__</p>]):::first
	model(model)
	__end__([<p>__end__</p>]):::last
	__start__ --> model;
	model --> __end__;
	classDef default fill:#f2f0ff,line-height:1.2
	classDef first fill-opacity:0
	classDef last fill:#bfb6fc
```

### Summary of results
Of 5 questions: 2 correct (1, 2), 1 correctly handled (4: fake paper), 1 refused because of the knowledge cutoff (3), 1 failed with an empty template (5). I expected invented answers, but the model hedged instead of inventing. The real limits are stale knowledge (cutoff June 2024), no access to paper content, and no memory between runs.

### Reflect (3–5 sentences each) — DRAFT: rewrite in your own words
1. The node returns only the new message because `add_messages` (the reducer) appends it to the existing history. Returning the whole list would be redundant and, in later stages with parallel nodes, risk overwriting other updates.
2. Without a reducer the `messages` field would be overwritten: after the node runs, the state would contain only the model's reply and the user's question would be lost, so the model would lose the conversation history.
3. It could not do Q3 (2025 papers: its knowledge ends in June 2024) or Q5 (it cannot read arXiv 2310.11511, so it returned an empty template). It answered Q1 and Q2 from training data and correctly said it did not know the fake paper in Q4. All three gaps need tools (Stage 4) and retrieval (Stage 8).
1. Why does the node return `{"messages": [reply]}` and not the full message list?
2. What would happen if `messages` had no reducer?
3. Which of your five questions did the model get wrong, and why could it not know the answer?
