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
