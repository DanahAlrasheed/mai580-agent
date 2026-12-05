"""Stage 12: monitoring. One structured record per request, written to a JSONL file.

What is logged: ids, timings, token counts, cost, tool names, node names, route, status.
What is NOT logged: the user's question, the answer, tool arguments, the profile, API keys.
(Only the question length is kept, plus a short hash of the user id.)
"""
import hashlib
import json
import re
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path

from langchain_core.callbacks import BaseCallbackHandler
from langchain_core.messages import AIMessage
from langgraph.config import get_stream_writer
from langgraph.errors import GraphRecursionError

PRICE_IN = 0.40 / 1_000_000       # assumed gpt-4.1-mini price, USD per input token
PRICE_OUT = 1.60 / 1_000_000      # USD per output token
DEFAULT_LOG = "traces.jsonl"

SECRET = re.compile(r"(sk-[A-Za-z0-9_\-]{8,}|lsv2_[A-Za-z0-9_\-]{8,}|Bearer\s+\S+)")


def scrub(text: str, limit: int = 200) -> str:
    """Remove anything that looks like a key from a string before it goes into a log."""
    return SECRET.sub("[REDACTED]", str(text))[:limit]


def emit(event: str, **fields) -> None:
    """Send a small custom event from inside a node or tool. Does nothing outside a graph run."""
    try:
        get_stream_writer()({"event": event, **fields})
    except Exception:
        pass


class CostLimitExceeded(Exception):
    """Stage 14: raised from the callback when one request has spent more than its cost budget."""


class TraceCallbacks(BaseCallbackHandler):
    """Collects tokens, node timings and tool timings, including inside subgraphs and structured-output calls.
    With max_cost set (Stage 14) it stops the run as soon as the estimated cost of this request passes the limit."""

    raise_error = True          # LangChain swallows callback errors unless the handler asks for them to be raised

    def __init__(self, max_cost=None):
        self.max_cost = max_cost
        self.in_tokens = 0
        self.out_tokens = 0
        self.llm_calls = 0
        self.nodes = []             # {"node", "s"}
        self.tools = []             # {"name", "s", "ok"}
        self._start = {}            # run_id -> (kind, name, t0)

    # LLM usage
    def on_llm_end(self, response, **kwargs):
        self.llm_calls += 1
        for gens in response.generations:
            for gen in gens:
                usage = getattr(getattr(gen, "message", None), "usage_metadata", None)
                if usage:
                    self.in_tokens += usage.get("input_tokens", 0)
                    self.out_tokens += usage.get("output_tokens", 0)
        if self.max_cost is not None and self.cost() > self.max_cost:
            raise CostLimitExceeded(f"cost ${self.cost():.4f} is over the limit ${self.max_cost:.4f}")

    def cost(self):
        return self.in_tokens * PRICE_IN + self.out_tokens * PRICE_OUT

    # nodes
    def on_chain_start(self, serialized, inputs, *, run_id, metadata=None, **kwargs):
        node = (metadata or {}).get("langgraph_node")
        if node and kwargs.get("name") == node:
            self._start[run_id] = ("node", node, time.perf_counter())

    def on_chain_end(self, outputs, *, run_id, **kwargs):
        item = self._start.pop(run_id, None)
        if item and item[0] == "node":
            self.nodes.append({"node": item[1], "s": round(time.perf_counter() - item[2], 3)})

    def on_chain_error(self, error, *, run_id, **kwargs):
        item = self._start.pop(run_id, None)
        if item and item[0] == "node":
            self.nodes.append({"node": item[1], "s": round(time.perf_counter() - item[2], 3), "error": True})

    # tools
    def on_tool_start(self, serialized, input_str, *, run_id, **kwargs):
        name = (serialized or {}).get("name") or kwargs.get("name") or "tool"
        self._start[run_id] = ("tool", name, time.perf_counter())

    def on_tool_end(self, output, *, run_id, **kwargs):
        item = self._start.pop(run_id, None)
        if item:
            self.tools.append({"name": item[1], "s": round(time.perf_counter() - item[2], 3), "ok": True})

    def on_tool_error(self, error, *, run_id, **kwargs):
        item = self._start.pop(run_id, None)
        if item:
            self.tools.append({"name": item[1], "s": round(time.perf_counter() - item[2], 3), "ok": False})


