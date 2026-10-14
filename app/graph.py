from langgraph.graph import StateGraph, START, END
from app.state import State
from app.nodes import call_model, analyze, generate, review


def build_stage1_graph():
    """Stage 1: one LLM node. Kept so the Stage 2 experiment can compare against it."""
    builder = StateGraph(State)
    builder.add_node("model", call_model)
    builder.add_edge(START, "model")
    builder.add_edge("model", END)
    return builder.compile()


def build_graph():
    """Stage 2: fixed sequential workflow START -> analyze -> generate -> review -> END."""
    builder = StateGraph(State)
    builder.add_node("analyze", analyze)
    builder.add_node("generate", generate)
    builder.add_node("review", review)
    builder.add_edge(START, "analyze")
    builder.add_edge("analyze", "generate")
    builder.add_edge("generate", "review")
    builder.add_edge("review", END)
    return builder.compile()
