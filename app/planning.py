from pydantic import BaseModel, Field
from langchain_core.messages import HumanMessage, SystemMessage, AIMessage
from langgraph.graph import StateGraph, START, END
from langgraph.errors import GraphRecursionError
from app.llm import model
from app.state import State
from app.nodes import profile_note, recent_messages


class Plan(BaseModel):
    steps: list[str] = Field(description="Ordered, concrete steps. Each step is one sub-task.")


class Decision(BaseModel):
    done: bool
    final_answer: str | None = None
    remaining_steps: list[str] = []


planner_llm = model.with_structured_output(Plan)
replanner_llm = model.with_structured_output(Decision)


def planner(state):
    plan = planner_llm.invoke([SystemMessage(
        "Break the request into at most 6 steps. Each step is one concrete sub-task that the assistant "
        "can do with its tools (paper search, citation formatting, university policy search). "
        "Do not add a step that only writes the final answer." + profile_note(state))]
        + recent_messages(state))
    steps = plan.steps[:6] or [state["messages"][-1].content]     # never start with an empty plan
    return {"plan": steps}


def make_executor(react_graph):
    def executor(state):
        step = state["plan"][0]
        done = "\n".join(f"- {s}: {r}" for s, r in state.get("past_steps", []))
        task = (f"Original request: {state['messages'][-1].content}\n"
                + (f"Already done:\n{done}\n" if done else "")
                + f"Do ONLY this step now: {step}")
        try:
            out = react_graph.invoke({"messages": [HumanMessage(task)]}, {"recursion_limit": 12})
            result = out["messages"][-1].content
        except GraphRecursionError:
            result = "(this step could not be finished within its step budget)"
        return {"past_steps": [(step, result)]}
    return executor


def replanner(state):
    d = replanner_llm.invoke([SystemMessage(
        f"Original request: {state['messages'][-1].content}\n"
        f"Plan: {state['plan']}\nCompleted: {state['past_steps']}\n"
        "If the request is fully answered, set done=true and write final_answer: one answer that covers "
        "every part of the request and keeps source citations such as [withdrawal.md]. "
        "Otherwise list ONLY the remaining steps.")])
    if d.done or not d.remaining_steps:      # also stop when the model forgot to list more steps
        answer = d.final_answer or "\n\n".join(f"{s}\n{r}" for s, r in state["past_steps"])
        return {"plan": [], "messages": [AIMessage(answer)]}
    return {"plan": d.remaining_steps}


def should_continue(state) -> str:
    return "executor" if state["plan"] else "__end__"


def build_plan_graph(react_graph):
    """planner -> executor -> replanner -> (executor | END). Own fresh state on every call (no checkpointer)."""
    builder = StateGraph(State)
    builder.add_node("planner", planner)
    builder.add_node("executor", make_executor(react_graph))
    builder.add_node("replanner", replanner)
    builder.add_edge(START, "planner")
    builder.add_edge("planner", "executor")
    builder.add_edge("executor", "replanner")
    builder.add_conditional_edges("replanner", should_continue)
    return builder.compile(checkpointer=False)


def make_plan_node(plan_graph, limit=40):
    """The node of the big graph that runs the whole plan-execute sub-flow and returns only the final answer.
    The sub-flow is invoked on its own, so past_steps (operator.add) starts empty for every request."""
    def plan_execute(state):
        try:
            out = plan_graph.invoke({"messages": recent_messages(state), "profile": state.get("profile") or {}},
                                    {"recursion_limit": limit})
        except GraphRecursionError:
            return {"messages": [AIMessage("I could not finish the whole plan within my step budget.")]}
        return {"messages": [out["messages"][-1]]}
    return plan_execute
