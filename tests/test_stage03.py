import pytest
from langchain_core.messages import HumanMessage
from app.graph import build_stage3_graph


@pytest.mark.parametrize("text,intent", [
    ("Find me recent papers on retrieval-augmented generation", "find_papers"),
    ("Who wrote the ReAct paper and what is its arXiv ID?", "paper_details"),
    ("How do I cite an arXiv preprint in APA style?", "citation"),
    ("Hi there!", "other"),
])
def test_router(text, intent):
    out = build_stage3_graph().invoke({"messages": [HumanMessage(text)]})
    assert out["intent"] == intent
    assert out["messages"][-1].content
