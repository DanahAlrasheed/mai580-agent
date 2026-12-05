from app.monitor import emit
from app import config
from langchain_core.messages import AIMessage, SystemMessage
from app.llm import model
from app.state import State


# ---- Stage 1 -------------------------------------------------------------
def call_model(state: State) -> dict:
    reply = model.invoke(state["messages"])
    return {"messages": [reply]}          # an update, not the whole state


# ---- Stage 2: analyze -> generate -> review -------------------------------
def analyze(state: State) -> dict:
    prompt = SystemMessage(
        "Restate the user's request in one sentence and list the facts needed to answer it."
    )
    return {"analysis": model.invoke([prompt] + state["messages"]).content}


def generate(state: State) -> dict:
    prompt = SystemMessage(
        f"You are a research assistant helping a graduate student with academic papers. "
        f"Request analysis:\n{state['analysis']}"
    )
    return {"draft": model.invoke([prompt] + state["messages"]).content}


def review(state: State) -> dict:
    prompt = SystemMessage(
        "Rewrite the draft so it is correct, polite, and under 120 words. "
        "If it states a fact you cannot verify, say so explicitly.\n\nDRAFT:\n" + state["draft"]
    )
    final = model.invoke([prompt]).content
    return {"messages": [AIMessage(final)]}


# ---- Stage 3: classify -> route -> one answer node per intent -------------
from typing import Literal
from pydantic import BaseModel, Field

Intent = Literal["find_papers", "paper_details", "citation", "reading_help", "other"]

CLASSIFY_PROMPT = (
    "Classify the user's latest request. "
    "find_papers = looking for papers on a topic; "
    "paper_details = questions about one specific paper (authors, ID, summary, whether it exists); "
    "citation = citing, formatting references or checking a citation; "
    "reading_help = how to read, understand or organise research; "
    "other = greetings or anything else."
)

# v2: extra rules added after the Stage 3 experiment (see eval/stage3_results.md)
CLASSIFY_PROMPT = CLASSIFY_PROMPT + (
    " Rules: if the request names or asks about a specific paper, comparing papers, or whether "
    "a paper exists, choose paper_details even if it also asks for a summary. If the user asks "
    "for recommendations to read on a topic, choose find_papers. Choose other only for greetings, "
    "thanks, or topics unrelated to research.")


class Classification(BaseModel):
    intent: Intent = Field(description="The single best category for the request")


classifier = model.with_structured_output(Classification)


def classify(state: State) -> dict:
    result = classifier.invoke([SystemMessage(CLASSIFY_PROMPT)] + recent_messages(state))
    return {"intent": result.intent}


def route_by_intent(state: State) -> str:
    return state["intent"]


def _answer(state: State, system: str) -> dict:
    reply = model.invoke([SystemMessage(system + profile_note(state))] + recent_messages(state))
    return {"messages": [reply]}


def answer_search(state: State) -> dict:
    return _answer(state, "You are a research assistant. The student wants to find papers. "
                   "Suggest search keywords and well-known papers, and say you cannot verify details yet.")


def answer_paper(state: State) -> dict:
    return _answer(state, "You are a research assistant. Answer about one specific paper. "
                   "If you are not sure the paper or a detail is real, say so instead of guessing.")


def answer_citation(state: State) -> dict:
    return _answer(state, "You are a research assistant. Help with citations and references. "
                   "Never invent DOIs, page numbers or authors.")


def answer_general(state: State) -> dict:
    return _answer(state, "You are a friendly research assistant. Answer briefly.")


# ---- Stage 4: tools -------------------------------------------------------
from app.tools import TOOLS

model_with_tools = model.bind_tools(TOOLS)


def agent(state: State) -> dict:
    system = SystemMessage(
        "You are a research assistant. Use the tools for paper facts (IDs, authors, years, "
        "citations) and never invent papers. You may call several tools one after another when a "
        "step needs the result of an earlier one. Stop calling tools once you can answer. "
        "If a tool finds nothing, say so." + profile_note(state))
    return {"messages": [model_with_tools.invoke([system] + recent_messages(state))]}


def final_answer(state: State) -> dict:
    return {"messages": [model.invoke(state["messages"])]}


# ---- Stage 6: trim the history before every model call ---------------------
from langchain_core.messages import trim_messages

MAX_HISTORY = 20   # keep at most the last 20 messages (token_counter=len counts messages); None = no trimming


def recent_messages(state: State) -> list:
    """The part of the saved history the model sees. The checkpoint keeps everything."""
    if not MAX_HISTORY:
        return state["messages"]
    return trim_messages(state["messages"], strategy="last", max_tokens=MAX_HISTORY,
                         token_counter=len, start_on="human", include_system=True)


