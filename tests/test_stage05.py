from langchain_core.messages import HumanMessage, ToolMessage
from app.graph import build_stage5_graph, run_with_budget
from app.tools import list_papers_by_year, compare_papers


def test_year_tool():
    assert any("Scaling Laws" in p["title"] for p in list_papers_by_year.invoke({"year": 2020}))


def test_compare_tool():
    out = compare_papers.invoke({"arxiv_id_a": "1706.03762", "arxiv_id_b": "2210.03629"})
    assert out["older"].startswith("Attention")
    assert "error" in compare_papers.invoke({"arxiv_id_a": "0", "arxiv_id_b": "1"})


def test_loop_uses_two_tools():
    out = run_with_budget(build_stage5_graph(), {"messages": [HumanMessage(
        "Find a paper about reflection in agents and give me its APA citation.")]})
    called = [c["name"] for m in out["messages"] for c in getattr(m, "tool_calls", [])]
    assert "search_papers" in called and "format_apa_citation" in called


def test_budget_runs_out_politely():
    out = run_with_budget(build_stage5_graph(), {"messages": [HumanMessage("Find papers about agents")]}, limit=1)
    assert "step budget" in out["messages"][-1].content
