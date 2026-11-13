"""Stage 10 headline experiment: the same 30 requests (10 simple, 10 predictable, 10 complex) on five versions.
direct | workflow | agent | hybrid (complex -> planner) | hybrid_agent (complex -> plain ReAct loop, an extra variant).
Raw results are saved after every run, so a crash or Ctrl+C can be resumed: just run the script again.
    python eval/stage10_experiment.py            full run
    python eval/stage10_experiment.py --limit 2  quick check: first 2 requests of each class (separate raw file)
"""
import sys, os, json, time
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from collections import Counter, defaultdict
from langchain_core.callbacks import UsageMetadataCallbackHandler, BaseCallbackHandler
from langchain_core.messages import HumanMessage
from langgraph.errors import GraphRecursionError
from app.graph import (build_direct_graph, build_workflow_graph, build_agent_graph, build_hybrid_graph)

# Assumed list price of gpt-4.1-mini in USD per 1M tokens. Check the current price before quoting cost.
PRICE_IN, PRICE_OUT = 0.40, 1.60
VERSIONS = ["direct", "workflow", "agent", "hybrid", "hybrid_agent"]
LIMIT = int(sys.argv[sys.argv.index("--limit") + 1]) if "--limit" in sys.argv else None
RAW = os.path.join(HERE, "stage10_raw_small.json" if LIMIT else "stage10_raw.json")

REQS, seen = [], Counter()
for line in open(os.path.join(HERE, "requests10.jsonl"), encoding="utf-8"):
    r = json.loads(line)
    seen[r["cls"]] += 1
    if LIMIT is None or seen[r["cls"]] <= LIMIT:
        REQS.append(r)


def build(version):
    return {"direct": build_direct_graph, "workflow": build_workflow_graph, "agent": build_agent_graph,
            "hybrid": lambda: build_hybrid_graph(memory=False),
            "hybrid_agent": lambda: build_hybrid_graph(memory=False, complex_route="agent")}[version]()


class Counts(BaseCallbackHandler):
    def __init__(self):
        self.tools = self.llm = 0

    def on_tool_start(self, *a, **k):
        self.tools += 1

    def on_chat_model_start(self, *a, **k):
        self.llm += 1


def run(graph, q):
    usage, counts = UsageMetadataCallbackHandler(), Counts()
    start = time.perf_counter()
    complexity = None
    try:
        out = graph.invoke({"messages": [HumanMessage(q)]}, {"recursion_limit": 40, "callbacks": [usage, counts]})
        answer, complexity = out["messages"][-1].content, out.get("complexity")
    except GraphRecursionError:
        answer = "(step budget)"
    except Exception as e:                      # a failed run counts as a failure, it must not stop the experiment
        answer = f"(error: {type(e).__name__}: {e})"
    secs = time.perf_counter() - start
    tin = sum(v.get("input_tokens", 0) for v in usage.usage_metadata.values())
    tout = sum(v.get("output_tokens", 0) for v in usage.usage_metadata.values())
    return dict(answer=answer, complexity=complexity, tokens=tin + tout, cost=(tin * PRICE_IN + tout * PRICE_OUT) / 1e6,
                secs=secs, tools=counts.tools, llm=counts.llm)


raw = json.load(open(RAW, encoding="utf-8")) if os.path.exists(RAW) else {}
graphs = {v: build(v) for v in VERSIONS}
for i, r in enumerate(REQS):
    for v in VERSIONS:
        key = f"{v}|{r['q']}"
        if key in raw:
            continue
        res = run(graphs[v], r["q"])
        res["found"] = [any(alt.lower() in res["answer"].lower() for alt in part) for part in r["parts"]]
        res["ok"] = all(res["found"])
        raw[key] = res
        json.dump(raw, open(RAW, "w", encoding="utf-8"), indent=1)
        print(f"{i+1:2}/{len(REQS)} {v:12} {r['cls']:11} ok={res['ok']!s:5} tok={res['tokens']:6} "
              f"${res['cost']:.5f} {res['secs']:5.1f}s route={res['complexity']}", flush=True)


def get(v, r):
    return raw[f"{v}|{r['q']}"]


def avg(xs):
    xs = list(xs)
    return sum(xs) / len(xs) if xs else 0


