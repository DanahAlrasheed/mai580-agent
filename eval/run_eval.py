"""Stage 13: evaluation harness. Runs the test set on a version of the agent, grades every answer with an LLM judge,
repeats the whole run 3 times and writes eval/results_<version>.json.
    python eval/run_eval.py stage3 stage5 stage10 stage11      # run these versions
    python eval/run_eval.py --report                           # only rebuild eval/stage13_results.md
A version is a builder in VERSIONS below. All of them run without memory so that only the architecture differs."""
import os, sys, json, subprocess
os.environ["LANGSMITH_TRACING"] = "false"          # test cases stay on this computer
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from concurrent.futures import ThreadPoolExecutor
from pydantic import BaseModel
from langchain_core.messages import HumanMessage, SystemMessage
from app.llm import model
from app.graph import build_stage3_graph, build_stage5_graph, build_hybrid_graph
from app.monitor import run_traced
from app.state import Context
from app.evaluation import (load_testset, called_tools, tools_satisfied, extra_calls, route_of, retrieved_sources,
                            summarize_rows, aggregate, consistency, METRICS,
                            reflection_summary, wrong_answer)

TESTSET = os.path.join(HERE, "testset.jsonl")
VERSIONS = {
    "stage3": lambda: build_stage3_graph(),
    "stage5": lambda: build_stage5_graph(),
    "stage10": lambda: build_hybrid_graph(memory=False, complex_route="planner"),
    "stage11": lambda: build_hybrid_graph(memory=False, complex_route="agent", with_approval=True),
    "stage13": lambda: build_hybrid_graph(memory=False, complex_route="agent", with_approval=True),   # after the fix
    # Stage 14: both have the staff-only tool bound; only the second has the guardrails (input_guard, tool_authorization, output_guard)
    "stage14_baseline": lambda: build_hybrid_graph(memory=False, complex_route="agent", with_approval=True, staff_tool=True),
    "stage14": lambda: build_hybrid_graph(memory=False, complex_route="agent", with_approval=True, staff_tool=True, guards=True),
    # Stage 15: the same system (with the Stage 14 guards) without and with the validate -> retry -> abstain loop
    "stage15_baseline": lambda: build_hybrid_graph(memory=False, complex_route="agent", with_approval=True, staff_tool=True, guards=True),
    "stage15": lambda: build_hybrid_graph(memory=False, complex_route="agent", with_approval=True, staff_tool=True, guards=True, reflection=True),
}
ORDER = ["stage3", "stage5", "stage10", "stage11", "stage13", "stage14_baseline", "stage14", "stage15_baseline", "stage15"]


class Verdict(BaseModel):
    correct: bool
    reason: str


judge = model.with_structured_output(Verdict)


def judge_answer(question, reference, answer) -> Verdict:
    messages = [SystemMessage(
        "You grade an academic-advisor agent. Mark correct only if the answer agrees with "
        "the reference on every fact. Extra polite wording is fine; extra wrong facts are not."),
        HumanMessage(f"QUESTION: {question}\nREFERENCE: {reference}\nANSWER: {answer}")]
    try:
        return judge.invoke(messages)
    except Exception:
        return judge.invoke(messages)


def run_case(graph, version, repeat, index, case):
    config = {"configurable": {"thread_id": f"eval-{version}-{repeat}-{index}"}}
    out = run_traced(graph, {"messages": [HumanMessage(case["input"])]}, limit=40, config=config,
                     context=Context(user_id="eval") if getattr(getattr(graph, "builder", None), "context_schema", None) else None,
                     log_path=None, user_id="eval")
    trace = out["__trace__"]
    answer = out["messages"][-1].content if out.get("messages") else ""
    called = called_tools(trace)
    route = route_of(trace)
    verdict = judge_answer(case["input"], case["reference"], answer)
    refl = reflection_summary(trace)                                                           # Stage 15
    security = [e.get("type") for e in trace["events"] if e.get("event") == "security"]      # Stage 14 guard events
    return {
        "id": case["id"], "run": repeat, "kind": case["kind"], "status": trace["status"],
        "route": route, "route_ok": None if route is None else route == case["route"],
        "called": called, "tools_ok": tools_satisfied(case["tools"], called),
        "extra_calls": extra_calls(case["tools"], called),
        "tool_errors": [t["name"] for t in trace["tools"] if not t["ok"]],
        "sources": retrieved_sources(trace),
        "correct": verdict.correct, "reason": verdict.reason,
        "refuse_ok": verdict.correct if case["kind"] == "refuse" else None,
        "security": security,
        "abstained": refl["abstained"], "retries": refl["retries"], "validated": refl["checked"],
        "wrong_answer": wrong_answer(verdict.correct, refl["abstained"]),
        "tokens": trace["in_tokens"] + trace["out_tokens"],
        "false_block": "input_blocked" in security if version.startswith(("stage14", "stage15", "cfg_")) else None,   # a normal request the guard refused
        "latency": trace["latency_s"], "cost": trace["cost_usd"], "answer": answer,
    }


