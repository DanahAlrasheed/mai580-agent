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
