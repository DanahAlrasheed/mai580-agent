import pytest
from langchain_core.messages import HumanMessage
from app.nodes import classify_complexity, route_by_complexity
from app.graph import (build_direct_graph, build_workflow_graph, build_agent_graph, build_hybrid_graph,
                       build_graph)


# The tutorial's test uses its registration use case; these are the same three levels for the research assistant.
@pytest.mark.parametrize("text,level", [
    ("Who wrote 'Attention Is All You Need'?", "simple"),
    ("What is the last week to withdraw from a course without penalty?", "predictable"),
    ("Make me a reading list: find two papers about tool use for agents, give the APA citation for each, "
     "and tell me whether I need an AI use statement if I use ChatGPT to summarise them.", "complex"),
])
def test_complexity_router(text, level):
    assert classify_complexity({"messages": [HumanMessage(text)]})["complexity"] == level


def test_route_by_complexity_returns_the_level():
    for level in ("simple", "predictable", "complex"):
        assert route_by_complexity({"complexity": level}) == level


def test_every_architecture_builds_into_a_compiled_graph():
    for g in (build_direct_graph(), build_workflow_graph(), build_agent_graph(),
              build_hybrid_graph(memory=False), build_hybrid_graph(memory=False, complex_route="agent"),
              build_graph()):
        assert hasattr(g, "invoke")


def test_hybrid_has_one_branch_per_level():
    nodes = set(build_hybrid_graph(memory=False).get_graph().nodes)
    assert {"classify_complexity", "direct_answer", "workflow", "planner"} <= nodes
    nodes = set(build_hybrid_graph(memory=False, complex_route="agent").get_graph().nodes)
    assert "agent_loop" in nodes and "planner" not in nodes


def test_simple_request_takes_the_cheap_branch_and_calls_no_tool():
    out = build_hybrid_graph(memory=False).invoke({"messages": [HumanMessage("What does LLM stand for?")]})
    assert out["complexity"] == "simple"
    assert "large language model" in out["messages"][-1].content.lower()
    assert not any(getattr(m, "tool_calls", None) for m in out["messages"])


def test_predictable_request_takes_the_workflow_branch_and_cites_the_rule():
    out = build_hybrid_graph(memory=False).invoke(
        {"messages": [HumanMessage("What is the last week to withdraw from a course without penalty?")]})
    assert out["complexity"] == "predictable"
    assert "10" in out["messages"][-1].content
