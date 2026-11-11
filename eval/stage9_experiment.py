"""Stage 9 experiment: 8 multi-part requests, plain ReAct loop (Stage 5 agent with all tools) vs plan-execute-replan."""
import sys, os, json, time
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from langchain_core.callbacks import UsageMetadataCallbackHandler, BaseCallbackHandler
from langchain_core.messages import HumanMessage
from langgraph.errors import GraphRecursionError
from app.graph import build_agent_graph
from app.planning import build_plan_graph

REQS = [json.loads(l) for l in open(os.path.join(HERE, "policy_requests9.jsonl"), encoding="utf-8")]


class Counter(BaseCallbackHandler):
    def __init__(self):
        self.tools = 0
        self.llm = 0

    def on_tool_start(self, *a, **k):
        self.tools += 1

    def on_chat_model_start(self, *a, **k):
        self.llm += 1


def run(kind, q):
    plain = kind == "plain"
    graph = build_agent_graph() if plain else build_plan_graph(build_agent_graph())
    usage, counter = UsageMetadataCallbackHandler(), Counter()
    cfg = {"recursion_limit": 40, "callbacks": [usage, counter]}
    start = time.perf_counter()
    steps = 0
    try:
        out = graph.invoke({"messages": [HumanMessage(q)]} if plain else {"messages": [HumanMessage(q)], "profile": {}}, cfg)
        answer = out["messages"][-1].content
        steps = len(out.get("past_steps", []))
    except GraphRecursionError:
        answer = "(step budget)"
    secs = time.perf_counter() - start
    tokens = sum(v.get("total_tokens", 0) for v in usage.usage_metadata.values())
    return answer, counter.tools, counter.llm, tokens, secs, steps


res = {"plain": [], "plan": []}
for r in REQS:
    for kind in res:
        answer, tools, llm, tokens, secs, steps = run(kind, r["q"])
        found = [any(alt.lower() in answer.lower() for alt in part) for part in r["parts"]]
        res[kind].append(dict(found=found, tools=tools, llm=llm, tokens=tokens, secs=secs, steps=steps, answer=answer))
        print(kind, r["q"][:50], found, tools, llm, tokens, round(secs, 1), flush=True)

out = ["# Stage 9 experiment\n",
       "8 requests (`eval/policy_requests9.jsonl`): 6 long multi-part ones and 2 short two-part ones. "
       "Compared: the plain ReAct loop (agent <-> tools, all 7 tools, no classifier) and the plan-execute-replan "
       "sub-flow, which uses the same agent for each step. A part counts as answered when one of its expected "
       "keywords appears in the final answer, so this is a rough check; I did not read every answer in full. "
       "Tool calls, model calls and tokens are counted over the whole run, including the planner, the "
       "replanner and the inner agent runs.\n",
       "## Per request\n",
       "| # | Kind | Parts answered (plain / plan) | Tool calls (plain / plan) | Model calls (plain / plan) | Tokens (plain / plan) | Seconds (plain / plan) | Steps executed |",
       "|---|---|---|---|---|---|---|---|"]
for i, r in enumerate(REQS):
    a, b = res["plain"][i], res["plan"][i]
    n = len(r["parts"])
    out.append(f"| {i+1} | {r['kind']} | {sum(a['found'])}/{n} / {sum(b['found'])}/{n} | {a['tools']} / {b['tools']} | "
               f"{a['llm']} / {b['llm']} | {a['tokens']} / {b['tokens']} | {a['secs']:.1f} / {b['secs']:.1f} | {b['steps']} |")


def tot(kind, key, kindfilter=None):
    return sum(x[key] for x, r in zip(res[kind], REQS) if kindfilter in (None, r["kind"]))


def complete(kind, kindfilter=None):
    return sum(all(x["found"]) for x, r in zip(res[kind], REQS) if kindfilter in (None, r["kind"]))


out += ["", "## Totals\n", "| | Plain loop | Plan-execute-replan |", "|---|---|---|"]
for label, f, n in [("All 8", None, 8), ("6 long", "long", 6), ("2 short", "short", 2)]:
    out.append(f"| Requests fully answered, {label} | {complete('plain', f)}/{n} | {complete('plan', f)}/{n} |")
out += [f"| Parts answered | {sum(sum(x['found']) for x in res['plain'])}/{sum(len(r['parts']) for r in REQS)} | "
        f"{sum(sum(x['found']) for x in res['plan'])}/{sum(len(r['parts']) for r in REQS)} |"]
for label, key in [("Tool calls", "tools"), ("Model calls", "llm"), ("Tokens", "tokens")]:
    out.append(f"| {label} (all 8) | {tot('plain', key)} | {tot('plan', key)} |")
    out.append(f"| {label} (2 short) | {tot('plain', key, 'short')} | {tot('plan', key, 'short')} |")
out.append(f"| Seconds (all 8) | {tot('plain', 'secs'):.0f} | {tot('plan', 'secs'):.0f} |")
out.append(f"| Seconds (2 short) | {tot('plain', 'secs', 'short'):.0f} | {tot('plan', 'secs', 'short'):.0f} |")
out.append("\n## Final answers (for reading)\n")
for i, r in enumerate(REQS):
    out.append(f"### {i+1}. {r['q']}\n")
    out.append(f"**Plain loop:** {res['plain'][i]['answer']}\n")
    out.append(f"**Plan-execute-replan:** {res['plan'][i]['answer']}\n")
text = "\n".join(out)
print(text)
open(os.path.join(HERE, "stage9_results.md"), "w", encoding="utf-8").write(text)
print("Saved eval/stage9_results.md")
