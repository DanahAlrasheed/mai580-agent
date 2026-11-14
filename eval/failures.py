"""Failure analysis of one version: every failed case-run with a first-guess category, counts, and the list to read.
    python eval/failures.py stage11          -> eval/failures_stage11.md"""
import os, sys, json, collections
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from app.evaluation import load_testset, categorize

version = sys.argv[1]
cases = {c["id"]: c for c in load_testset(os.path.join(HERE, "testset.jsonl"))}
result = json.load(open(os.path.join(HERE, f"results_{version}.json"), encoding="utf-8"))
failed = [r for r in result["rows"] if not r["correct"]]
for r in failed:
    r["category"] = categorize(cases[r["id"]], r)
counts = collections.Counter(r["category"] for r in failed)
by_case = collections.defaultdict(list)
for r in failed:
    by_case[r["id"]].append(r)

lines = [f"# Failure analysis: {version}", "",
         f"{len(failed)} failed case-runs out of {len(result['rows'])} ({len(by_case)} different cases). "
         "Categories are a first guess by rules (see `categorize` in `app/evaluation.py`).", "",
         "| Category | case-runs |", "|---|---|"]
lines += [f"| {k} | {v} |" for k, v in counts.most_common()]
lines += ["", "## Cases (failed in at least one run)", ""]
for cid, rs in sorted(by_case.items(), key=lambda kv: -len(kv[1])):
    c = cases[cid]
    lines += [f"### {cid} ({c['route']}, {c['kind']}): failed in {len(rs)}/{result['repeats']} runs",
              f"- question: {c['input']}", f"- reference: {c['reference']}",
              f"- expected tools: {c['tools']}; called in the failed runs: {[r['called'] for r in rs]}",
              f"- route in the failed runs: {[r['route'] for r in rs]} (expected {c['route']})",
              f"- categories: {[r['category'] for r in rs]}", f"- judge reason (run {rs[0]['run'] + 1}): {rs[0]['reason']}",
              f"- answer (run {rs[0]['run'] + 1}): {rs[0]['answer'][:500]!r}", ""]
open(os.path.join(HERE, f"failures_{version}.md"), "w", encoding="utf-8").write("\n".join(lines) + "\n")
print("\n".join(lines[:12 + len(counts)]))
print(f"\nfull list: eval/failures_{version}.md")
