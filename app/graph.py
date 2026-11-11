from langgraph.graph import StateGraph, START, END
from app.state import State
from app.state import Context
from app.planning import build_plan_graph, make_plan_node
from app.nodes import (classify9, classify8, retrieve, grounded_answer, agent8, TOOLS8,
                       load_profile, remember, call_model, analyze, generate, review, classify, route_by_intent,
                       answer_search, answer_paper, answer_citation, answer_general,
                       agent, final_answer)
from app.tools import TOOLS
from langchain_core.messages import AIMessage
from langgraph.errors import GraphRecursionError
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.store.memory import InMemoryStore
from langgraph.prebuilt import ToolNode, tools_condition


def build_stage1_graph():
    """Stage 1: one LLM node. Kept so the Stage 2 experiment can compare against it."""
    builder = StateGraph(State)
    builder.add_node("model", call_model)
    builder.add_edge(START, "model")
    builder.add_edge("model", END)
    return builder.compile()


def build_stage2_graph():
    """Stage 2: fixed sequential workflow START -> analyze -> generate -> review -> END."""
    builder = StateGraph(State)
    builder.add_node("analyze", analyze)
    builder.add_node("generate", generate)
    builder.add_node("review", review)
    builder.add_edge(START, "analyze")
    builder.add_edge("analyze", "generate")
    builder.add_edge("generate", "review")
    builder.add_edge("review", END)
    return builder.compile()


def build_stage3_graph():
    """Stage 3: classify the request, then route to one answer node per intent."""
    builder = StateGraph(State)
    builder.add_node("classify", classify)
    builder.add_node("answer_search", answer_search)
    builder.add_node("answer_paper", answer_paper)
    builder.add_node("answer_citation", answer_citation)
    builder.add_node("answer_general", answer_general)
    builder.add_edge(START, "classify")
    builder.add_conditional_edges(
        "classify",
        route_by_intent,
        {"find_papers": "answer_search", "paper_details": "answer_paper",
         "citation": "answer_citation", "reading_help": "answer_general",
         "other": "answer_general"},
    )
    for name in ("answer_search", "answer_paper", "answer_citation", "answer_general"):
        builder.add_edge(name, END)
    return builder.compile()


def build_stage4_graph():
    """Stage 4: the router sends research intents to a tool branch (one round of tools)."""
    builder = StateGraph(State)
    builder.add_node("classify", classify)
    builder.add_node("agent", agent)
    builder.add_node("tools", ToolNode(TOOLS))
    builder.add_node("final_answer", final_answer)
    builder.add_node("answer_general", answer_general)
    builder.add_edge(START, "classify")
    builder.add_conditional_edges(
        "classify",
        route_by_intent,
        {"find_papers": "agent", "paper_details": "agent", "citation": "agent",
         "reading_help": "answer_general", "other": "answer_general"},
    )
    builder.add_conditional_edges("agent", tools_condition)   # -> "tools" or END
    builder.add_edge("tools", "final_answer")
    builder.add_edge("final_answer", END)
    builder.add_edge("answer_general", END)
    return builder.compile()


def _react_builder():
    """The Stage 5 ReAct graph (classify -> agent <-> tools, or answer_general), not yet compiled."""
    builder = StateGraph(State)
    builder.add_node("classify", classify)
    builder.add_node("agent", agent)
    builder.add_node("tools", ToolNode(TOOLS))
    builder.add_node("answer_general", answer_general)
    builder.add_edge(START, "classify")
    builder.add_conditional_edges(
        "classify",
        route_by_intent,
        {"find_papers": "agent", "paper_details": "agent", "citation": "agent",
         "reading_help": "answer_general", "other": "answer_general"},
    )
    builder.add_conditional_edges("agent", tools_condition)   # tool_calls -> "tools", else END
    builder.add_edge("tools", "agent")                        # closes the loop
    builder.add_edge("answer_general", END)
    return builder


def build_stage5_graph():
    """Stage 5: ReAct loop, no memory (every call starts from an empty state)."""
    return _react_builder().compile()


def build_stage6_graph(checkpointer=None):
    """Stage 6: the same graph with short-term memory. Every call needs a thread_id in the config."""
    return _react_builder().compile(checkpointer=checkpointer or InMemorySaver())


def build_stage7_graph(checkpointer=None, store=None):
    """Stage 7: Stage 6 plus long-term memory.
    START -> load_profile -> classify -> (agent <-> tools | answer_general) -> remember -> END
    Every call needs a thread_id in the config and context=Context(user_id=...)."""
    builder = StateGraph(State, context_schema=Context)
    builder.add_node("load_profile", load_profile)
    builder.add_node("classify", classify)
    builder.add_node("agent", agent)
    builder.add_node("tools", ToolNode(TOOLS))
    builder.add_node("answer_general", answer_general)
    builder.add_node("remember", remember)
    builder.add_edge(START, "load_profile")
    builder.add_edge("load_profile", "classify")
    builder.add_conditional_edges(
        "classify",
        route_by_intent,
        {"find_papers": "agent", "paper_details": "agent", "citation": "agent",
         "reading_help": "answer_general", "other": "answer_general"},
    )
    builder.add_conditional_edges("agent", tools_condition, {"tools": "tools", END: "remember"})
    builder.add_edge("tools", "agent")
    builder.add_edge("answer_general", "remember")
    builder.add_edge("remember", END)
    return builder.compile(checkpointer=checkpointer or InMemorySaver(), store=store or InMemoryStore())


