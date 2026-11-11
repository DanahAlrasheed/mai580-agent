from langchain_core.messages import AIMessage, HumanMessage
from app.graph import build_stage1_graph


def test_single_node_answers():
    out = build_stage1_graph().invoke({"messages": [HumanMessage("Say OK")]})
    assert len(out["messages"]) == 2
    assert isinstance(out["messages"][-1], AIMessage)
