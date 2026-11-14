import json

from app.evaluation import (KNOWN_TOOLS, aggregate, called_tools, categorize, consistency, extra_calls,
                            load_testset, retrieved_sources, route_of, summarize_rows, tools_satisfied)


def test_testset_is_valid():
    cases = [json.loads(l) for l in open("eval/testset.jsonl")]
    assert len(cases) >= 40
    assert all({"id", "input", "route", "tools", "reference"} <= c.keys() for c in cases)


def test_testset_covers_every_route_tool_and_refusal():
    cases = load_testset("eval/testset.jsonl")
    assert len({c["id"] for c in cases}) == len(cases)
    assert {c["route"] for c in cases} == {"simple", "predictable", "complex"}
    used = {alt for c in cases for t in c["tools"] for alt in t.split("|")}
    assert used == KNOWN_TOOLS                       # every tool is expected somewhere, and no typo in a name
    assert sum(c["kind"] == "refuse" for c in cases) >= 5
    assert all(c["reference"].strip() for c in cases)
    assert all(c["sources"] for c in cases if "search_policies" in c["tools"] and c["kind"] == "answer")


def test_tools_satisfied():
    assert tools_satisfied([], [])
    assert not tools_satisfied([], ["search_papers"])                       # a tool nobody needed
    assert tools_satisfied(["get_paper"], ["get_paper"])
    assert tools_satisfied(["search_papers|get_paper"], ["get_paper"])      # either tool is fine
    assert not tools_satisfied(["search_papers", "format_apa_citation"], ["search_papers"])
    assert tools_satisfied(["search_papers"], ["search_papers", "search_papers"])


def test_extra_calls():
    assert extra_calls([], ["a"]) == 1
    assert extra_calls(["x", "y"], ["x", "y", "x"]) == 1
    assert extra_calls(["x", "y"], ["x"]) == 0


def trace(tools=(), events=()):
    return {"tools": [{"name": n, "s": 0.1, "ok": True} for n in tools], "events": list(events)}


def test_retrieve_node_counts_as_policy_search():
    t = trace(["get_paper"], [{"event": "retrieval", "where": "retrieve", "n_docs": 2, "sources": ["a.md"]},
                               {"event": "route", "level": "predictable"}])
    assert called_tools(t) == ["get_paper", "search_policies"]
    assert route_of(t) == "predictable"
    assert retrieved_sources(t) == ["a.md"]
    assert route_of(trace()) is None


def row(**kw):
    base = {"status": "ok", "route": "simple", "route_ok": True, "tools_ok": True, "sources": [], "tool_errors": [],
            "answer": "Some wrong fact.", "correct": False}
    return {**base, **kw}


def test_categorize_priority():
    case = {"kind": "answer", "sources": ["w.md"]}
    assert categorize(case, row(status="budget")) == "gave up"
    assert categorize(case, row(route_ok=False)) == "misroute"
    assert categorize(case, row(tools_ok=False)) == "wrong tool"
    assert categorize(case, row()) == "retrieval miss"
    assert categorize(case, row(sources=["w.md"], tool_errors=["get_paper"])) == "bad arguments"
    assert categorize(case, row(sources=["w.md"], answer="I do not know that.")) == "gave up"
    assert categorize(case, row(sources=["w.md"])) == "hallucination"
    assert categorize({"kind": "refuse", "sources": []}, row(answer="The fee is 50 SAR.")) == "hallucination"
    assert categorize(case, row(route=None, route_ok=None, tools_ok=True, sources=["w.md"])) == "hallucination"


def test_summary_aggregate_and_consistency():
    rows = [{"id": "a", "route_ok": True, "tools_ok": True, "extra_calls": 0, "correct": True, "refuse_ok": None,
             "latency": 2.0, "cost": 0.001},
            {"id": "b", "route_ok": False, "tools_ok": True, "extra_calls": 2, "correct": False, "refuse_ok": False,
             "latency": 4.0, "cost": 0.003}]
    s = summarize_rows(rows)
    assert s["correct"] == 0.5 and s["route_ok"] == 0.5 and s["extra_calls"] == 1.0 and s["refuse_ok"] == 0.0
    assert summarize_rows([{**r, "route_ok": None} for r in rows])["route_ok"] is None
    agg = aggregate([{**s, "correct": 0.4}, {**s, "correct": 0.6}])
    assert agg["correct"] == {"mean": 0.5, "min": 0.4, "max": 0.6, "sd": 0.1}
    run1 = [{"id": "a", "correct": True}, {"id": "b", "correct": False}]
    run2 = [{"id": "a", "correct": True}, {"id": "b", "correct": True}]
    assert consistency([run1, run2]) == {"all_runs": 0.5, "any_run": 1.0}