def run_traced(graph, inputs, limit=40, config=None, context=None, log_path=DEFAULT_LOG, user_id="anon", max_cost=None):
    """Like run_with_budget, but streams the run, collects metrics and appends one JSONL record.
    Returns the final state (plus "__interrupt__" if the run paused for approval).
    limit = recursion_limit (max steps); max_cost = max estimated dollars for this request (Stage 14), None = no limit."""
    request_id = uuid.uuid4().hex[:8]
    callbacks = TraceCallbacks(max_cost=max_cost)
    config = dict(config or {})
    config["recursion_limit"] = limit
    config["callbacks"] = list(config.get("callbacks") or []) + [callbacks]
    config["run_name"] = "research-assistant"
    config["tags"] = ["stage12"]
    config["metadata"] = {**config.get("metadata", {}), "request_id": request_id}

    events, steps, final, interrupt = [], 0, {}, None
    status, error = "ok", None
    t0 = time.perf_counter()
    try:
        for namespace, mode, chunk in graph.stream(
                inputs, config, context=context, stream_mode=["updates", "custom", "values"], subgraphs=True):
            if mode == "custom":
                events.append(chunk)
            elif mode == "updates":
                if "__interrupt__" in chunk:
                    interrupt = chunk["__interrupt__"]
                else:
                    steps += 1
            elif mode == "values" and not namespace:
                final = chunk
    except GraphRecursionError:
        status = "budget"
        final = {"messages": [AIMessage("I could not finish this request within my step budget.")]}
    except CostLimitExceeded:
        status = "cost_limit"
        final = {"messages": [AIMessage("I stopped this request because it was using more than its cost budget.")]}
    except Exception as exc:                      # a monitor must never hide a failure, but must not crash the app
        status, error = "error", f"{type(exc).__name__}: {scrub(exc)}"
        final = {"messages": [AIMessage("Sorry, something went wrong while handling this request.")]}
    latency = time.perf_counter() - t0

    if interrupt is not None and status == "ok":
        status = "paused"
        final = {**final, "__interrupt__": interrupt}

    question_len = 0
    if isinstance(inputs, dict) and inputs.get("messages"):
        question_len = len(str(getattr(inputs["messages"][-1], "content", "")))

    record = {
        "ts": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "request_id": request_id,
        "thread": str((config.get("configurable") or {}).get("thread_id", ""))[:8],
        "user": hashlib.sha1(str(user_id).encode()).hexdigest()[:8],
        "q_len": question_len,
        "status": status,
        "error": error,
        "latency_s": round(latency, 3),
        "steps": steps,
        "llm_calls": callbacks.llm_calls,
        "in_tokens": callbacks.in_tokens,
        "out_tokens": callbacks.out_tokens,
        "cost_usd": round(callbacks.in_tokens * PRICE_IN + callbacks.out_tokens * PRICE_OUT, 6),
        "nodes": callbacks.nodes,
        "tools": callbacks.tools,
        "events": events,
    }
    if log_path:
        with open(log_path, "a", encoding="utf-8") as f:
            f.write(json.dumps(record, ensure_ascii=False) + "\n")
    final["__trace__"] = record
    return final


# ---------- reading the log ----------

def load_records(path):
    p = Path(path)
    if not p.exists():
        return []
    return [json.loads(line) for line in p.read_text(encoding="utf-8").splitlines() if line.strip()]


def percentile(values, q):
    """Nearest-rank percentile; q between 0 and 100."""
    if not values:
        return 0.0
    s = sorted(values)
    k = max(0, min(len(s) - 1, int(round(q / 100 * len(s) + 0.4999)) - 1))
    return s[k]


