"""Stage 6: prove memory survives a restart.  Run twice, in two separate processes:
   python restart_demo.py tell     (saves a fact in thread 'demo')
   python restart_demo.py ask      (a NEW process asks about it)"""
import sys
from langchain_core.messages import HumanMessage
from langgraph.checkpoint.sqlite import SqliteSaver
from app.graph import build_stage6_graph

text = {"tell": "My name is Sara and I study agentic RAG.", "ask": "What is my name and what do I study?"}[sys.argv[1]]
config = {"configurable": {"thread_id": "demo"}}
with SqliteSaver.from_conn_string("memory.db") as saver:
    graph = build_stage6_graph(checkpointer=saver)
    out = graph.invoke({"messages": [HumanMessage(text)]}, config)
    print("agent>", out["messages"][-1].content)
    print("saved steps:", len(list(graph.get_state_history(config))))
