# MAI 580 - Milestone 2 progress note (Stages 6-10)

Danah Al-Rasheed - Use case B: Research Assistant - repo `DanahAlrasheed/mai580-agent`

## Stage 6 - Short-term memory (checkpointers and threads)

**What I built:** the same Stage 5 ReAct graph, now compiled with a checkpointer: `build_graph(checkpointer=None)` uses `InMemorySaver()` by default, and `run.py` uses `SqliteSaver("memory.db")` so the conversation survives a restart. Every call passes `config={"configurable": {"thread_id": ...}}`; `run.py` creates a new thread with `/new` and shows the saved state with `/state`. To keep the context small, `recent_messages(state)` in `app/nodes.py` applies `trim_messages` (last `MAX_HISTORY = 20` messages, starting on a human message, system prompt kept) before every model call. `run_with_budget` now also takes the config. The earlier graphs are kept as `build_stage1_graph` ... `build_stage5_graph`, so the old tests still pass without a thread_id. Tests: `tests/test_stage06.py` (same thread remembers, new thread forgets, history is saved, SQLite survives a new process, trimming keeps recent messages). Total: 20 tests pass.

**Experiment (`eval/stage6_results.md`):**
| Setup | Recalls name (turn 3) | Recalls topic (turn 4) |
|---|---|---|
| No checkpointer (Stage 5 graph) | no | no |
| Checkpointer, same thread | yes | yes |
| Checkpointer, new thread per turn | no | no |

- Same thread: "Sara." and "agentic RAG, short answers". Without a checkpointer or with a new thread per turn the agent said it did not know my name. The only thing that gives memory is the same `thread_id`.
- After three turns the checkpoint holds `messages` (6) and `intent`, and `get_state_history` returned 12 saved steps (one checkpoint after each step, not only each turn).
- Restart proof: `python restart_demo.py tell` (told it name and topic, 4 saved steps) and then, in a new process, `python restart_demo.py ask` answered "Your name is Sara, and you study agentic RAG." (8 saved steps). So the memory is in `memory.db`, not in the Python process.
- Trimming over 15 turns: input tokens 52,133 without trimming and 26,021 with a 10-message window (about half). The cost: the model forgets what is outside the window. At turn 10 ("What was the first paper I asked about?") the untrimmed run correctly said ReAct, and the trimmed run answered Self-RAG, which is wrong, because the first question was no longer in its context. So trimming saves tokens but can give a confident wrong answer about old turns.

**Reflect**
1. What does a checkpoint contain? A snapshot of the graph state (here `messages` and `intent`) after a step, plus metadata: the thread id, a checkpoint id, which node runs next, and the step number. `get_state` returns the latest one and `get_state_history` returns all of them, newest first, so a run can be inspected or resumed from any step (time travel).
2. Why is a thread the wrong place for a student's completed courses? A thread is one conversation. The checkpoint belongs to that `thread_id`, so a new thread starts empty (my experiment: "new thread per turn" forgot the name). Completed courses are a fact about the student that must be available in every future conversation, so it needs a store keyed by the user, not by the thread. This is what Stage 7 (long-term memory with a Store) is for. A thread is also trimmed and can grow large, so a fact could fall out of the window.

**Limitation that remains:** memory is per conversation only, and the trimmed window forgets older turns. Stage 7 adds long-term memory per user.

## Stage 7 - Long-term memory (store, context, profile)

