"""Stage 5 experiment: 10 multi-step requests, Stage 4 (one tool round) vs Stage 5 (loop)."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from langchain_core.callbacks import UsageMetadataCallbackHandler
from langchain_core.messages import HumanMessage, AIMessage
from langgraph.errors import GraphRecursionError
from app.graph import build_stage4_graph, build_stage5_graph

# (question, required substrings, "any" = only one of them needed)
QS = [
    ("Find a paper about reflection in agents and give me its APA citation.", ["Shinn", "2023"], False),
    ("Compare Reflexion and Self-RAG: what are their arXiv IDs?", ["2303.11366", "2310.11511"], False),
    ("List the papers from 2020 and give me the APA citation for the Scaling Laws one.", ["Kaplan", "2001.08361"], False),
    ("Search for papers on tool use, then tell me who wrote the one with the earliest year.", ["Yao"], False),
    ("Is 'Voyager' (2023) a real citation? If so give me its arXiv ID.", ["2305.16291"], False),
    ("Check whether 'Neural Cascade Retrieval for Islamic Jurisprudence' (2024) exists; if not, find papers about retrieval instead.",
     ["Self-RAG", "Retrieval-Augmented"], True),
    ("Give me APA citations for ReAct and Tree of Thoughts.", ["2210.03629", "2305.10601"], False),
    ("Find the paper about agents with memory and simulation, and tell me its year and arXiv ID.", ["2304.03442"], False),
    ("What is the arXiv ID of BERT?", ["1810.04805"], False),
    ("Compare Chain-of-Thought and Self-Consistency: what are their arXiv IDs?", ["2201.11903", "2203.11171"], False),
]


def run(graph, q):
    cb = UsageMetadataCallbackHandler()
    try:
        out = graph.invoke({"messages": [HumanMessage(q)]}, {"recursion_limit": 12, "callbacks": [cb]})
        stopped = False
    except GraphRecursionError:
        out, stopped = {"messages": [AIMessage("(step budget exhausted)")]}, True
    calls = [c["name"] for m in out["messages"] for c in (getattr(m, "tool_calls", None) or [])]
    tokens = sum(v.get("total_tokens", 0) for v in cb.usage_metadata.values())
    return out["messages"][-1].content, calls, tokens, stopped


def ok(ans, need, any_):
    hits = [n.lower() in ans.lower() for n in need]
    return any(hits) if any_ else all(hits)


g4, g5 = build_stage4_graph(), build_stage5_graph()
rows, details = [], []
t4 = t5 = c4 = c5 = s4 = s5 = 0
for i, (q, need, any_) in enumerate(QS, 1):
    a4, k4, tok4, _ = run(g4, q)
    a5, k5, tok5, stop5 = run(g5, q)
    o4, o5 = ok(a4, need, any_), ok(a5, need, any_)
    rows.append(f"| {i} | {q} | {'yes' if o4 else 'no'} | {len(k4)} | {tok4} | {'yes' if o5 else 'no'} | {len(k5)} | {tok5} | {', '.join(k5) or '-'} |")
    details.append(f"### Q{i}: {q}\n**Stage 4 tools:** {k4}\n**Stage 4:** {a4}\n\n**Stage 5 tools:** {k5}{' (budget exhausted)' if stop5 else ''}\n**Stage 5:** {a5}\n")
    t4 += tok4; t5 += tok5; c4 += len(k4); c5 += len(k5); s4 += o4; s5 += o5
    print(i, o4, len(k4), tok4, "|", o5, len(k5), tok5, k5)

out = ["# Stage 5 experiment: one tool round vs ReAct loop\n",
       "| # | Request | S4 success | S4 tool calls | S4 tokens | S5 success | S5 tool calls | S5 tokens | S5 tools used |",
       "|---|---|---|---|---|---|---|---|---|"] + rows
out.append(f"| | **Total** | {s4}/10 | {c4} | {t4} | {s5}/10 | {c5} | {t5} | |")
out.append("\nSuccess = the answer contains the expected facts from the catalogue (checked by script).\n")
out.append("## Answers\n")
out += details
open("eval/stage5_results.md", "w", encoding="utf-8").write("\n".join(out))
print("Saved eval/stage5_results.md")
