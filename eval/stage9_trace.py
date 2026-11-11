"""Run one long request through the plan-execute-replan sub-flow with stream_mode="updates" and save the trace."""
import sys, os
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
from langchain_core.messages import HumanMessage
from app.graph import build_agent_graph
from app.planning import build_plan_graph

REQUEST = ("Find a paper about reflection in agents, give me its APA citation, "
           "and tell me which citation style the university requires.")
graph = build_plan_graph(build_agent_graph())
lines = ["# Stage 9 plan trace (stream_mode=\"updates\")\n", f"Request: {REQUEST}\n"]
for n, update in enumerate(graph.stream({"messages": [HumanMessage(REQUEST)], "profile": {}},
                                        {"recursion_limit": 40}, stream_mode="updates"), 1):
    for node, data in update.items():
        lines.append(f"## {n}. {node}\n")
        if "plan" in data:
            lines.append("plan now:\n" + "\n".join(f"{i}. {s}" for i, s in enumerate(data["plan"], 1)) if data["plan"] else "plan now: (empty, finished)")
        for step, result in data.get("past_steps", []):
            lines.append(f"step done: {step}\n\nresult: {result}")
        for m in data.get("messages", []):
            lines.append(f"final answer:\n\n{m.content}")
        lines.append("")
text = "\n".join(lines)
print(text)
open(os.path.join(ROOT, "notes", "stage9_plan_trace.md"), "w", encoding="utf-8").write(text)
print("Saved notes/stage9_plan_trace.md")