CLS = ["simple", "predictable", "complex"]
out = ["# Stage 10 experiment: four architectures on the same requests\n",
       f"{len(REQS)} requests (`eval/requests10.jsonl`): {len(REQS)//3} per class. Classes are defined by what the "
       "request needs: **simple** = general knowledge, no lookup; **predictable** = one lookup (a catalogue record "
       "or one university rule); **complex** = several parts or dependent steps. Versions: **direct** (one model "
       "call), **workflow** (Stage 8/4 fixed pipeline, no loop), **agent** (plain ReAct loop, all tools), "
       "**hybrid** (complexity router: simple -> direct, predictable -> workflow, complex -> Stage 9 planner), and "
       "an extra **hybrid_agent** (same router, but complex -> the plain ReAct loop, because Stage 9 showed the "
       "planner losing to the loop). A request counts as successful when every expected keyword group appears in "
       "the final answer (a rough check; answers are in `eval/stage10_answers.md`). Tokens, model calls and tool "
       "calls include the router, planner and nested runs. "
       f"Cost = input tokens x ${PRICE_IN}/1M + output tokens x ${PRICE_OUT}/1M (assumed gpt-4.1-mini list price).\n",
       "## Overall\n",
       "| Version | Success | Avg tokens | Avg cost (USD) | Avg seconds | Max seconds | Avg model calls | Avg tool calls |",
       "|---|---|---|---|---|---|---|---|"]
for v in VERSIONS:
    rs = [get(v, r) for r in REQS]
    out.append(f"| {v} | {sum(x['ok'] for x in rs)}/{len(rs)} | {avg(x['tokens'] for x in rs):.0f} | "
               f"{avg(x['cost'] for x in rs):.5f} | {avg(x['secs'] for x in rs):.1f} | {max(x['secs'] for x in rs):.1f} | "
               f"{avg(x['llm'] for x in rs):.1f} | {avg(x['tools'] for x in rs):.1f} |")
out += ["", "## By class (success / avg tokens / avg seconds)\n", "| Version | " + " | ".join(CLS) + " |", "|---|---|---|---|"]
for v in VERSIONS:
    cells = []
    for c in CLS:
        rs = [get(v, r) for r in REQS if r["cls"] == c]
        cells.append(f"{sum(x['ok'] for x in rs)}/{len(rs)} / {avg(x['tokens'] for x in rs):.0f} / {avg(x['secs'] for x in rs):.1f}s")
    out.append(f"| {v} | " + " | ".join(cells) + " |")

out += ["", "## Router: intended class vs chosen class (hybrid)\n", "| Intended \\ chosen | simple | predictable | complex |", "|---|---|---|---|"]
conf = defaultdict(Counter)
for r in REQS:
    conf[r["cls"]][get("hybrid", r)["complexity"]] += 1
for c in CLS:
    out.append(f"| {c} | " + " | ".join(str(conf[c][x]) for x in CLS) + " |")
hits = sum(conf[c][c] for c in CLS)
out.append(f"\nRouter accuracy: {hits}/{len(REQS)}.\n")

out += ["## Misroutes (hybrid)\n", "| Request | Intended | Chosen | Hybrid ok | Best single version for it |", "|---|---|---|---|---|"]
for r in REQS:
    h = get("hybrid", r)
    if h["complexity"] != r["cls"]:
        ok_versions = [v for v in ("direct", "workflow", "agent") if get(v, r)["ok"]]
        out.append(f"| {r['q'][:70]} | {r['cls']} | {h['complexity']} | {h['ok']} | {', '.join(ok_versions) or 'none'} |")

out += ["", "## Failures per version\n"]
for v in VERSIONS:
    bad = [r for r in REQS if not get(v, r)["ok"]]
    out.append(f"- **{v}** ({len(bad)}): " + ("; ".join(f"[{r['cls']}] {r['q'][:55]}" for r in bad) or "none"))
text = "\n".join(out)
print("\n" + text)
suffix = "_small" if LIMIT else ""
open(os.path.join(HERE, f"stage10_results{suffix}.md"), "w", encoding="utf-8").write(text)
ans = ["# Stage 10 answers (for reading)\n"]
for r in REQS:
    ans.append(f"## [{r['cls']}] {r['q']}\n")
    for v in VERSIONS:
        x = get(v, r)
        ans.append(f"**{v}** (ok={x['ok']}, {x['tokens']} tokens, route={x['complexity']}): {x['answer']}\n")
open(os.path.join(HERE, f"stage10_answers{suffix}.md"), "w", encoding="utf-8").write("\n".join(ans))
print(f"Saved eval/stage10_results{suffix}.md and stage10_answers{suffix}.md")