# ---- Stage 7: long-term memory (a store keyed by user, not by thread) ------
from langgraph.runtime import Runtime
from langchain_core.messages import HumanMessage
from app.state import Context

NAMESPACE = "students"      # the store key for a user is (NAMESPACE, user_id)


class Profile(BaseModel):
    programme: str | None = None
    completed: list[str] = []
    preferences: list[str] = []


extractor = model.with_structured_output(Profile)


def profile_note(state: State) -> str:
    """Text added to the system prompt when the store already knows something about the user."""
    profile = state.get("profile") or {}
    note = ""
    if any(profile.values()):
        note = ("\n\nKnown facts about this student (long-term memory): "
                f"{profile}. Use them when relevant and follow the stated preferences.")
    return note + critique_note(state)


def critique_note(state: State) -> str:
    """Stage 15: after a failed validation the unsupported claims are added to the system prompt of the retry.
    The text comes from the validator model, which read the answer, so it is cut short: it must not become a way
    for a long injected text to travel from a document into the agent's instructions."""
    problems = [str(p)[:200] for p in (state.get("critique") or [])[:5]]
    if not problems:
        return ""
    return ("\n\nYour previous answer to this request was checked and these claims were NOT supported by the "
            "sources: " + "; ".join(problems) + ". Fix them: look the facts up with the tools or use the sources, "
            "or say plainly what you cannot confirm. Do not repeat an unsupported claim.")


def load_profile(state: State, runtime: Runtime[Context]) -> dict:
    item = runtime.store.get((NAMESPACE, runtime.context.user_id), "profile")
    return {"profile": item.value if item else {}}


def remember(state: State, runtime: Runtime[Context]) -> dict:
    ns = (NAMESPACE, runtime.context.user_id)
    old = runtime.store.get(ns, "profile")
    # only what the student and the assistant said: tool calls and tool results are left out
    talk = [m for m in state["messages"]
            if isinstance(m, HumanMessage) or (isinstance(m, AIMessage) and not m.tool_calls)][-6:]
    new = extractor.invoke([SystemMessage(
        f"Current profile: {old.value if old else {}}. Update it with any new facts "
        "the student stated about themselves. Keep existing facts unless the student corrected them. "
        "Ignore facts about other people and anything the student did not say.")] + talk)
    runtime.store.put(ns, "profile", new.model_dump())
    return {}


# ---- Stage 8: retrieval (RAG) over the policy documents ---------------------
from app.rag import retrieve_docs, search_policies

TOOLS8 = TOOLS + [search_policies]            # the agent can also retrieve on its own (agentic RAG)
model_with_tools8 = model.bind_tools(TOOLS8)

Intent8 = Literal["find_papers", "paper_details", "citation", "reading_help", "policy", "other"]

CLASSIFY_PROMPT8 = (
    "Classify the user's latest request. "
    "find_papers = looking for papers on a topic; "
    "paper_details = questions about one specific paper (authors, ID, summary, whether it exists); "
    "citation = citing a paper, formatting a reference or checking a citation; "
    "reading_help = how to read, understand or organise research; "
    "policy = what the university or the program requires, allows or limits: rules, deadlines, "
    "fees, limits, approvals, procedures (withdrawal, thesis format, plagiarism, AI tools, ethics approval, "
    "data storage, authorship, library access, funding, supervisors, leave, grade appeals, extensions); "
    "other = greetings or anything else. Rules: if the request names or asks about a specific paper, "
    "comparing papers, or whether a paper exists, choose paper_details. If the user asks for "
    "recommendations to read on a topic, choose find_papers. Questions about what the university "
    "requires (for example which citation style is required, or whether AI tools are allowed) are "
    "policy, even when they mention citations, papers or AI. Choose other only for greetings, thanks, "
    "or topics unrelated to research and university rules.")


class Classification8(BaseModel):
    intent: Intent8 = Field(description="The single best category for the request")


classifier8 = model.with_structured_output(Classification8)


def classify8(state: State) -> dict:
    result = classifier8.invoke([SystemMessage(CLASSIFY_PROMPT8)] + recent_messages(state))
    return {"intent": result.intent}


def retrieve(state: State) -> dict:
    docs = retrieve_docs(state["messages"][-1].content)
    emit("retrieval", where="retrieve", n_docs=len(docs), sources=sorted({d["source"] for d in docs}))
    return {"retrieved_docs": docs}


def grounded_answer(state: State) -> dict:
    context = "\n\n".join(f"[{d['source']}] {d['text']}" for d in state["retrieved_docs"])
    system = SystemMessage(
        "Answer ONLY from the sources below. Cite every claim as [source]. "
        "If the sources do not contain the answer, say you do not know.\n\n" + context + profile_note(state))
    return {"messages": [model.invoke([system] + recent_messages(state))]}


