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
    reply = model.invoke([SystemMessage(system)] + recent_messages(state))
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
        "If a tool finds nothing, say so.")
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
