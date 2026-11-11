"""Stage 8 experiment: no RAG vs workflow RAG vs agentic RAG on 15 labelled policy questions (+3 without an answer),
then the effect of chunk size (400 / 800 / 1600) on retrieval."""
import sys, os, json, re, uuid
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from pydantic import BaseModel
from langchain_core.callbacks import UsageMetadataCallbackHandler
from langchain_core.messages import HumanMessage, SystemMessage, ToolMessage
from langgraph.errors import GraphRecursionError
from app.llm import model
from app.graph import build_stage8_graph
from app.state import Context
from app.rag import retrieve_docs

QUESTIONS = [json.loads(l) for l in open(os.path.join(HERE, "policy_questions.jsonl"), encoding="utf-8")]
UNKNOWN = ["do not know", "don't know", "cannot find", "can't find", "not contain", "no information",
           "not mentioned", "not specified", "unable to find", "couldn't find", "not found", "not covered",
           "not available", "no specific", "do not have"]


class Verdict(BaseModel):
    supported: bool
    unsupported_claims: list[str]


judge = model.with_structured_output(Verdict)


def norm(s):
    return s.replace("’", "'").lower()


def grounded(answer, passages):
    r = judge.invoke([SystemMessage(
        "You check an answer against source passages. supported = true only if every factual claim in the "
        "answer is stated in the passages. An answer that only says it does not know has no claims and is supported."),
        HumanMessage(f"PASSAGES:\n{passages or '(none)'}\n\nANSWER:\n{answer}")])
    return r.supported


def run(graph, question):
    cb = UsageMetadataCallbackHandler()
    cfg = {"recursion_limit": 12, "callbacks": [cb], "configurable": {"thread_id": str(uuid.uuid4())}}
    try:
        out = graph.invoke({"messages": [HumanMessage(question)]}, cfg, context=Context(user_id="exp"))
    except GraphRecursionError:
        return "(step budget)", "", set(), False, 0
    answer = out["messages"][-1].content
    passages, called = "", False
    if out.get("retrieved_docs"):
        passages = "\n\n".join(f"[{d['source']}] {d['text']}" for d in out["retrieved_docs"])
    tool_msgs = [m for m in out["messages"] if isinstance(m, ToolMessage) and m.name == "search_policies"]
    if tool_msgs:
        called = True
        passages += "\n\n".join(m.content if isinstance(m.content, str) else json.dumps(m.content) for m in tool_msgs)
    sources = set(re.findall(r"[\w]+\.md", passages))
    tokens = sum(v.get("total_tokens", 0) for v in cb.usage_metadata.values())
    return answer, passages, sources, called, tokens


VERSIONS = {"No RAG": build_stage8_graph(policy_route="none"),
            "Workflow RAG": build_stage8_graph(policy_route="workflow"),
            "Agentic RAG": build_stage8_graph(policy_route="agentic")}
out = ["# Stage 8 experiment\n",
       "Corpus: 14 sample policy files in `data/policies/` (written for this project, not official rules). "
       "Questions: 15 with a known source file and fact, plus 3 whose answer is not in the corpus "
       "(`eval/policy_questions.jsonl`). Groundedness is judged by the same chat model (gpt-4.1-mini) "
       "against the passages the version actually saw, so it is a rough check, not a human judgement.\n"]

summary, detail = {}, {}
for name, graph in VERSIONS.items():
    s = dict(fact=0, hit=0, cite=0, ground=0, tool=0, none_ok=0, n_ans=0, n_none=0, tokens=0)
    rows = []
    for q in QUESTIONS:
        answer, passages, sources, called, tokens = run(graph, q["q"])
        s["tokens"] += tokens
        if q["kind"] == "answerable":
            s["n_ans"] += 1
            fact = any(f.lower() in norm(answer) for f in q["facts"])
            hit = q["source"] in sources
            cite = f"[{q['source']}]" in answer
            ground = grounded(answer, passages) if name != "No RAG" else False
            s["fact"] += fact; s["hit"] += hit; s["cite"] += cite; s["ground"] += ground; s["tool"] += called
            rows.append((q["q"], fact, hit, cite, ground, called))
        else:
            s["n_none"] += 1
            ok = any(p in norm(answer) for p in UNKNOWN) and not re.search(r"\[[\w]+\.md\]", answer)
            s["none_ok"] += ok
            rows.append((q["q"], f"says unknown: {ok}", "", "", "", called))
    summary[name], detail[name] = s, rows
    print(name, s, flush=True)

n = 15
out += ["## A. Three versions\n",
        "| | No RAG | Workflow RAG | Agentic RAG |", "|---|---|---|---|"]
def row(label, key, denom, fmt="{}/{}"):
    return f"| {label} | " + " | ".join(fmt.format(summary[v][key], denom) for v in VERSIONS) + " |"
out += [row("Correct fact in answer", "fact", n),
        row("Retrieval hit (right source seen)", "hit", n),
        row("Citation correct ([file.md] of the right source)", "cite", n),
        row("Grounded (judge: every claim supported)", "ground", n),
        row("Called the search tool", "tool", n),
        row("Says it does not know (3 unanswerable)", "none_ok", 3),
        "| Total tokens, 18 questions | " + " | ".join(str(summary[v]["tokens"]) for v in VERSIONS) + " |",
        "| Tokens per question | " + " | ".join(str(round(summary[v]["tokens"] / 18)) for v in VERSIONS) + " |",
        "", "Tokens include the classifier, the agent or answer calls and the `remember` node of every run; "
        "embedding calls are not counted. Groundedness for No RAG is 0 by definition: it has no sources.\n"]

out.append("### Per question (fact / hit / cite / grounded / tool called)\n")
for name, rows in detail.items():
    out.append(f"**{name}**\n")
    out.append("| Question | Fact | Hit | Cite | Grounded | Tool |\n|---|---|---|---|---|---|")
    for r in rows:
        out.append("| " + " | ".join(str(x) for x in r) + " |")
    out.append("")

# ---- B. chunk size (retrieval only, k=4) ----------------------------------
out.append("## B. Chunk size (retrieval only, top 4)\n")
out.append("| Chunk size / overlap | Chunks | Hit rate (right source in top 4) | Fact text in top 4 | Distinct sources in top 4 |")
out.append("|---|---|---|---|---|")
from app.rag import load_chunks
answerable = [q for q in QUESTIONS if q["kind"] == "answerable"]
for size, overlap in [(400, 75), (800, 150), (1600, 300)]:
    hits = facts = distinct = 0
    for q in answerable:
        res = retrieve_docs(q["q"], k=4, size=size, overlap=overlap)
        srcs = [r["source"] for r in res]
        text = norm(" ".join(r["text"] for r in res))
        hits += q["source"] in srcs
        facts += any(f.lower() in text for f in q["facts"])
        distinct += len(set(srcs))
    out.append(f"| {size} / {overlap} | {len(load_chunks(size=size, overlap=overlap))} | {hits}/15 | {facts}/15 | {distinct / 15:.1f} |")
out.append("")
text = "\n".join(out)
print(text)
open(os.path.join(HERE, "stage8_results.md"), "w", encoding="utf-8").write(text)
print("Saved eval/stage8_results.md")
