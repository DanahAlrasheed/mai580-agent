import json
from typing import TypedDict

import pytest
from langchain_core.messages import AIMessage, HumanMessage
from langchain_core.outputs import ChatGeneration, LLMResult
from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import StateGraph, START, END
from langgraph.types import interrupt

from app.monitor import (TraceCallbacks, emit, format_summary, load_records, percentile, run_traced,
                         scrub, summarize)


class S(TypedDict, total=False):
    messages: list
    n: int


def tiny_graph(fail=False, loop=False, pause=False):
    def work(state):
        emit("route", level="simple")
        if fail:
            raise ValueError("boom with key sk-abcdefghijklmnop1234")
        return {"n": 1, "messages": [AIMessage("done")]}

    def again(state):
        return {"n": state.get("n", 0) + 1}

    def ask(state):
        interrupt({"question": "ok?"})
        return {"n": 2}

    g = StateGraph(S)
    if loop:
        g.add_node("again", again)
        g.add_edge(START, "again")
        g.add_edge("again", "again")
    elif pause:
        g.add_node("ask", ask)
        g.add_edge(START, "ask")
        g.add_edge("ask", END)
    else:
        g.add_node("work", work)
        g.add_edge(START, "work")
        g.add_edge("work", END)
    return g.compile(checkpointer=MemorySaver()) if pause else g.compile()


def cfg():
    return {"configurable": {"thread_id": "t-1"}}


# ---- pure helpers ----

def test_scrub_hides_keys():
    assert "sk-" not in scrub("error with sk-abcdefghijklmnop1234 in it")
    assert "REDACTED" in scrub("Authorization: Bearer abc.def.ghi")


def test_percentile_nearest_rank():
    v = list(range(1, 101))
    assert percentile(v, 50) == 50
    assert percentile(v, 95) == 95
    assert percentile([], 95) == 0.0
    assert percentile([7], 95) == 7


def test_emit_outside_graph_does_nothing():
    emit("route", level="simple")        # must not raise


def test_callbacks_sum_usage_of_every_llm_call():
    cb = TraceCallbacks()
    for i_tok, o_tok in [(100, 10), (50, 5)]:
        msg = AIMessage("x", usage_metadata={"input_tokens": i_tok, "output_tokens": o_tok, "total_tokens": i_tok + o_tok})
        cb.on_llm_end(LLMResult(generations=[[ChatGeneration(message=msg)]]))
    assert (cb.in_tokens, cb.out_tokens, cb.llm_calls) == (150, 15, 2)


def test_summarize_numbers():
    base = {"status": "ok", "error": None, "steps": 3, "llm_calls": 1, "in_tokens": 100, "out_tokens": 10,
            "nodes": [{"node": "a", "s": 1.0}], "tools": [{"name": "t", "s": 0.1, "ok": True}]}
    recs = [{**base, "request_id": f"r{i}", "latency_s": float(i + 1), "cost_usd": 0.001 * (i + 1)} for i in range(10)]
    recs[9]["status"] = "error"
    recs[9]["error"] = "ValueError: x"
    s = summarize(recs)
    assert s["requests"] == 10
    assert s["error_rate"] == pytest.approx(0.1)
    assert s["latency_p50"] == 5.0 and s["latency_p95"] == 10.0
    assert s["most_expensive"]["request_id"] == "r9"
    assert s["failures"][0]["request_id"] == "r9"
    assert "p95" in format_summary(s)


# ---- run_traced on a small graph (no model calls) ----

def test_record_written_without_question_text(tmp_path):
    log = tmp_path / "t.jsonl"
    secret_question = "my password is hunter2 and my name is Danah"
    out = run_traced(tiny_graph(), {"messages": [HumanMessage(secret_question)]}, config=cfg(), log_path=str(log), user_id="s123")
    assert out["messages"][-1].content == "done"
    text = log.read_text(encoding="utf-8")
    assert "hunter2" not in text and "Danah" not in text and "s123" not in text   # no content, no raw user id
    rec = load_records(log)[0]
    assert rec["status"] == "ok" and rec["q_len"] == len(secret_question)
    assert rec["latency_s"] > 0 and rec["steps"] >= 1
    assert [n["node"] for n in rec["nodes"]] == ["work"]
    assert rec["events"] == [{"event": "route", "level": "simple"}]


def test_each_request_adds_one_line(tmp_path):
    log = tmp_path / "t.jsonl"
    g = tiny_graph()
    for _ in range(3):
        run_traced(g, {"messages": [HumanMessage("hi")]}, config=cfg(), log_path=str(log))
    assert len(load_records(log)) == 3
    assert len({r["request_id"] for r in load_records(log)}) == 3


def test_error_is_logged_and_scrubbed_not_raised(tmp_path):
    log = tmp_path / "t.jsonl"
    out = run_traced(tiny_graph(fail=True), {"messages": [HumanMessage("hi")]}, config=cfg(), log_path=str(log))
    rec = load_records(log)[0]
    assert rec["status"] == "error" and "ValueError" in rec["error"]
    assert "sk-abcdefghijklmnop1234" not in log.read_text(encoding="utf-8")
    assert "went wrong" in out["messages"][-1].content


def test_budget_exhaustion_is_status_budget(tmp_path):
    log = tmp_path / "t.jsonl"
    out = run_traced(tiny_graph(loop=True), {"messages": [HumanMessage("hi")], "n": 0}, limit=6,
                     config=cfg(), log_path=str(log))
    assert load_records(log)[0]["status"] == "budget"
    assert "step budget" in out["messages"][-1].content


def test_pause_for_approval_is_status_paused(tmp_path):
    log = tmp_path / "t.jsonl"
    out = run_traced(tiny_graph(pause=True), {"messages": [HumanMessage("hi")]}, config=cfg(), log_path=str(log))
    assert "__interrupt__" in out
    assert load_records(log)[0]["status"] == "paused"


# ---- the real graph (live, small) ----

def test_live_request_has_tokens_cost_route_and_nodes(tmp_path):
    from app.graph import build_graph
    from app.state import Context
    log = tmp_path / "t.jsonl"
    out = run_traced(build_graph(), {"messages": [HumanMessage("What is a transformer in machine learning? One sentence.")]},
                     context=Context(user_id="s123"), config=cfg(), log_path=str(log), user_id="s123")
    rec = load_records(log)[0]
    assert rec["status"] == "ok"
    assert rec["in_tokens"] > 0 and rec["out_tokens"] > 0 and rec["cost_usd"] > 0
    assert rec["llm_calls"] >= 2                      # the router call is nested inside a node and still counted
    assert any(e["event"] == "route" for e in rec["events"])
    assert len(rec["nodes"]) >= 2
    assert out["messages"][-1].content
