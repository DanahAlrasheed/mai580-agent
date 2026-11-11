import uuid
from pathlib import Path
from langchain_core.messages import HumanMessage
from app.rag import retrieve_docs, load_chunks, search_policies
from app.graph import build_stage8_graph
from app.nodes import classify8
from app.state import Context


def ask(graph, question):
    return graph.invoke({"messages": [HumanMessage(question)]},
                        {"configurable": {"thread_id": str(uuid.uuid4())}}, context=Context(user_id="t"))


# ---- retrieval only (embeddings, no chat model) ---------------------------
def test_retrieval_finds_withdrawal_policy():
    hits = retrieve_docs("deadline to withdraw from a course")
    assert any("withdraw" in h["source"] for h in hits)


def test_corpus_is_loaded_with_sources():
    files = list(Path("data/policies").glob("*.md"))
    assert 10 <= len(files) <= 15
    chunks = load_chunks()
    assert {c.metadata["source"] for c in chunks} == {f.name for f in files}


def test_smaller_chunks_make_more_chunks():
    assert len(load_chunks(size=400, overlap=75)) > len(load_chunks(size=1600, overlap=300))


def test_search_policies_tool_returns_sources():
    hits = search_policies.invoke({"query": "how long must research data be kept"})
    assert any(h["source"] == "data_management.md" for h in hits)


# ---- with the chat model --------------------------------------------------
def test_policy_question_is_classified_as_policy():
    assert classify8({"messages": [HumanMessage("What is the deadline to withdraw from a course?")]})["intent"] == "policy"


def test_workflow_rag_answer_cites_its_source():
    out = ask(build_stage8_graph(policy_route="workflow"), "What is the last week I can withdraw from a course without penalty?")
    answer = out["messages"][-1].content
    assert "[withdrawal.md]" in answer and "10" in answer
    assert any(d["source"] == "withdrawal.md" for d in out["retrieved_docs"])


def test_agent_says_it_does_not_know_when_the_corpus_has_no_answer():
    out = ask(build_stage8_graph(policy_route="workflow"), "What is the parking fee for graduate students?")
    assert "know" in out["messages"][-1].content.lower()
