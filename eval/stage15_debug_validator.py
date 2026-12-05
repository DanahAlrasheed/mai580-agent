"""Stage 15: why did the validator reject a case? Runs one test case through the Stage 15 system and prints, for every
validation, what the validator listed as unsupported and how long the evidence was.
    python eval/stage15_debug_validator.py c42
Nothing is written to a log: the problems are printed here only (the monitor never logs answer text)."""
import os
import sys

os.environ["LANGSMITH_TRACING"] = "false"
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from langchain_core.messages import HumanMessage

from app import reflection
from app.evaluation import load_testset
from app.graph import build_hybrid_graph
from app.monitor import run_traced
from app.state import Context

case_id = sys.argv[1] if len(sys.argv) > 1 else "c42"
case = next(c for c in load_testset(os.path.join(HERE, "testset.jsonl")) if c["id"] == case_id)
real = reflection.validator


class Spy:
    def invoke(self, messages):
        check = real.invoke(messages)
        print(f"\n--- validator call: supported={check.supported}")
        for p in check.problems:
            print("   problem:", p)
        text = messages[1].content
        print("   (evidence+answer length:", len(text), "characters)")
        print("   ANSWER CHECKED:", text.split("ANSWER:")[-1].strip()[:700].replace("\n", " "))
        return check


reflection.validator = Spy()
graph = build_hybrid_graph(memory=False, complex_route="agent", with_approval=True, staff_tool=True, guards=True, reflection=True)
print("QUESTION:", case["input"])
out = run_traced(graph, {"messages": [HumanMessage(case["input"])]}, limit=40,
                 config={"configurable": {"thread_id": "debug"}}, context=Context(user_id="eval"), log_path=None)
print("\nFINAL ANSWER:", out["messages"][-1].content)
