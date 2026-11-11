from langchain_core.messages import HumanMessage, AIMessage
from langgraph.checkpoint.sqlite import SqliteSaver
from app import nodes
from app.graph import build_stage6_graph


def test_memory_within_thread():
    graph = build_stage6_graph()
    cfg = {"configurable": {"thread_id": "t-test"}}
    graph.invoke({"messages": [HumanMessage("My name is Sara.")]}, cfg)
    out = graph.invoke({"messages": [HumanMessage("What is my name?")]}, cfg)
    assert "Sara" in out["messages"][-1].content


def test_new_thread_forgets():
    graph = build_stage6_graph()
    graph.invoke({"messages": [HumanMessage("My name is Sara.")]}, {"configurable": {"thread_id": "a"}})
    out = graph.invoke({"messages": [HumanMessage("What is my name?")]}, {"configurable": {"thread_id": "b"}})
    assert "Sara" not in out["messages"][-1].content


def test_history_is_saved():
    graph = build_stage6_graph()
    cfg = {"configurable": {"thread_id": "h"}}
    graph.invoke({"messages": [HumanMessage("Hi")]}, cfg)
    graph.invoke({"messages": [HumanMessage("Thanks")]}, cfg)
    assert len(graph.get_state(cfg).values["messages"]) >= 4
    assert len(list(graph.get_state_history(cfg))) > 2


def test_sqlite_survives_restart(tmp_path):
    db = str(tmp_path / "m.db")
    cfg = {"configurable": {"thread_id": "r"}}
    with SqliteSaver.from_conn_string(db) as saver:
        build_stage6_graph(saver).invoke({"messages": [HumanMessage("My name is Sara.")]}, cfg)
    with SqliteSaver.from_conn_string(db) as saver:      # a "new program run"
        out = build_stage6_graph(saver).invoke({"messages": [HumanMessage("What is my name?")]}, cfg)
    assert "Sara" in out["messages"][-1].content


def test_trim_keeps_recent_messages(monkeypatch):
    monkeypatch.setattr(nodes, "MAX_HISTORY", 10)
    msgs = []
    for i in range(15):
        msgs += [HumanMessage(f"q{i}"), AIMessage(f"a{i}")]
    out = nodes.recent_messages({"messages": msgs})
    assert len(out) <= 10
    assert isinstance(out[0], HumanMessage) and out[-1].content == "a14"