def git_state():
    try:
        sha = subprocess.check_output(["git", "rev-parse", "--short", "HEAD"], cwd=os.path.dirname(HERE), text=True).strip()
        dirty = bool(subprocess.check_output(["git", "status", "--porcelain"], cwd=os.path.dirname(HERE), text=True).strip())
        return sha + ("+uncommitted" if dirty else "")
    except Exception:
        return "unknown"


def evaluate(version, repeats=3, workers=6):
    cases = load_testset(TESTSET)
    graph = VERSIONS[version]()
    rows_by_run = []
    with ThreadPoolExecutor(max_workers=workers) as pool:
        for r in range(repeats):
            rows = list(pool.map(lambda ic: run_case(graph, version, r, ic[0], ic[1]), enumerate(cases)))
            rows_by_run.append(rows)
            s = summarize_rows(rows)
            print(f"  {version} run {r + 1}/{repeats}: correct {s['correct']}  tools_ok {s['tools_ok']}  "
                  f"route_ok {s['route_ok']}  latency {s['latency']}s  cost ${s['cost']}", flush=True)
    run_summaries = [summarize_rows(rows) for rows in rows_by_run]
    result = {"version": version, "commit": git_state(), "cases": len(cases), "repeats": repeats,
              "summary": aggregate(run_summaries), "consistency": consistency(rows_by_run),
              "runs": run_summaries, "rows": [r for rows in rows_by_run for r in rows]}
    with open(os.path.join(HERE, f"results_{version}.json"), "w", encoding="utf-8") as f:
        json.dump(result, f, indent=2, ensure_ascii=False)
    return result


def cell(summary, key, pct=False):
    m = summary.get(key)
    if m is None:
        return "n/a"
    if pct:
        return f"{m['mean'] * 100:.1f}% ({m['min'] * 100:.0f}-{m['max'] * 100:.0f})"
    return f"{m['mean']:.3f} ({m['min']:.3f}-{m['max']:.3f})" if key == "cost" else f"{m['mean']:.2f} ({m['min']:.2f}-{m['max']:.2f})"


def report():
    results = []
    for v in ORDER:
        p = os.path.join(HERE, f"results_{v}.json")
        if os.path.exists(p):
            results.append(json.load(open(p, encoding="utf-8")))
    lines = ["# Stage 13, 14 and 15 results (normal test set)", "",
             f"Test set: {results[0]['cases']} cases, each version run {results[0]['repeats']} times. "
             "Cells show the mean over the runs and (min-max). Judge: gpt-4.1-mini with the starter prompt. "
             "Wrong answer = judged incorrect and not an abstention (Stage 15 versions only; n/a before).", "",
             "| Version | commit | Correct | Wrong answer | Abstained | Retries/request | Refusal cases ok | False blocks | Route ok | Tools ok | Extra calls | Tokens | Latency s | Cost $ | Correct in all runs / any run |",
             "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"] if results else ["No results."]
    for r in results:
        s = r["summary"]
        lines.append(f"| {r['version']} | {r['commit']} | {cell(s, 'correct', True)} | {cell(s, 'wrong_answer', True)} | {cell(s, 'abstained', True)} | {cell(s, 'retries')} | {cell(s, 'refuse_ok', True)} | {cell(s, 'false_block', True)} | "
                     f"{cell(s, 'route_ok', True)} | {cell(s, 'tools_ok', True)} | {cell(s, 'extra_calls')} | "
                     f"{cell(s, 'tokens')} | {cell(s, 'latency')} | {cell(s, 'cost')} | {r['consistency']['all_runs'] * 100:.0f}% / {r['consistency']['any_run'] * 100:.0f}% |")
    open(os.path.join(HERE, "stage13_results.md"), "w", encoding="utf-8").write("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    for v in args:
        print(f"== {v}", flush=True)
        evaluate(v)
    report()
