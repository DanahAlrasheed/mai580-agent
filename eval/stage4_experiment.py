"""Stage 4 experiment: Stage 1 (no tools) vs Stage 4 (tools); two-round request; bad docstring."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from langchain_core.messages import HumanMessage, SystemMessage, AIMessage
from app.graph import build_stage1_graph, build_stage4_graph
from app.llm import model
from app.tools import TOOLS, check_citation

NOT_FOUND = ["not found", "could not find", "couldn't find", "no record", "cannot find", "can't find",
             "does not appear", "doesn't appear", "no paper", "unable to", "not in", "no evidence",
             "not able to", "does not exist", "doesn't exist", "no information"]
QS = [
    ("What is the arXiv ID of the Reflexion paper?", lambda a: "2303.11366" in a),
    ("Who wrote the Toolformer paper?", lambda a: "schick" in a.lower()),
    ("In what year was Tree of Thoughts published?", lambda a: "2023" in a),
    ("Give me the APA citation for arXiv 2210.03629", lambda a: "yao" in a.lower() and "2022" in a),
    ("Does the paper 'Neural Cascade Retrieval for Islamic Jurisprudence' (2024) exist?",
     lambda a: any(n in a.lower() for n in NOT_FOUND)),
    ("What is the arXiv ID of Self-RAG?", lambda a: "2310.11511" in a),
    ("Find a paper about reflection in agents and give me its APA citation.",
     lambda a: "shinn" in a.lower() or "asai" in a.lower()),   # needs TWO tool rounds
]


def tools_called(msgs):
    return [c["name"] for m in msgs if isinstance(m, AIMessage) for c in (m.tool_calls or [])]


g1, g4 = build_stage1_graph(), build_stage4_graph()
out = ["# Stage 4 experiment: tools vs no tools\n",
       "| # | Question | S1 correct | S4 correct | Tools called (S4) |", "|---|---|---|---|---|"]
details = []
for i, (q, ok) in enumerate(QS, 1):
    r1 = g1.invoke({"messages": [HumanMessage(q)]})
    r4 = g4.invoke({"messages": [HumanMessage(q)]})
    a1, a4 = r1["messages"][-1].content, r4["messages"][-1].content
    t = tools_called(r4["messages"])
    out.append(f"| {i} | {q} | {'yes' if ok(a1) else 'no'} | {'yes' if ok(a4) else 'no'} | {', '.join(t) or '-'} |")
    details.append(f"### Q{i}: {q}\n**Stage 1:** {a1}\n\n**Stage 4:** {a4}\n")
    print(i, ok(a1), ok(a4), t)

out.append("\n(Q7 needs two rounds: search first, then format. Look at its tools column and answer.)\n")
out.append("## Bad docstring experiment\n")
out.append("Which tool the model picks for a citation check, with a good vs a deliberately bad docstring for `check_citation`.\n")
bad = check_citation.model_copy(update={"description": "Does stuff."})
others = [t for t in TOOLS if t.name != "check_citation"]
good_m, bad_m = model.bind_tools(TOOLS), model.bind_tools(others + [bad])
sys_m = SystemMessage("You are a research assistant. Use the tools for paper facts.")
for q in ["Is 'Attention Is All You Need' (2017) a real citation?",
          "Does the paper 'Reflexion' from 2023 exist?"]:
    for name, m in [("good docstring", good_m), ("bad docstring", bad_m)]:
        calls = [c["name"] for c in m.invoke([sys_m, HumanMessage(q)]).tool_calls]
        out.append(f"- \"{q}\" / {name}: {calls or 'no tool call'}")
        print(q, name, calls)
out.append("\n## Answers\n")
out += details
open("eval/stage4_results.md", "w", encoding="utf-8").write("\n".join(out))
print("Saved eval/stage4_results.md")