**What I built:** a user profile that lives in a store, not in a thread. `Context(user_id)` in `app/state.py` is set by the app (`run.py` asks for the user id at start-up) and passed as `context=Context(user_id=...)` at invoke time. `Profile` (programme, completed, preferences) is saved in an `InMemoryStore` under the namespace `("students", user_id)`. Two new nodes use `runtime.store` and `runtime.context`: `load_profile` reads the profile at the start of a run and puts it in `state["profile"]`, and `remember` asks the model (structured output) to update the profile from the last messages and saves it at the end. The agent and the answer nodes add the profile to their system prompt. The graph is now START -> load_profile -> classify -> (agent <-> tools | answer_general) -> remember -> END. `run.py` has `/profile` and `/forget` (`store.delete`, then a new thread). Stage 6 stays available as `build_stage6_graph()`. Tests: `tests/test_stage07.py` (profile survives a new thread, users are separated, a correction replaces the old fact, forget deletes the profile, and one test without the LLM that checks `load_profile` reads only the user's namespace). Total: 25 tests pass.

**Experiment (`eval/stage7_results.md`):**
- New thread, same user: A told the agent "MAI programme, SE 301 and CS 220, short answers" in thread 1. In a new thread the agent answered "You have completed SE 301 and CS 220, your programme is MAI, and I should answer very shortly." The Stage 6 graph in a new thread answered "I don't have access to your personal data".
- Two users: B (never spoke) got no facts of A. After B stored "Software Engineering, MAI 501", A's answer still showed only A's facts and B's showed only B's. I checked the stored profiles as well as the answers; no fact leaked in either direction.
- Correction: "I did not complete CS 220. I completed CS 230" changed `completed` from [SE 301, CS 220] to [SE 301, CS 230]: the old fact was removed, the new one stored and the unrelated fact kept.
- A fact about another person: after "My friend Omar completed CS 101. Which paper introduced ReAct?" the profile did not change (I told the extractor to ignore facts about other people; this is one test run, not a guarantee).
- `/forget`: after `store.delete` a new thread no longer knew the courses. Side effect: `remember` runs every turn, so the next turn wrote an empty profile (`programme: None, completed: [], preferences: []`) instead of leaving no item at all.
- Cost: one more model call per turn (`remember`).

**Reflect**
1. Which facts belong in the checkpointer and which in the store? The checkpointer holds the state of one conversation: the messages, the intent, the tool calls and results of this thread. That is what the agent needs to follow the current dialogue, and it can be trimmed or thrown away with the thread. The store holds stable facts about the user that must be there in every future thread: programme, completed courses, preferences. A fact goes to the store when it is true about the user beyond this conversation, and stays in the checkpointer when it only matters for the current exchange (for example "the second paper" in this chat).
2. What is the risk of writing to memory on every turn? A wrong or one-off statement becomes a permanent "fact" (the model may extract something the student only joked about or said about someone else), and later answers trust it. It also adds a model call per turn (cost and delay), and the extractor can overwrite or drop good facts when it rewrites the profile. In my run, after `/forget` the next turn wrote an empty profile. A safer design writes only when the extractor finds a change, keeps the old value for review, and lets the user see and delete what is stored.
3. Why must `user_id` come from the context and not from the conversation? If the user id were part of the chat text, the user (or text injected in a paper abstract or a tool result) could write "my id is s999" and make the agent read or overwrite another student's profile. The context is set by the application after login, so the model cannot choose or change whose memory is read; it only sees the profile that `load_profile` loaded. This is the access boundary between users.

**Limitation that remains:** the store is `InMemoryStore`, so profiles are lost when the program stops (only the checkpointed threads survive in `memory.db`); the agent knows the user but not the rules, so policy answers are still not grounded (Stage 8 adds retrieval).

## Stage 8 - Retrieval (RAG)

**What I built:** a corpus of 14 Markdown policy files in `data/policies/` (withdrawal, thesis, plagiarism, AI use, citation style, IRB, data, authorship, library, funding, supervisor, leave, grade appeals, extensions). They are sample regulations I wrote for this project, modelled on typical graduate rules; they are not official rules of the university (`data/README_policies.txt`). `app/rag.py` cuts them into overlapping chunks that keep their file name as `source`, embeds them (`text-embedding-3-small`) in an `InMemoryVectorStore`, and exposes `retrieve_docs` and the tool `search_policies`. The graph got a new intent `policy` (new classifier prompt, because the old one called "which citation style is required" a citation question) and two ways to use retrieval, selected by `build_graph(policy_route=...)`: **workflow RAG** (`policy -> retrieve -> grounded_answer`: always retrieve, then answer only from the passages with `[file.md]` citations) and **agentic RAG** (`policy -> agent`, which may call `search_policies` itself). `search_policies` is added to the agent's tools in every mode except `none`, which is the no-RAG baseline. New state field `retrieved_docs`. Tests: `tests/test_stage08.py`. Total: 32 tests pass.

**Experiment (`eval/stage8_results.md`)**: 15 labelled policy questions (known source file and fact) + 3 whose answer is not in the corpus.
| | No RAG | Workflow RAG | Agentic RAG |
|---|---|---|---|
| Correct fact in answer | 4/15 | 15/15 | 15/15 |
| Right source retrieved | 0/15 | 15/15 | 15/15 |
| Citation `[file.md]` correct | 0/15 | 15/15 | 10/15 |
| Grounded (judged by the model) | 0/15 | 15/15 | 15/15 |
| Says "I do not know" (3 unanswerable) | 0/3 | 3/3 | 3/3 |
| Called the search tool | 0 | 0 (always retrieves) | 15/15 (and 3/3 on the unanswerable ones) |
| Tokens per question | 654 | 1,131 | 2,588 |
- Without retrieval, 4 of 15 facts were right and those are the ones a model can guess (APA, disclose AI use, supervisor is corresponding author, zero for plagiarism). It never said "I do not know" for the 3 unanswerable questions.
- Both RAG versions got every fact, every source and every groundedness check right. The difference is cost and citations: agentic RAG used 2.3x the tokens of workflow RAG (2,588 vs 1,131 per question; the agent loop plus the classifier and `remember`), and 5 of its 15 answers did not cite the right source in my `[file.md]` format (workflow: 0 misses). I did not open those 5 answers to see how they cited, so I do not know whether the source was missing or written differently.
- Honest limits: groundedness was judged by the same model (gpt-4.1-mini), not by a person; only 3 unanswerable questions; the corpus is small and I wrote both the documents and the questions, so a hit rate of 15/15 is an easy test.
- Chunk size (retrieval only, top 4): 400/75 gives 36 chunks, 800/150 gives 22 and 1600/300 gives 14. The hit rate and "fact text in the top 4" were 15/15 for all three sizes, so on this corpus chunk size did not change the hit rate. It changed the variety of the top 4: 2.7 different files with 400, 3.6 with 800, 4.0 with 1600. Small chunks let several pieces of the same file fill the top 4.

**Reflect**
1. When is workflow RAG better than agentic RAG? When the question type is known (here the router already finds `policy`): workflow RAG is predictable and cheaper (1,131 vs 2,588 tokens per question), always shows sources, and in my run cited correctly 15/15 vs 10/15. Agentic RAG is better when the agent must decide whether retrieval is needed or must search more than once (for example a question about a paper and a rule at the same time), because it can pick tools and refine its query. On this test it gave no accuracy gain, only flexibility, at more than twice the cost.
2. How did chunk size change the hit rate? It did not: 15/15 at 400, 800 and 1600 characters, because every policy file is short (about 650 characters on average) so even the biggest chunk is about one file. What changed was the diversity of the results: with 400-character chunks the top 4 held 2.7 different files on average against 4.0 with 1600, so a question that needs two documents could lose one of them. Bigger chunks put more unrelated text in the prompt. My test is too easy to separate the sizes; longer documents would be needed.
3. What should the agent do when retrieval returns nothing relevant? Say that it does not know, not cite any source, and point the student to the right office instead of guessing. A vector search always returns the 4 nearest chunks, even if none is relevant, so the model has to decide from the text; in my run both RAG versions did this correctly 3/3 while the no-RAG version never did. A stronger design would also use a similarity score threshold, so that irrelevant chunks are not shown to the model at all.

**Limitation that remains:** long multi-part requests (a policy question plus papers plus a plan) still make the agent wander or drop parts. Stage 9 adds planning.

## Stage 9 - Planning (plan, execute, replan)

**What I built:** `app/planning.py` with a planner (at most 6 steps, structured output `Plan`), an executor that runs the first step of the plan with a ReAct agent, and a replanner (structured output `Decision`) that either finishes with a final answer or writes the remaining steps; `should_continue` loops back to the executor while the plan is not empty. New state fields: `plan: list[str]` (replaced each time) and `past_steps` with the `operator.add` reducer. The executor uses `build_agent_graph()`, the Stage 5 loop (agent <-> tools) with all 7 tools including `search_policies`, compiled with `checkpointer=False` so it does not inherit the parent's checkpoints. A new intent `planning` (new classifier prompt: three or more separate things in one request) routes to a node that runs the whole plan-execute-replan sub-flow and returns only the final answer. I run that sub-flow as its own graph call, so `past_steps` starts empty for each request; otherwise the thread's checkpoint would carry the steps of an old plan into the next one. Changes to the starter code: the executor also gets the original request and the finished steps (a step like "compare the two papers" needs what the earlier step found), the replanner never ends without an answer (if the model says not done but lists no steps, I finish with the results so far), and an empty plan from the planner falls back to the request itself. The Stage 8 graph is kept as `build_stage8_graph()`. Tests: `tests/test_stage09.py`. Total: 42 tests pass. One full plan trace (`stream_mode="updates"`) is in `notes/stage9_plan_trace.md`.

**Trace (request: find a paper about reflection, give its APA citation, tell me which citation style the university requires):** the planner wrote 3 steps; the executor's first result was a question to the user ("Would you like me to provide the APA citation?") instead of a result; the replanner then rewrote the remaining plan to 2 concrete steps; step 2 gave the APA citation of Reflexion; step 3 found the policy `[citation_style.md]` (APA 7th edition); the replanner then wrote one final answer covering both parts.

**Experiment (`eval/stage9_results.md`)**: 8 requests (6 long with 3 parts each, 2 short with 2 parts): plain ReAct loop vs plan-execute-replan, both with the same agent and tools. A part counts as answered if an expected keyword appears in the final answer (rough check).
| | Plain loop | Plan-execute-replan |
|---|---|---|
| Requests fully answered | 8/8 | 6/8 |
| Parts answered | 22/22 | 17/22 |
| Tool calls | 24 | 23 |
| Model calls | 23 | 104 |
| Tokens | 24,866 | 95,014 (3.8x) |
| Seconds | 38 | 148 |
- Planning did not help on these requests. The plain loop answered every part, and the planner was worse in accuracy and about 4x in cost and time.
- Request 6 ("list the papers from 2020, say what topic each covers, and tell me the thesis page limit") is where planning was clearly worse: 0/3 parts, 45,272 tokens and 51 s against 1,968 tokens and 3.8 s for the plain loop, and it ended with the step-budget message. It made 41 model calls but only 1 tool call, so it kept looping through planner, executor and replanner without finishing. I did not find out why (my guess is that the replanner kept listing steps the executor could not complete); I did not investigate further.
- Request 3: the planned run gave a wrong arXiv ID for Self-RAG (2305.16261; the catalogue has 2310.11511), which the plain loop got right with the tool. So a step result written without calling the tool went into the final answer.
- Request 4: my keyword check marked the planned answer as complete because it contains the word "supervisor", but the answer says the corresponding author "is not explicitly stated", while `authorship.md` says the supervisor is the corresponding author by default. So the real score for planning is lower than 6/8.
- The 2 short requests were answered by both versions, but planning used 1.4x the tokens and 2x the time (3,603 vs 2,617 tokens, 10 s vs 5 s) for no gain.
- Honest limits: 8 requests, one run each, keyword scoring, and my plain agent already handles three-part requests well. The planner may pay off on longer chains where each step depends on the previous result; I did not test that.

**Reflect**
1. What is the open-loop failure of a fixed plan, and how does the replanner address it? A fixed plan is written before any step has run, so it cannot react to what the steps find: if step 1 returns something unexpected (a paper that is not in the catalogue, a policy that says the opposite), the remaining steps still run as written on a wrong assumption, and nobody checks whether the goal was reached. The replanner looks at the finished steps after each execution and either ends with the final answer or rewrites only the remaining steps. In my trace it did this once, after the executor returned a question instead of a result. The price is one more model call per step, and as request 6 showed, the replanner can also keep the loop going.
2. Why does `past_steps` need a reducer and `plan` does not? Each executor run returns only the one new (step, result) pair. Without a reducer that update would replace the list and only the last step would be remembered, so the replanner would believe nothing else was done; `operator.add` joins the new pair to the old list. `plan` is different: the replanner always writes the complete list of remaining steps, so replacing it is exactly right, and an empty list means done. If `plan` were appended, finished steps would stay in it and the loop would never end.

**Limitation that remains:** every request that the router calls "planning" pays for the heaviest architecture, and on my test that was often not worth it. Stage 10 chooses the architecture per request.


## Stage 10 - Hybrid architecture

**What I built.** `app/graph.py` now has one builder per architecture: `build_direct_graph` (one model call), `build_workflow_graph` (Stage 8/4 fixed pipeline: classify, then one path; one tool round at most, no loop), `build_agent_graph` (plain ReAct loop, all 7 tools) and `build_hybrid_graph`. The hybrid is `classify_complexity` (structured output `Complexity(level=simple|predictable|complex)`, `route_by_complexity`) followed by `direct_answer`, the `workflow` compiled subgraph, or the `planner` (the Stage 9 plan-execute-replan sub-flow). All of them share the same `State` (one new field, `complexity`). The planner is a node that wraps a compiled graph and invokes it on its own, not a mounted subgraph, so `past_steps` starts empty on every request instead of growing across turns. `build_graph()` is now the hybrid with memory (used by `run.py`); the Stage 9 graph is kept as `build_stage9_graph`. Besides the four required versions I added `hybrid_agent` (same router, but complex goes to the plain ReAct loop), because Stage 9 had shown the planner losing to the loop. Tests (`tests/test_stage10.py`, 50 passed in total): the router on one simple, one predictable and one complex request (the tutorial's examples are about course registration, so I wrote the same three levels for the research assistant), the router function, all builders compile, the hybrid has one branch per level, a simple request calls no tool, and a predictable request is answered from the policy.

**Experiment** (`eval/stage10_experiment.py`, requests in `eval/requests10.jsonl`, answers in `eval/stage10_answers.md`). 30 requests, 10 per class, every request on 5 versions, one run each. Classes by what the request needs: simple = general knowledge, no lookup; predictable = one lookup (a catalogue record or one university rule); complex = several parts or dependent steps. A request succeeds when every expected keyword group appears in the answer. Tokens include the router, planner and nested runs. Cost uses an assumed gpt-4.1-mini list price ($0.40 per 1M input, $1.60 per 1M output tokens), which I did not check against the current price list.

| Version | Success | Avg tokens | Avg cost (USD) | Avg s | Max s | Avg model calls |
|---|---|---|---|---|---|---|
| direct | 13/30 | 92 | 0.00010 | 1.2 | 2.3 | 1.0 |
| workflow | 25/30 | 982 | 0.00051 | 2.9 | 5.5 | 2.4 |
| agent | 30/30 | 1975 | 0.00094 | 3.2 | 6.9 | 2.3 |
| hybrid (complex -> planner) | 26/30 | 2529 | 0.00132 | 6.1 | 25.2 | 4.8 |
| hybrid_agent (complex -> loop) | 29/30 | 1941 | 0.00092 | 3.9 | 9.3 | 3.4 |

By class (success / avg tokens / avg seconds):

| Version | simple | predictable | complex |
|---|---|---|---|
| direct | 9/10 / 51 / 1.0 | 2/10 / 72 / 1.0 | 2/10 / 154 / 1.4 |
| workflow | 9/10 / 654 / 2.1 | 10/10 / 951 / 2.8 | 6/10 / 1342 / 3.8 |
| agent | 10/10 / 936 / 1.9 | 10/10 / 1462 / 2.6 | 10/10 / 3526 / 5.1 |
| hybrid | 9/10 / 322 / 1.9 | 10/10 / 1223 / 4.0 | 7/10 / 6042 / 12.4 |
| hybrid_agent | 9/10 / 322 / 1.8 | 10/10 / 1226 / 3.5 | 10/10 / 4274 / 6.4 |

Router: 29/30 correct (all 10 simple, all 10 predictable, 9 of 10 complex). The chart is `eval/stage10_chart.png` (success against cost per 1,000 requests, one point per version).

**Which version gives the best reliability for the cost?** On this test the plain agent loop: 30/30 at $0.94 per 1,000 requests. `hybrid_agent` is equal in cost ($0.92) with 29/30, so the router saved almost nothing overall. The workflow is the cheapest version that is still reliable on its own class (predictable: 10/10 at 951 tokens against 1,462 for the loop), but it fails on complex requests (6/10). Direct is the cheapest per request but only 13/30. The hybrid as the tutorial defines it (complex to the planner) was the worst of the three agentic options: lower success than the loop (26/30 against 30/30), about 40% higher cost and about twice the latency.

**Reflect**

1. Where did the hybrid lose to a single architecture, and why? The hybrid lost to the plain agent loop, on complex requests only: 7/10 against 10/10, at 6,042 tokens against 3,526 and 12.4 s against 5.1 s (one run took 25 s). All three failures (requests 21, 23, 30) have the same symptom: the answer got the paper part right but never looked up the university rule, and said the citation style or the funding "depends on your university" instead of calling `search_policies`. I did not read the planner traces for these three, so I do not know whether the plan left the policy step out or the replanner finished before it ran; the same planner weakness had already shown in Stage 9. Where the hybrid did win, it was by tokens on the easy classes: simple 322 against 936 tokens (about 66% less) and predictable 1,223 against 1,462 (16% less). On this 10/10/10 mix those savings were cancelled by the planner on the complex class, and the router call itself adds about 300 tokens to every request. Routing complex requests to the plain loop instead (`hybrid_agent`) removed the loss: 10/10 on complex.
2. What does a misroute cost in each direction? Too simple is the expensive direction because it fails silently. Running the direct version on the predictable and complex classes gave 2/10 on each: for "Is there a 2022 paper called Chain-of-Thought Prompting..." it answered that the paper is from 2023 (the catalogue says 2022), for the withdrawal deadline it said "typically around week 6 to 8" (the policy says week 10), and for the citation style it asked which university I mean. It saves about 1,000 to 3,000 tokens and is confident and wrong. Too complex costs money and time but stays correct: the loop on simple requests used 936 tokens against 51 for direct (about 18 times) and 1.9 s against 1.0 s, and every answer was right. In my run the router did not send anything too simple; its one mistake went slightly too simple (request 28, leave of absence plus supervisor change, complex sent to predictable) and was harmless, because one policy retrieval covers both rules (1,120 tokens against 1,774 for the loop). The "too simple" figures come from running the direct version on those classes, not from real misroutes, so they are an upper bound for what a wrong router would do.

**Limits and honest notes.** (a) Success is a keyword check, not a read of every answer. Request 9 ("Hi! What can you help me with?") failed for direct and both hybrids only because their generic reply did not contain "paper" or "research"; the answer is not wrong, so the strict numbers above may understate those versions by one. (b) One run per request and version; the same kind of request varies a lot between runs (for example hybrid_agent used between 2,876 and 5,923 tokens on different complex requests), so differences of one request are noise. (c) The 10/10/10 mix is my choice; with real traffic that is mostly simple questions the router would save more, and with mostly complex ones it would save less. (d) I wrote the router prompt knowing my three classes and my own test requests, so 29/30 is optimistic. (e) The workflow has no loop by design, so it cannot do dependent steps; that is why it fails on complex requests, not a bug. (f) Price is assumed, not checked.

**Limitation that remains:** the agent can now act on the world (for example save a paper to a reading list, once that tool exists) without anyone approving it. Stage 11 adds human approval.
