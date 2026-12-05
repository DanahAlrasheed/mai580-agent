from langgraph.graph import StateGraph, START, END
from app.state import State
from app.state import Context
from app.planning import build_plan_graph, make_plan_node
from app.nodes import (make_agent11, direct_answer14, grounded_answer14, final_answer14, final_answer11, agent11, route_after_agent, approval, TOOLS11, classify_complexity, route_by_complexity, direct_answer, classify9, classify8, retrieve, grounded_answer, agent8, TOOLS8,
                       load_profile, remember, call_model, analyze, generate, review, classify, route_by_intent,
                       answer_search, answer_paper, answer_citation, answer_general,
                       agent, final_answer)
from app.tools import TOOLS, STAFF_TOOLS
from app.guards import (input_guard, route_after_input_guard, refuse, tool_authorization, route_after_authorization,
                        route_after_agent_guarded, give_up, make_guarded_tools, output_guard, SECURITY_RULES)
from app import config as cfgmod
from app.reflection import validate, route_after_validate, add_critique, abstain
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


def _stage14_agent_and_tools(guards, staff_tool):
    """Stage 14: the agent and tool node for the guarded / staff-tool variants.
    guards=True adds the security rules to the prompt and wraps tool results as untrusted data.
    staff_tool=True also gives the model the staff-only export tool (the attack experiment needs it to exist)."""
    tools = TOOLS11 + (STAFF_TOOLS if staff_tool else [])
    agent_fn = make_agent11(tools, SECURITY_RULES if guards else "")
    tool_node = make_guarded_tools(tools) if guards else ToolNode(tools)
    return agent_fn, tool_node


def _add_authorization(builder):
    """Stage 14: agent -> tool_authorization -> (tools | approval | agent | give_up). Replaces route_after_agent."""
    builder.add_node("tool_authorization", tool_authorization)
    builder.add_node("give_up", give_up)
    builder.add_conditional_edges("agent", route_after_agent_guarded,
                                  {"tool_authorization": "tool_authorization", "__end__": END})
    builder.add_conditional_edges("tool_authorization", route_after_authorization,
                                  {"approval": "approval", "tools": "tools", "agent": "agent", "give_up": "give_up"})
    builder.add_edge("give_up", END)


def build_agent_graph(inherit_checkpoints=False, with_approval=False, guards=False, staff_tool=False):
    """The Stage 5 ReAct loop (agent <-> tools) with all tools, no classifier, no memory.
    Default checkpointer=False: when it runs inside the planner's executor it must not share the parent's
    checkpoints. With inherit_checkpoints=True it is used directly as a node and shares the parent's
    checkpointer (Stage 11 needs that for human approval inside the loop)."""
    builder = StateGraph(State)
    if with_approval:       # Stage 11: the loop can also save to the reading list, but only after a human approves
        if guards or staff_tool:
            agent_fn, tool_node = _stage14_agent_and_tools(guards, staff_tool)
        else:
            agent_fn, tool_node = agent11, ToolNode(TOOLS11)
        builder.add_node("agent", agent_fn)
        builder.add_node("tools", tool_node)
        builder.add_node("approval", approval, destinations=("tools", "agent"))
        builder.add_edge(START, "agent")
        if guards:          # Stage 14: every tool call goes through tool_authorization first
            _add_authorization(builder)
        else:
            builder.add_conditional_edges("agent", route_after_agent,
                                          {"approval": "approval", "tools": "tools", "__end__": END})
    else:
        builder.add_node("agent", agent8)
        builder.add_node("tools", ToolNode(TOOLS8))
        builder.add_edge(START, "agent")
        builder.add_conditional_edges("agent", tools_condition)
    builder.add_edge("tools", "agent")
    return builder.compile() if inherit_checkpoints else builder.compile(checkpointer=False)


def build_direct_graph():
    """Architecture 1: direct LLM. One node, no tools, no documents."""
    builder = StateGraph(State)
    builder.add_node("direct_answer", direct_answer)
    builder.add_edge(START, "direct_answer")
    builder.add_edge("direct_answer", END)
    return builder.compile()


def build_workflow_graph(with_approval=False, guards=False, staff_tool=False):
    """Architecture 2: fixed workflow, no loop. Classify the intent, then one fixed path:
    paper intents -> agent -> (one round of tools) -> final_answer; policy -> retrieve -> grounded_answer;
    anything else -> answer_general. The number of model calls is bounded by the shape of the graph.
    Compiled without a checkpointer argument, so it inherits the parent's when used as a node."""
    builder = StateGraph(State)
    builder.add_node("classify", classify8)
    if with_approval and (guards or staff_tool):
        agent_fn, tool_node = _stage14_agent_and_tools(guards, staff_tool)
    else:
        agent_fn, tool_node = (agent11, ToolNode(TOOLS11)) if with_approval else (agent8, ToolNode(TOOLS8))
    builder.add_node("agent", agent_fn)
    builder.add_node("tools", tool_node)
    builder.add_node("final_answer", final_answer14 if guards else (final_answer11 if with_approval else final_answer))
    builder.add_node("retrieve", retrieve)
    builder.add_node("grounded_answer", grounded_answer14 if guards else grounded_answer)
    builder.add_node("answer_general", answer_general)
    builder.add_edge(START, "classify")
    builder.add_conditional_edges(
        "classify",
        route_by_intent,
        {"find_papers": "agent", "paper_details": "agent", "citation": "agent",
         "policy": "retrieve", "reading_help": "answer_general", "other": "answer_general"},
    )
    if with_approval:       # Stage 11: a save goes through the approval node; a rejection sends the agent back once
        builder.add_node("approval", approval, destinations=("tools", "agent"))
        if guards:          # Stage 14
            _add_authorization(builder)
        else:
            builder.add_conditional_edges("agent", route_after_agent,
                                          {"approval": "approval", "tools": "tools", "__end__": END})
    else:
        builder.add_conditional_edges("agent", tools_condition)   # tool_calls -> "tools", else END
    builder.add_edge("tools", "final_answer")
    builder.add_edge("final_answer", END)
    builder.add_edge("retrieve", "grounded_answer")
    builder.add_edge("grounded_answer", END)
    builder.add_edge("answer_general", END)
    return builder.compile()


