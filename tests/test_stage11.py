import uuid
import pytest
from langchain_core.messages import HumanMessage, AIMessage, ToolMessage
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import StateGraph, START, END
from langgraph.prebuilt import ToolNode
from langgraph.types import Command
from app.graph import build_graph
from app.nodes import route_after_agent, approval, TOOLS11
from app.state import State, Context
from app.tools import WRITE_TOOLS, WRITE_LOG


# ---------- the tutorial's test, with the research assistant's write tool ----------
def test_write_action_pauses_and_resumes():
    graph = build_graph()
    cfg = {"configurable": {"thread_id": "hitl"}}
    ctx = Context(user_id="u1")
    out = graph.invoke({"messages": [HumanMessage("Save the Reflexion paper (2303.11366) to my reading list.")]},
                       cfg, context=ctx)
    assert "__interrupt__" in out
    graph.invoke(Command(resume={"action": "reject", "reason": "test"}), cfg, context=ctx)
    history = graph.get_state(cfg).values["messages"]
    assert any(m.type == "tool" and m.content.startswith("Rejected") for m in history)


# ---------- deterministic tests (no model): a fake agent that asks to save one paper ----------
def _save_call(arxiv_id="2303.11366"):
    return AIMessage("", tool_calls=[{"name": "save_to_reading_list", "args": {"arxiv_id": arxiv_id},
                                      "id": "call_1", "type": "tool_call"}])


def fake_agent(state):
    if any(m.type == "tool" for m in state["messages"]):
        return {"messages": [AIMessage("done")]}
    return {"messages": [_save_call()]}


def demo_graph():
    b = StateGraph(State)
    b.add_node("agent", fake_agent)
    b.add_node("tools", ToolNode(TOOLS11))
    b.add_node("approval", approval, destinations=("tools", "agent"))
    b.add_edge(START, "agent")
    b.add_conditional_edges("agent", route_after_agent, {"approval": "approval", "tools": "tools", "__end__": END})
    b.add_edge("tools", "agent")
    return b.compile(checkpointer=InMemorySaver())


def start(graph):
    cfg = {"configurable": {"thread_id": str(uuid.uuid4())}}
    out = graph.invoke({"messages": [HumanMessage("save it")]}, cfg)
    return cfg, out


def tool_messages(graph, cfg):
    return [m.content for m in graph.get_state(cfg).values["messages"] if m.type == "tool"]


def test_route_after_agent():
    read = AIMessage("", tool_calls=[{"name": "search_papers", "args": {"topic": "rag"}, "id": "a", "type": "tool_call"}])
    assert route_after_agent({"messages": [AIMessage("hello")]}) == "__end__"
    assert route_after_agent({"messages": [read]}) == "tools"
    assert route_after_agent({"messages": [_save_call()]}) == "approval"
    assert WRITE_TOOLS == {"save_to_reading_list"}


def test_the_write_does_not_run_before_approval():
    before = len(WRITE_LOG)
    g = demo_graph()
    cfg, out = start(g)
    assert "__interrupt__" in out
    payload = out["__interrupt__"][0].value
    assert payload["tool_calls"][0]["name"] == "save_to_reading_list"
    assert len(WRITE_LOG) == before and tool_messages(g, cfg) == []


def test_approve_runs_the_tool():
    before = len(WRITE_LOG)
    g = demo_graph()
    cfg, _ = start(g)
    out = g.invoke(Command(resume={"action": "approve"}), cfg)
    assert "__interrupt__" not in out
    assert len(WRITE_LOG) == before + 1 and WRITE_LOG[-1] == "2303.11366"
    assert tool_messages(g, cfg)[0].startswith("MOCK: saved")


def test_reject_answers_every_tool_call_and_runs_nothing():
    before = len(WRITE_LOG)
    g = demo_graph()
    cfg, _ = start(g)
    g.invoke(Command(resume={"action": "reject", "reason": "wrong paper"}), cfg)
    assert len(WRITE_LOG) == before
    assert tool_messages(g, cfg) == ["Rejected by advisor: wrong paper"]
    assert g.get_state(cfg).values["messages"][-1].content == "done"


def test_edit_replaces_the_arguments_and_keeps_one_ai_message():
    before = len(WRITE_LOG)
    g = demo_graph()
    cfg, _ = start(g)
    g.invoke(Command(resume={"action": "edit", "tool_calls": [
        {"name": "save_to_reading_list", "args": {"arxiv_id": "2210.03629"}}]}), cfg)
    assert WRITE_LOG[-1] == "2210.03629" and len(WRITE_LOG) == before + 1
    messages = g.get_state(cfg).values["messages"]
    assert sum(1 for m in messages if m.type == "ai" and m.tool_calls) == 1      # replaced, not appended


def test_edit_that_changes_the_number_of_actions_is_treated_as_a_rejection():
    before = len(WRITE_LOG)
    g = demo_graph()
    cfg, _ = start(g)
    g.invoke(Command(resume={"action": "edit", "tool_calls": []}), cfg)
    assert len(WRITE_LOG) == before and tool_messages(g, cfg)[0].startswith("Rejected")


def test_the_approval_node_runs_twice_for_one_approval(monkeypatch, capsys):
    monkeypatch.setenv("SHOW_APPROVAL_RERUN", "1")
    g = demo_graph()
    cfg, _ = start(g)
    g.invoke(Command(resume={"action": "approve"}), cfg)
    assert capsys.readouterr().out.count("[approval node started]") == 2
