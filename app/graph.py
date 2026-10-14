from langgraph.graph import StateGraph, START, END
from app.state import State
from app.nodes import call_model


def build_graph():
    builder = StateGraph(State)                 # 1. graph that uses our State
    builder.add_node("model", call_model)       # 2. one node named "model"
    builder.add_edge(START, "model")            # 3a. every run begins at "model"
    builder.add_edge("model", END)              # 3b. after "model", stop
    return builder.compile()                    # 4. make it runnable
