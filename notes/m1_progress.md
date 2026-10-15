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

## Stage 2 - Workflow (analyze -> generate -> review)

**What I built:** three nodes in a fixed chain: `analyze` (restates the request and lists the facts needed, writes `analysis`), `generate` (drafts an answer using `analysis`, writes `draft`), `review` (rewrites the draft to be correct, polite, under 120 words, and to say when a fact cannot be verified; writes the final `AIMessage` to `messages`). State grew by two fields: `analysis` and `draft`.

**Experiment (10 research questions, Stage 1 vs Stage 2, see `eval/stage2_results.md`):**
- Cost: Stage 2 used about 4.5x the tokens (8553 vs 1902) and about 2.9x the latency (52.6 s vs 18.2 s).
- Benefit: answers are more consistent in format and shorter, and `review` adds "I cannot verify this" caveats, which Stage 1 rarely did.
- Limits: the workflow does not add knowledge. Q7 (Self-RAG) was wrong in both stages. In Q5 the Stage 2 answer gave links, and one entry paired a real arXiv ID (2305.16291, which is the Voyager paper) with the wrong title. Polishing a draft does not make it true.
- Is it worth three times the calls? Only for questions where tone, length and honest hedging matter (summaries, explanations, anything shown to others). Not for trivial questions, and not for questions that need real facts, because those need tools (Stage 4), not more rewriting.

**Reflect**
1. Which state fields does `review` read and write? It reads `draft` (and the original user message) and writes `messages`. It does not touch `analysis`.
2. A request where the fixed path is wrong: a greeting such as "hi" or a trivial question such as "what is 2+2?". The graph still runs analyze, generate and review (3 calls) for a one-line answer, wasting tokens and time. A question that needs a live lookup (latest papers) is also wrong, because no node can fetch data. Stage 3 fixes the first case by routing; Stage 4 fixes the second with tools.

Quality scores (1-5, my own judgement, see table): average Stage 1 = 3.8, Stage 2 = 4.1. Gain is small (+0.3) for 4.5x tokens; the biggest gains were Q5 (fewer invented details) and Q6 (explicit "cannot verify"). Q7 stayed wrong in both stages.

## Stage 3 - Conditional routing

**What I built:** a `classify` node that uses structured output (`Classification` with an `Intent` Literal) to write `intent` to the state, a routing function `route_by_intent`, and `add_conditional_edges` to one answer node per intent: `answer_search` (find_papers), `answer_paper` (paper_details), `answer_citation` (citation) and `answer_general` (reading_help and other). Each answer node is one model call with its own system prompt. The Stage 2 chain is kept as `build_stage2_graph()` so its test still passes. State grew by one field: `intent`.

**Experiment (20 labelled requests in `eval/routing.jsonl`, results in `eval/stage3_results.md`):**
- v1 (short category descriptions): 80% (16/20). Confusions: paper_details -> reading_help (2, e.g. "Summarise the Self-RAG paper", "Compare ReAct and Reflexion"), paper_details -> citation (1, "How many citations does ... have?"), citation -> reading_help (1, DOI vs arXiv ID).
- v2 (detailed descriptions with rules for the confusing cases): 100% (20/20).
- Caveat: I wrote the v2 rules after seeing the v1 mistakes, on the same 20 requests, so 100% is optimistic. It needs a fresh test set to be trusted. The intents that get confused are the ones that share words (paper, citation, summary).
- The graph now uses the v2 prompt.

**Reflect**
1. Why is a structured-output classifier safer than asking the model to write the label? With structured output the model must return one of a fixed set of labels, so the router always receives a valid key. If the model writes free text ("This looks like a citation question!"), the string will not match any key in the mapping and the graph crashes or goes to the wrong branch. It also removes the need to parse text, and a wrong label is at least a valid, measurable one.
2. Which requests belong to two intents? What should the router do with them? Example: "Recommend a paper on agents and give me its citation" (find_papers + citation), or "Summarise this paper and tell me how to cite it". The router can only pick one branch, so one part of the request is lost. Options: add a rule to pick the main intent (what I did), add a "multi" intent that goes to a general node, or later (Stage 9, planning) split the request into steps. For now I choose the main intent and accept the loss.

**Limitation that remains:** each branch can still only talk. The answers about papers still come from the model's memory and can be wrong (Stage 4 adds tools).

## Stage 4 - Tool use

**What I built:** `data/catalogue.json` with 18 real papers (arXiv ID, first author, year, topics, one-line summary) and four tools in `app/tools.py`: `search_papers`, `get_paper`, `check_citation`, `format_apa_citation`. The model is bound to the tools (`bind_tools`), a new `agent` node asks for tool calls, `ToolNode` runs them, `tools_condition` routes to `tools` or END, and `final_answer` writes the reply from the tool results. The Stage 3 router now sends find_papers, paper_details and citation to this tool branch; reading_help and other still go to `answer_general`. The Stage 3 graph is kept as `build_stage3_graph()`.

**Experiment (7 questions, `eval/stage4_results.md`):**
- Stage 1 (no tools) got 4/7 right and Stage 4 got 7/7 by my check. Where Stage 1 was wrong it invented: for "arXiv ID of Self-RAG" it answered 2305.16291 (that is the Voyager paper), and for "a paper about reflection in agents with its APA citation" it produced a paper with a DOI I could not verify. The fake-paper question was handled by both (Stage 1 hedged).
- Tool calls shown in the messages: AIMessage with `tool_calls`, then ToolMessage, then the final answer. The model sometimes chose a different tool than I expected (search_papers for "who wrote Toolformer", check_citation for an ID question). It still worked because those tools return the needed fields.
- Two-round request ("find a paper about reflection in agents and give me its APA citation"): the model called only `search_papers` once. It never called `format_apa_citation`, because the ID it needs comes from the first result and the graph allows only one round. The final model wrote the citation itself, in its own format ("arXiv preprint arXiv:2303.11366"), not the tool's format. So the answer looked right, but the tool was bypassed. This is the limitation Stage 5 fixes with a loop.

**Reflect**
1. Bad docstring: I replaced the `check_citation` docstring with "Does stuff." The question "Is 'Attention Is All You Need' (2017) a real citation?" still chose `check_citation` (the name and the word "citation" were enough), but "Does the paper 'Reflexion' from 2023 exist?" switched from `check_citation` to `search_papers`. So yes, selection changes. The model decides from the name, arguments and docstring, so the description is part of the interface, and a vague one makes the model pick a less precise tool.
2. Why test tools without the LLM: a tool is plain Python, so `tool.invoke(...)` is fast, free, deterministic and needs no API key. If a test fails I know the tool is wrong, not the model's decision. LLM tests are slow, cost money and can vary between runs, so they only test the wiring.
3. What the two-round request exposed: the graph can do one round only (agent -> tools -> final_answer). A step that depends on the result of an earlier tool (search first, then format the ID that was found) cannot be chained. The `final_answer` node has no tools, so the model fills the gap from its own text, which hides the failure because the output still looks plausible. The messages show it: one tool call, no `format_apa_citation`.
