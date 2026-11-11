from langchain_core.messages import HumanMessage, ToolMessage
from app.graph import build_stage4_graph
from app.tools import search_papers, get_paper, check_citation, format_apa_citation


def test_search_tool():
    titles = [p["title"] for p in search_papers.invoke({"topic": "rag"})]
    assert any("Self-RAG" in t for t in titles)


def test_get_paper_tool():
    assert get_paper.invoke({"arxiv_id": "2303.11366"})["first_author"] == "Shinn, N."
    assert "error" in get_paper.invoke({"arxiv_id": "0000.00000"})


def test_check_citation_tool():
    ok = check_citation.invoke({"title": "Attention Is All You Need", "year": 2017})
    assert ok["found"] and ok["year_matches"]
    assert check_citation.invoke({"title": "Neural Cascade Retrieval for Islamic Jurisprudence", "year": 2024}) == {"found": False}


def test_apa_tool():
    out = format_apa_citation.invoke({"arxiv_id": "2210.03629"})
    assert out.startswith("Yao, S., et al. (2022). ReAct")


def test_graph_uses_tool():
    out = build_stage4_graph().invoke({"messages": [HumanMessage("What is the arXiv ID of the Reflexion paper?")]})
    assert any(isinstance(m, ToolMessage) for m in out["messages"])
    assert "2303.11366" in out["messages"][-1].content