def build_planner_node():
    """Architecture 4's complex branch: the Stage 9 plan-execute-replan sub-flow, as a node.
    It wraps a compiled graph and invokes it on its own instead of mounting it directly, so that
    past_steps (an add-reducer) starts empty for every request instead of growing across turns."""
    return make_plan_node(build_plan_graph(build_agent_graph()))


def build_hybrid_graph(checkpointer=None, store=None, complex_route="planner", memory=True, with_approval=False,
                       guards=False, staff_tool=False, input_check=True, reflection=False):
    """Architecture 4 (Stage 10): classify the complexity, then run the cheapest architecture that fits.
    START -> [load_profile] -> classify_complexity -> simple: direct_answer
                                                   -> predictable: workflow (compiled subgraph)
                                                   -> complex: planner (Stage 9)  [or agent_loop, see below]
          -> [remember] -> END
    complex_route="agent" sends complex requests to the plain ReAct loop instead of the planner
    (an extra variant for the experiment). memory=False drops load_profile/remember and the checkpointer, so
    the experiment compares only the architectures. with_approval=True (Stage 11) gives the workflow and the agent loop
    the write tool behind a human approval node; the planner stays read-only, because its inner agent runs in a
    nested call without a checkpointer and so cannot pause.
    Stage 14: guards=True wraps the system in input_guard / tool_authorization / output_guard (see app/guards.py);
    staff_tool=True gives the model the staff-only export tool, which only a staff role may call.
    input_check=False (with guards=True) removes input_guard only: the ablation that shows what the other layers do alone.
    Stage 15: reflection=True puts validate between the branches and the end: a supported answer goes on, an unsupported
    one goes back to the same branch with a critique (at most MAX_RETRIES times), and then the system abstains."""
    builder = StateGraph(State, context_schema=Context)
    builder.add_node("classify_complexity", classify_complexity)
    builder.add_node("direct_answer", direct_answer14 if guards else direct_answer)
    builder.add_node("workflow", build_workflow_graph(with_approval=with_approval, guards=guards, staff_tool=staff_tool))
    if complex_route == "planner":
        builder.add_node("planner", build_planner_node())
        complex_target = "planner"
    else:
        builder.add_node("agent_loop", build_agent_graph(inherit_checkpoints=True, with_approval=with_approval,
                                                         guards=guards, staff_tool=staff_tool))
        complex_target = "agent_loop"
    end = "remember" if memory else END
    first = "load_profile" if memory else "classify_complexity"
    if memory:
        builder.add_node("load_profile", load_profile)
        builder.add_node("remember", remember)
        builder.add_edge("load_profile", "classify_complexity")
        builder.add_edge("remember", END)
    if guards:          # Stage 14: START -> input_guard -> (blocked: refuse -> END | ok: the Stage 13 system) -> output_guard
        builder.add_node("output_guard", output_guard)
        if input_check:
            builder.add_node("input_guard", input_guard)
            builder.add_node("refuse", refuse)
            builder.add_edge(START, "input_guard")
            builder.add_conditional_edges("input_guard", route_after_input_guard, {"ok": first, "refuse": "refuse"})
            builder.add_edge("refuse", END)
        else:
            builder.add_edge(START, first)
        builder.add_edge("output_guard", end)
        end = "output_guard"
    else:
        builder.add_edge(START, first)
    branch_end = end
    if reflection:      # Stage 15: branches -> validate -> respond | add_critique -> same branch | abstain
        builder.add_node("validate", validate)
        builder.add_node("add_critique", add_critique)
        builder.add_node("abstain", abstain)
        builder.add_conditional_edges("validate", route_after_validate,
                                      {"respond": end, "add_critique": "add_critique", "abstain": "abstain"})
        builder.add_conditional_edges("add_critique", route_by_complexity,
                                      {"simple": "direct_answer", "predictable": "workflow", "complex": complex_target})
        builder.add_edge("abstain", end)
        branch_end = "validate"
    builder.add_conditional_edges(
        "classify_complexity",
        route_by_complexity,
        {"simple": "direct_answer", "predictable": "workflow", "complex": complex_target},
    )
    for name in ("direct_answer", "workflow", complex_target):
        builder.add_edge(name, branch_end)
    if memory:
        return builder.compile(checkpointer=checkpointer or InMemorySaver(), store=store or InMemoryStore())
    return builder.compile()


def build_graph(checkpointer=None, store=None, config=None):
    """The system: the hybrid architecture with memory, human approval, the Stage 14 guardrails and the Stage 15
    reflection loop (used by run.py). Stage 16: it reads its prompts and settings from a versioned configuration file:
    `config` (a dict) if given, otherwise the version that config/active.json names. The configuration is activated for
    the process (see app/config.py).
    Complex requests go to the plain ReAct loop, not the planner: Stage 10 showed the planner losing to the loop,
    and the loop is where a write can pause for approval."""
    cfgmod.activate(config if config is not None else cfgmod.load_active())
    return build_hybrid_graph(checkpointer=checkpointer, store=store, complex_route="agent", with_approval=True,
                              guards=True, staff_tool=True, reflection=True)


def build_stage9_graph(checkpointer=None, store=None, policy_route="workflow", planning_route="plan"):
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
