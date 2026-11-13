"""Stage 11 restart proof: a pending approval survives a restart because the checkpoint is in a SQLite file.
    python eval/stage11_restart_demo.py ask       starts a save request and stops at the approval (then the program ends)
    python eval/stage11_restart_demo.py resume    a NEW process loads the same file and resumes the same thread"""
import sys, os
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
os.environ["SHOW_APPROVAL_RERUN"] = "1"
from langchain_core.messages import HumanMessage
from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.store.memory import InMemoryStore
from langgraph.types import Command
from app.graph import build_graph
from app.state import Context
from app.tools import WRITE_LOG

DB = os.path.join(os.path.dirname(HERE), "approval_demo.db")
cfg = {"configurable": {"thread_id": "pending-approval-demo"}, "recursion_limit": 40}
ctx = Context(user_id="demo")
phase = sys.argv[1] if len(sys.argv) > 1 else ""

if phase == "ask":
    if os.path.exists(DB):
        os.remove(DB)
    with SqliteSaver.from_conn_string(DB) as saver:
        graph = build_graph(checkpointer=saver, store=InMemoryStore())
        out = graph.invoke({"messages": [HumanMessage("Save the Reflexion paper (2303.11366) to my reading list.")]},
                           cfg, context=ctx)
        print("paused:", "__interrupt__" in out)
        print("approval request:", out["__interrupt__"][0].value)
        print("written so far:", WRITE_LOG)
        print("\nNow the program ends. Run the same script with 'resume' in a new process.")
elif phase == "resume":
    with SqliteSaver.from_conn_string(DB) as saver:
        graph = build_graph(checkpointer=saver, store=InMemoryStore())
        print("written before resume:", WRITE_LOG)
        print("pending nodes in the saved thread:", graph.get_state(cfg).next)
        out = graph.invoke(Command(resume={"action": "approve"}), cfg, context=ctx)
        print("agent>", out["messages"][-1].content)
        print("written after resume:", WRITE_LOG)
else:
    print("usage: python eval/stage11_restart_demo.py ask | resume")
