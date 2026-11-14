"""Stage 13: pure helpers for the evaluation harness (no model calls, so they can be unit-tested)."""
import json
import re
import statistics

KNOWN_TOOLS = {"search_papers", "get_paper", "check_citation", "format_apa_citation",
               "list_papers_by_year", "compare_papers", "search_policies"}
GAVE_UP = re.compile(r"(could not finish|something went wrong|do not (have|know)|don't (have|know)|cannot find|"
                     r"no information|not (able|sure))", re.I)
METRICS = ["route_ok", "tools_ok", "extra_calls", "correct", "refuse_ok", "latency", "cost"]


def load_testset(path):
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def called_tools(trace):
    """Tool names called in one request. The workflow's `retrieve` node reads the policies without a tool call,
    so its retrieval event counts as a search_policies call (otherwise the workflow would look like it skipped it)."""
    names = [t["name"] for t in trace["tools"]]
    names += ["search_policies"] * sum(1 for e in trace["events"]
                                       if e.get("event") == "retrieval" and e.get("where") == "retrieve")
    return names


def tools_satisfied(expected, called):
    """expected: list of tool names; "a|b" means either tool is fine. No tool expected means none may be called."""
    if not expected:
        return not called
    return all(any(alt in called for alt in item.split("|")) for item in expected)


def extra_calls(expected, called):
    return max(0, len(called) - len(expected))


def route_of(trace):
    levels = [e["level"] for e in trace["events"] if e.get("event") == "route"]
    return levels[-1] if levels else None


def retrieved_sources(trace):
    return sorted({s for e in trace["events"] if e.get("event") == "retrieval" for s in e.get("sources", [])})


def categorize(case, row):
    """Failure category of one failed case-run (a first guess by rules; the analysis reads the answers too)."""
    if row["status"] in ("budget", "error"):
        return "gave up"
    if row["route"] is not None and not row["route_ok"]:
        return "misroute"
    if not row["tools_ok"]:
        return "wrong tool"
    if case.get("sources") and not set(case["sources"]) <= set(row["sources"]):
        return "retrieval miss"
    if row["tool_errors"]:
        return "bad arguments"
    if case["kind"] == "answer" and GAVE_UP.search(row["answer"]):
        return "gave up"
    return "hallucination"


def summarize_rows(rows):
    """Means of the metrics for one pass over the test set. route_ok is skipped for versions without a router."""
    out = {}
    for k in METRICS:
        vals = [float(r[k]) for r in rows if r.get(k) is not None]
        out[k] = round(statistics.mean(vals), 3) if vals else None
    return out


def aggregate(run_summaries):
    """Mean and spread (min, max, standard deviation) of every metric over the repeated runs."""
    agg = {}
    for k in METRICS:
        vals = [s[k] for s in run_summaries if s[k] is not None]
        if not vals:
            agg[k] = None
            continue
        agg[k] = {"mean": round(statistics.mean(vals), 3), "min": min(vals), "max": max(vals),
                  "sd": round(statistics.pstdev(vals), 3)}
    return agg


def consistency(rows_by_run):
    """Share of cases answered correctly in every run, and in at least one run."""
    ids = [r["id"] for r in rows_by_run[0]]
    ok = {i: [] for i in ids}
    for rows in rows_by_run:
        for r in rows:
            ok[r["id"]].append(bool(r["correct"]))
    n = len(ids)
    return {"all_runs": round(sum(all(v) for v in ok.values()) / n, 3),
            "any_run": round(sum(any(v) for v in ok.values()) / n, 3)}
