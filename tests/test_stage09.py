import operator
import uuid
from typing import get_type_hints
from types import SimpleNamespace
from langchain_core.messages import HumanMessage, AIMessage
from app import planning
from app.planning import should_continue, make_executor, replanner, planner, build_plan_graph
from app.state import State, Context
from app.nodes import classify9
from app.graph import build_stage9_graph, build_agent_graph


def test_should_continue():
    assert should_continue({"plan": ["a"]}) == "executor"
    assert should_continue({"plan": []}) == "__end__"


def test_past_steps_uses_the_add_reducer_and_plan_does_not():
    hints = get_type_hints(State, include_extras=True)
    assert operator.add in hints["past_steps"].__metadata__
    assert not hasattr(hints["plan"], "__metadata__")


def test_executor_runs_only_the_first_step_and_records_it():
    fake = SimpleNamespace(invoke=lambda inputs, config=None: {"messages": [AIMessage("result 1")]})
    out = make_executor(fake)({"plan": ["step 1", "step 2"], "messages": [HumanMessage("request")], "past_steps": []})
    assert out == {"past_steps": [("step 1", "result 1")]}


def test_replanner_finishes_with_the_final_answer(monkeypatch):
    monkeypatch.setattr(planning, "replanner_llm",
                        SimpleNamespace(invoke=lambda m: planning.Decision(done=True, final_answer="All done")))
    out = replanner({"messages": [HumanMessage("r")], "plan": ["s"], "past_steps": [("s", "x")]})
    assert out["plan"] == [] and out["messages"][0].content == "All done"


def test_replanner_never_ends_without_an_answer(monkeypatch):
    # not done, but no remaining steps: must still finish with an answer built from the results
    monkeypatch.setattr(planning, "replanner_llm",
                        SimpleNamespace(invoke=lambda m: planning.Decision(done=False, remaining_steps=[])))
    out = replanner({"messages": [HumanMessage("r")], "plan": ["s"], "past_steps": [("s", "found it")]})
    assert out["plan"] == [] and "found it" in out["messages"][0].content


def test_replanner_keeps_going_with_remaining_steps(monkeypatch):
    monkeypatch.setattr(planning, "replanner_llm",
                        SimpleNamespace(invoke=lambda m: planning.Decision(done=False, remaining_steps=["next"])))
    out = replanner({"messages": [HumanMessage("r")], "plan": ["s", "next"], "past_steps": [("s", "x")]})
    assert out == {"plan": ["next"]}


def test_plan_graph_has_the_three_nodes():
    nodes = set(build_plan_graph(build_agent_graph()).get_graph().nodes)
    assert {"planner", "executor", "replanner"} <= nodes


# ---- with the LLM ----------------------------------------------------------
def test_planner_writes_a_short_ordered_plan():
    steps = planner({"messages": [HumanMessage(
        "Find a paper about reflection in agents, give me its APA citation, and tell me which citation style the university requires.")]})["plan"]
    assert 2 <= len(steps) <= 6


def test_long_request_is_routed_to_planning_and_a_short_one_is_not():
    long = "Plan my reading: find two papers about tool use, give the APA citation for each, and tell me the thesis page limit."
    assert classify9({"messages": [HumanMessage(long)]})["intent"] == "planning"
    assert classify9({"messages": [HumanMessage("What is the arXiv ID of ReAct?")]})["intent"] != "planning"


def test_full_graph_answers_a_multi_part_request():
    out = build_stage9_graph().invoke(
        {"messages": [HumanMessage("Find the Reflexion paper's arXiv ID, and tell me how many pages my thesis can have, "
                                   "and which citation style the university requires.")]},
        {"configurable": {"thread_id": str(uuid.uuid4())}, "recursion_limit": 40}, context=Context(user_id="t"))
    answer = out["messages"][-1].content
    assert "2303.11366" in answer and "80" in answer