def summarize(records):
    n = len(records)
    if n == 0:
        return {"requests": 0}
    lat = [r["latency_s"] for r in records]
    cost = [r["cost_usd"] for r in records]
    status = {}
    for r in records:
        status[r["status"]] = status.get(r["status"], 0) + 1
    node_s, tool_s = {}, {}
    for r in records:
        for x in r["nodes"]:
            node_s.setdefault(x["node"], []).append(x["s"])
        for x in r["tools"]:
            tool_s.setdefault(x["name"], []).append(x["s"])
    nodes = {k: {"calls": len(v), "mean": sum(v) / len(v), "p95": percentile(v, 95), "total": sum(v)}
             for k, v in node_s.items()}
    tools = {k: {"calls": len(v), "mean": sum(v) / len(v), "p95": percentile(v, 95)} for k, v in tool_s.items()}
    worst = max(records, key=lambda r: r["cost_usd"])
    slow = max(records, key=lambda r: r["latency_s"])
    bad = [r for r in records if r["status"] in ("error", "budget", "cost_limit")]
    return {
        "requests": n,
        "status": status,
        "error_rate": (status.get("error", 0) + status.get("budget", 0) + status.get("cost_limit", 0)) / n,
        "latency_p50": percentile(lat, 50), "latency_p95": percentile(lat, 95), "latency_max": max(lat),
        "cost_total": sum(cost), "cost_mean": sum(cost) / n, "cost_p95": percentile(cost, 95),
        "tokens_in": sum(r["in_tokens"] for r in records), "tokens_out": sum(r["out_tokens"] for r in records),
        "nodes": nodes, "tools": tools,
        "most_expensive": {"request_id": worst["request_id"], "cost_usd": worst["cost_usd"],
                           "llm_calls": worst["llm_calls"], "latency_s": worst["latency_s"]},
        "slowest": {"request_id": slow["request_id"], "latency_s": slow["latency_s"], "steps": slow["steps"]},
        "failures": [{"request_id": r["request_id"], "status": r["status"], "error": r["error"],
                      "steps": r["steps"]} for r in bad],
    }


def format_summary(s):
    if not s.get("requests"):
        return "No records."
    out = [f"requests: {s['requests']}   status: {s['status']}   error+budget rate: {s['error_rate']:.1%}",
           f"latency  p50 {s['latency_p50']:.2f}s   p95 {s['latency_p95']:.2f}s   max {s['latency_max']:.2f}s",
           f"cost     total ${s['cost_total']:.4f}   mean ${s['cost_mean']:.5f}   p95 ${s['cost_p95']:.5f}   "
           f"tokens in/out {s['tokens_in']}/{s['tokens_out']}",
           "", "nodes (sorted by total time)", f"{'node':<22}{'calls':>6}{'mean s':>9}{'p95 s':>9}{'total s':>9}"]
    for k, v in sorted(s["nodes"].items(), key=lambda kv: -kv[1]["total"]):
        out.append(f"{k:<22}{v['calls']:>6}{v['mean']:>9.2f}{v['p95']:>9.2f}{v['total']:>9.2f}")
    out += ["", "tools", f"{'tool':<22}{'calls':>6}{'mean s':>9}{'p95 s':>9}"]
    for k, v in sorted(s["tools"].items(), key=lambda kv: -kv[1]["mean"]):
        out.append(f"{k:<22}{v['calls']:>6}{v['mean']:>9.3f}{v['p95']:>9.3f}")
    m, sl = s["most_expensive"], s["slowest"]
    out += ["", f"most expensive request: {m['request_id']}  ${m['cost_usd']:.5f}  {m['llm_calls']} LLM calls  {m['latency_s']:.1f}s",
            f"slowest request:        {sl['request_id']}  {sl['latency_s']:.1f}s  {sl['steps']} steps"]
    if s["failures"]:
        out.append("failures:")
        out += [f"  {f['request_id']}  {f['status']}  {f['error']}  steps={f['steps']}" for f in s["failures"]]
    return "\n".join(out)