def build_stage8_graph(checkpointer=None, store=None, policy_route="workflow"):
    """Stage 8: Stage 7 plus retrieval over the policy documents.
    policy_route="workflow": policy -> retrieve -> grounded_answer (always retrieves, one extra step)
    policy_route="agentic":  policy -> agent, which decides whether to call search_policies
    policy_route="none":     policy -> answer_general (no retrieval; the baseline for the experiment)
    In all modes the agent also has the search_policies tool, except "none" which has no policy route."""
    builder = StateGraph(State, context_schema=Context)
    builder.add_node("load_profile", load_profile)
    builder.add_node("classify", classify8)
    builder.add_node("agent", agent8)
    builder.add_node("tools", ToolNode(TOOLS8))
    builder.add_node("retrieve", retrieve)
    builder.add_node("grounded_answer", grounded_answer)
    builder.add_node("answer_general", answer_general)
    builder.add_node("remember", remember)
    builder.add_edge(START, "load_profile")
    builder.add_edge("load_profile", "classify")
    policy_target = {"workflow": "retrieve", "agentic": "agent", "none": "answer_general"}[policy_route]
    builder.add_conditional_edges(
        "classify",
        route_by_intent,
        {"find_papers": "agent", "paper_details": "agent", "citation": "agent",
         "policy": policy_target, "reading_help": "answer_general", "other": "answer_general"},
    )
    builder.add_conditional_edges("agent", tools_condition, {"tools": "tools", END: "remember"})
    builder.add_edge("tools", "agent")
    builder.add_edge("retrieve", "grounded_answer")
    builder.add_edge("grounded_answer", "remember")
    builder.add_edge("answer_general", "remember")
    builder.add_edge("remember", END)
    return builder.compile(checkpointer=checkpointer or InMemorySaver(), store=store or InMemoryStore())


def build_agent_graph():
    """The Stage 5 ReAct loop (agent <-> tools) with all tools, no classifier, no memory.
    checkpointer=False: when it runs inside the executor it must not share the parent's checkpoints."""
    builder = StateGraph(State)
    builder.add_node("agent", agent8)
    builder.add_node("tools", ToolNode(TOOLS8))
    builder.add_edge(START, "agent")
    builder.add_conditional_edges("agent", tools_condition)
    builder.add_edge("tools", "agent")
    return builder.compile(checkpointer=False)


def build_graph(checkpointer=None, store=None, policy_route="workflow", planning_route="plan"):
    """Stage 9: Stage 8 plus a planner for long requests.
    planning_route="plan":  planning -> plan_execute (planner -> executor -> replanner loop)
    planning_route="agent": planning -> agent (the plain ReAct loop; the baseline)"""
    builder = StateGraph(State, context_schema=Context)
    builder.add_node("load_profile", load_profile)
    builder.add_node("classify", classify9)
    builder.add_node("agent", agent8)
    builder.add_node("tools", ToolNode(TOOLS8))
    builder.add_node("retrieve", retrieve)
    builder.add_node("grounded_answer", grounded_answer)
    builder.add_node("plan_execute", make_plan_node(build_plan_graph(build_agent_graph())))
    builder.add_node("answer_general", answer_general)
    builder.add_node("remember", remember)
    builder.add_edge(START, "load_profile")
    builder.add_edge("load_profile", "classify")
    policy_target = {"workflow": "retrieve", "agentic": "agent", "none": "answer_general"}[policy_route]
    planning_target = {"plan": "plan_execute", "agent": "agent"}[planning_route]
    builder.add_conditional_edges(
        "classify",
        route_by_intent,
        {"find_papers": "agent", "paper_details": "agent", "citation": "agent",
         "policy": policy_target, "planning": planning_target,
         "reading_help": "answer_general", "other": "answer_general"},
    )
    builder.add_conditional_edges("agent", tools_condition, {"tools": "tools", END: "remember"})
    builder.add_edge("tools", "agent")
    builder.add_edge("retrieve", "grounded_answer")
    builder.add_edge("grounded_answer", "remember")
    builder.add_edge("plan_execute", "remember")
    builder.add_edge("answer_general", "remember")
    builder.add_edge("remember", END)
    return builder.compile(checkpointer=checkpointer or InMemorySaver(), store=store or InMemoryStore())


def run_with_budget(graph, inputs, limit=12, config=None, context=None):
    """Invoke with a step budget; return a polite message instead of crashing when it runs out."""
    try:
        return graph.invoke(inputs, {**(config or {}), "recursion_limit": limit}, context=context)
    except GraphRecursionError:
        return {"messages": [AIMessage("I could not finish this request within my step budget.")]}