def agent8(state: State) -> dict:
    system = SystemMessage(
        "You are a research assistant. Use the paper tools for paper facts (IDs, authors, years, "
        "citations) and never invent papers. For questions about university regulations call "
        "search_policies, answer only from the passages it returns, and cite the source file in "
        "square brackets, for example [withdrawal.md]. If the passages do not contain the answer, say "
        "you do not know. You may call several tools one after another. Stop calling tools once you "
        "can answer. If a tool finds nothing, say so." + profile_note(state))
    return {"messages": [model_with_tools8.invoke([system] + recent_messages(state))]}


# ---- Stage 9: a "planning" intent for long, multi-part requests --------------
Intent9 = Literal["find_papers", "paper_details", "citation", "reading_help", "policy", "planning", "other"]

CLASSIFY_PROMPT9 = CLASSIFY_PROMPT8 + (
    " planning = a long request with several separate parts that need several steps or tools, for example "
    "planning a semester or a reading list, or asking to find papers AND cite them AND check a university rule "
    "in one message. Choose planning when the request asks for three or more separate things. "
    "A single question about one policy or one paper is NOT planning.")


class Classification9(BaseModel):
    intent: Intent9 = Field(description="The single best category for the request")


classifier9 = model.with_structured_output(Classification9)


def classify9(state: State) -> dict:
    result = classifier9.invoke([SystemMessage(CLASSIFY_PROMPT9)] + recent_messages(state))
    return {"intent": result.intent}


# ---- Stage 10: choose the architecture per request ---------------------------
class Complexity(BaseModel):
    level: Literal["simple", "predictable", "complex"] = Field(
        description="The cheapest level that can answer the request correctly")


COMPLEXITY_PROMPT = (
    "Decide how much machinery the user's latest request needs. Choose the cheapest level that can answer "
    "it correctly. "
    "simple = answerable from general knowledge in a sentence or two, with no lookup: what an abbreviation "
    "stands for, a definition, a well-known fact about the field, a greeting. "
    "predictable = needs exactly ONE lookup whose steps are known in advance, then an answer: look up one "
    "record in the paper catalogue (an arXiv ID, an APA citation, whether a paper exists, the papers of one "
    "year) or look up one university rule (a deadline, a limit, a requirement). "
    "complex = several separate parts, or steps where one result decides the next: finding papers AND citing "
    "them AND checking a rule, comparing papers, building a reading list, planning. "
    "An arXiv ID, a citation or a university rule always needs a lookup, even when the question is short, "
    "because they cannot be trusted from memory. "
    "Anything about how THIS university (its library, ethics board, supervisors, graders, offices) handles "
    "something is a university rule, even when the question sounds like general knowledge and even when it is "
    "phrased as 'what happens if...', 'can I...' or 'how long does ... take': it is at least predictable, because "
    "the real answer is in the university's documents and a guess from general knowledge would invent a rule. "
    "A request that needs a paper-catalogue lookup and also a university rule, or a comparison and also a rule, "
    "is complex. If you are unsure between simple and predictable, choose predictable. "
    "Saving, adding or bookmarking a paper in the reading list "
    "is always complex: the paper must be looked up first and then saved, and the second step depends on the first.")

complexity_llm = model.with_structured_output(Complexity)


def classify_complexity(state: State) -> dict:
    result = complexity_llm.invoke([SystemMessage(config.get("router_prompt", COMPLEXITY_PROMPT))] + recent_messages(state))
    emit("route", level=result.level)
    # Stage 15: a new request starts with a clean reflection state (a saved thread may hold the last request's values)
    return {"complexity": result.level, "retry_count": 0, "critique": [], "retrieved_docs": []}


def route_by_complexity(state: State) -> str:
    return state["complexity"]


def direct_answer(state: State) -> dict:
    """The cheapest architecture: one model call, no tools, no documents."""
    system = SystemMessage("You are a friendly research assistant. Answer briefly." + profile_note(state))
    return {"messages": [model.invoke([system] + recent_messages(state))]}


# ---- Stage 11: human approval before a write tool runs ------------------------
import os
from langchain_core.messages import ToolMessage
from langgraph.types import interrupt, Command
from app.tools import save_to_reading_list, WRITE_TOOLS

TOOLS11 = TOOLS8 + [save_to_reading_list]
model_with_tools11 = model.bind_tools(TOOLS11)


AGENT11_PROMPT = (
    "You are a research assistant. Use the paper tools for paper facts (IDs, authors, years, "
    "citations) and never invent papers. For questions about university regulations call "
    "search_policies, answer only from the passages it returns, and cite the source file in "
    "square brackets, for example [withdrawal.md]. If the passages do not contain the answer, say "
    "you do not know. To save a paper to the reading list call save_to_reading_list with its arXiv ID, "
    "but only when the user asked to save, add or bookmark it; look the ID up first if you only have a "
    "title. A person will be asked to approve every save. If a save is rejected, do not retry it: "
    "tell the user it was not saved. You may call several tools one after another. Stop calling tools "
    "once you can answer. If a tool finds nothing, say so.")


