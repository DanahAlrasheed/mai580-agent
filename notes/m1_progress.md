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

### Reflect

**1. Why does the node return `{"messages": [reply]}` and not the full message list?**
In LangGraph a node returns an update to the state, not the whole state. The `messages` field uses the `add_messages` reducer, which appends whatever the node returns to the existing history. So the node only has to return the one new message (the model's reply), and the reducer builds the full list. Returning the whole list would be redundant, and in later stages, when several nodes write to the same state, it could also overwrite their updates.

**2. What would happen if `messages` had no reducer?**
Without a reducer, every field is simply overwritten by the value a node returns. After `call_model` ran, `messages` would contain only the model's reply, and the user's question would be gone from the state. The test `len(out["messages"]) == 2` would fail (it would be 1), and in later stages the agent would lose the conversation history it needs to reason over. The reducer is what turns the list into a growing history.

**3. Which of your five questions did the model get wrong, and why could it not know the answer?**
It failed on question 3 (three agentic-RAG papers from 2025) and question 5 (summary of arXiv 2310.11511). For question 3 it said its knowledge stops in June 2024, so anything newer is simply outside its training data. For question 5 it returned an empty template (`[specific topic]...`) because it has no way to open or read the paper itself and cannot look it up. It answered questions 1 and 2 from training data (the Transformer authors and the ReAct ID 2210.03629 are correct), and it correctly said it could not find the fake paper in question 4, so it did not invent anything. The fix for these gaps is tools that search arXiv and Semantic Scholar in real time (Stage 4) and retrieval over paper content (Stage 8). The model also had no memory: it forgot my name on the very next call, which Stages 6 and 7 address.
