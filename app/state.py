import operator
from dataclasses import dataclass
from typing import Annotated
from typing_extensions import TypedDict
from langchain_core.messages import AnyMessage
from langgraph.graph.message import add_messages


class State(TypedDict, total=False):
    messages: Annotated[list[AnyMessage], add_messages]   # Stage 1
    analysis: str   # Stage 2: what the user is really asking
    draft: str      # Stage 2: first answer before review
    intent: str     # Stage 3: label chosen by the classifier
    complexity: str  # Stage 10: simple | predictable | complex, chosen by the architecture router
    plan: list[str]                                          # Stage 9: steps still to do
    past_steps: Annotated[list[tuple[str, str]], operator.add]   # Stage 9: (step, result) pairs, appended
    retrieved_docs: list[dict]   # Stage 8: passages found in the policy documents
    profile: dict   # Stage 7: long-term facts about the user, loaded from the store
    safety_status: str   # Stage 14: ok | blocked | tool_denied, written by the guards
    evaluation_score: float   # Stage 15: 1.0 = the validator found every claim supported, 0.0 = it did not
    critique: list[str]       # Stage 15: the unsupported claims; shown to the agent on the retry
    retry_count: int          # Stage 15: how many retries this request has used (reset to 0 at the start of a request)
    # later stages add fields here — never create a second state class


@dataclass
class Context:
    """Run-time context (Stage 7). Set by the app after login, never by the model."""
    user_id: str
    role: str = "student"      # Stage 14: decides which tools the user may call; set by the app, never by the model