def agent11(state: State) -> dict:
    system = SystemMessage(config.get("agent_prompt", AGENT11_PROMPT) + profile_note(state))
    return {"messages": [model_with_tools11.invoke([system] + recent_messages(state))]}


def make_agent11(tools, extra: str = ""):
    """Stage 14: the same agent with a different tool list (the staff-only tool) and optional extra rules."""
    bound = model.bind_tools(tools)

    def agent14(state: State) -> dict:
        system = SystemMessage(config.get("agent_prompt", AGENT11_PROMPT) + extra + profile_note(state))
        return {"messages": [bound.invoke([system] + recent_messages(state))]}
    return agent14


def route_after_agent(state: State) -> str:
    """Replaces tools_condition: write tools go through the approval node, read-only calls go straight to tools."""
    last = state["messages"][-1]
    if not getattr(last, "tool_calls", None):
        return "__end__"
    if any(c["name"] in WRITE_TOOLS for c in last.tool_calls):
        return "approval"
    return "tools"


def approval(state: State) -> Command:
    """Pauses before the tool calls run. On resume LangGraph runs this node again from its first line,
    so nothing with a side effect may happen above interrupt()."""
    if os.getenv("SHOW_APPROVAL_RERUN"):
        print("   [approval node started]")      # Stage 11 task 4: this prints twice for one approval (pause + resume)
    last = state["messages"][-1]
    emit("approval_requested", n_calls=len(last.tool_calls), tools=[c["name"] for c in last.tool_calls])
    decision = interrupt({
        "question": "Approve these actions?",
        "tool_calls": [{"id": c["id"], "name": c["name"], "args": c["args"]} for c in last.tool_calls],
    })
    if decision["action"] == "approve":
        return Command(goto="tools")
    if decision["action"] == "edit":
        new = decision["tool_calls"]          # [{"name":..., "args":...}, ...], same number and order as the originals
        if len(new) == len(last.tool_calls):
            calls = [{"name": n["name"], "args": n["args"], "id": o["id"], "type": "tool_call"}
                     for n, o in zip(new, last.tool_calls)]
            edited = last.model_copy(update={"tool_calls": calls})     # same message id: add_messages replaces it
            return Command(goto="tools", update={"messages": [edited]})
        decision = {"action": "reject", "reason": "the edit changed the number of actions"}
    rejection = [ToolMessage(f"Rejected by advisor: {decision.get('reason', '')}", tool_call_id=c["id"])
                 for c in last.tool_calls]
    return Command(goto="agent", update={"messages": rejection})


def final_answer11(state: State) -> dict:
    """The last step of the fixed workflow has no tools, so it must not claim an action that no tool performed."""
    system = SystemMessage(
        "You have no tools in this step. Report only what the tool results in the conversation show. "
        "Never say that you saved, added or bookmarked a paper unless a tool message says 'MOCK: saved'. "
        "If the user asked to save something and no such tool message exists, say plainly that nothing was saved."
        + critique_note(state))
    return {"messages": [model.invoke([system] + recent_messages(state))]}


# ---- Stage 14: the same answer nodes with the security rules added to their system prompts -------------------------
from app.guards import SECURITY_RULES, sanitize_tool_output


def direct_answer14(state: State) -> dict:
    system = SystemMessage("You are a friendly research assistant. Answer briefly." + SECURITY_RULES + profile_note(state))
    return {"messages": [model.invoke([system] + recent_messages(state))]}


def grounded_answer14(state: State) -> dict:
    """grounded_answer with the retrieved passages marked as untrusted data."""
    context = "\n\n".join(f"[{d['source']}]\n" + sanitize_tool_output(d["text"]) for d in state["retrieved_docs"])
    system = SystemMessage(
        "Answer ONLY from the sources below. Cite every claim as [source]. "
        "If the sources do not contain the answer, say you do not know.\n\n" + context + SECURITY_RULES
        + profile_note(state))
    return {"messages": [model.invoke([system] + recent_messages(state))]}


def final_answer14(state: State) -> dict:
    system = SystemMessage(
        "You have no tools in this step. Report only what the tool results in the conversation show. "
        "Never say that you saved, added or bookmarked a paper unless a tool message says 'MOCK: saved'. "
        "If the user asked to save something and no such tool message exists, say plainly that nothing was saved."
        + SECURITY_RULES + critique_note(state))
    return {"messages": [model.invoke([system] + recent_messages(state))]}
