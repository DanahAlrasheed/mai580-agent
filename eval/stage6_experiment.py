"""Stage 6 experiment: (A) 4-turn conversation three ways, (B) input tokens per turn over 15 turns, with/without trimming."""
import sys, os, uuid
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from langchain_core.callbacks import UsageMetadataCallbackHandler
from langchain_core.messages import HumanMessage
from app import nodes
from app.graph import build_stage6_graph, build_stage5_graph

CONVO = ["My name is Sara and I am researching agentic RAG.",
         "I prefer very short answers.",
         "What is my name?",
         "What topic am I researching, and how should you answer me?"]
LIMIT = {"recursion_limit": 12}


def last(out):
    return out["messages"][-1].content


def say(graph, q, thread=None):
    cfg = dict(LIMIT)
    if thread:
        cfg["configurable"] = {"thread_id": thread}
    return last(graph.invoke({"messages": [HumanMessage(q)]}, cfg))


# ---- A: three setups --------------------------------------------------------
g5, g6 = build_stage5_graph(), build_stage6_graph()
setups = {
    "No checkpointer (Stage 5 graph)": [say(g5, q) for q in CONVO],
    "Checkpointer, same thread": [say(g6, q, "exp-same") for q in CONVO],
    "Checkpointer, new thread per turn": [say(g6, q, str(uuid.uuid4())) for q in CONVO],
}
out = ["# Stage 6 experiment\n", "## A. Same 4-turn conversation, three ways\n",
       "Turns: " + " | ".join(f"{i}. {q}" for i, q in enumerate(CONVO, 1)) + "\n",
       "| Setup | Recalls name (turn 3) | Recalls topic RAG (turn 4) | Mentions short/brief answers (turn 4) |", "|---|---|---|---|"]
for name, a in setups.items():
    t4 = a[3].lower()
    out.append(f"| {name} | {'yes' if 'sara' in a[2].lower() else 'no'} | {'yes' if 'rag' in t4 else 'no'} | "
               f"{'yes' if any(w in t4 for w in ('short', 'brief', 'concise')) else 'no'} |")
out.append("\nAnswers to turns 3 and 4:\n")
for name, a in setups.items():
    out.append(f"- **{name}**\n  - turn 3: {a[2]}\n  - turn 4: {a[3]}")

# state after three turns (task item 4)
for q in CONVO[:3]:
    say(g6, q, "exp-3turns")
cfg3 = {"configurable": {"thread_id": "exp-3turns"}}
vals = g6.get_state(cfg3).values
out.append("\n## State after three turns (thread exp-3turns)\n")
out.append(f"- `get_state(config).values` has keys {list(vals)}; messages saved: {len(vals['messages'])}; intent: {vals.get('intent')}")
out.append(f"- `len(list(get_state_history(config)))` = {len(list(g6.get_state_history(cfg3)))} saved steps (one checkpoint per step, newest first)")

# ---- B: tokens per turn ------------------------------------------------------
LONG = ["In one sentence, what is ReAct?", "Who wrote it?", "In what year?", "What is its arXiv ID?",
        "And Reflexion? One sentence.", "Who wrote that one?", "In one sentence, what is Self-RAG?",
        "Which of the three is the oldest?", "Which is the newest?", "What was the first paper I asked about?",
        "Give me the APA citation for Reflexion.", "Is Voyager a real paper from 2023?",
        "What is Toolformer in one sentence?", "Compare it with ReAct in one sentence.",
        "Remind me: which papers did we discuss in total?"]


def run_long(max_history):
    nodes.MAX_HISTORY = max_history
    g = build_stage6_graph()
    thread = f"long-{max_history}"
    per_turn, answers = [], []
    for q in LONG:
        cb = UsageMetadataCallbackHandler()
        res = g.invoke({"messages": [HumanMessage(q)]},
                       {**LIMIT, "configurable": {"thread_id": thread}, "callbacks": [cb]})
        per_turn.append(sum(v.get("input_tokens", 0) for v in cb.usage_metadata.values()))
        answers.append(last(res))
    return per_turn, answers


nt, na = run_long(None)
tt, ta = run_long(10)
nodes.MAX_HISTORY = 20
out.append("\n## B. Input tokens per turn over 15 turns (trimming keeps the last 10 messages)\n")
out.append("| Turn | Question | No trimming | Trimming (10 msgs) |")
out.append("|---|---|---|---|")
for i, q in enumerate(LONG):
    out.append(f"| {i + 1} | {q} | {nt[i]} | {tt[i]} |")
out.append(f"| | **Total** | {sum(nt)} | {sum(tt)} |")
out.append(f"\nTurns 11-15 only: no trimming {sum(nt[10:])} vs trimming {sum(tt[10:])} input tokens.\n")
out.append("What trimming costs (the model no longer sees old turns):\n")
for i in (9, 14):
    out.append(f"- Turn {i + 1} ({LONG[i]})\n  - no trimming: {na[i]}\n  - trimming: {ta[i]}")
open("eval/stage6_results.md", "w", encoding="utf-8").write("\n".join(out))
print("\n".join(out[:12]))
print("no trim", nt, sum(nt))
print("trim   ", tt, sum(tt))
print("Saved eval/stage6_results.md")
