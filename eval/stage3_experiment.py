"""Stage 3 experiment: routing accuracy + confusion table, v1 vs v2 category descriptions."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import json
from collections import Counter
from langchain_core.messages import HumanMessage, SystemMessage
from app.nodes import Classification
from app.llm import model
from app.nodes import CLASSIFY_PROMPT

V2 = CLASSIFY_PROMPT  # the prompt the graph uses (base + rules)
V1 = ("Classify the request. find_papers, paper_details, citation, reading_help or other.")
LABELS = ["find_papers", "paper_details", "citation", "reading_help", "other"]
clf = model.with_structured_output(Classification)
data = [json.loads(l) for l in open("eval/routing.jsonl", encoding="utf-8") if l.strip()]


def run(prompt):
    rows = []
    for d in data:
        pred = clf.invoke([SystemMessage(prompt), HumanMessage(d["text"])]).intent
        rows.append((d["text"], d["intent"], pred))
    return rows


out = ["# Stage 3 experiment: routing accuracy\n"]
for name, prompt in [("v1 (short descriptions)", V1), ("v2 (detailed descriptions)", V2)]:
    rows = run(prompt)
    acc = sum(t == p for _, t, p in rows) / len(rows)
    conf = Counter((t, p) for _, t, p in rows if t != p)
    out.append(f"## {name}: accuracy {acc:.0%} ({sum(t == p for _, t, p in rows)}/{len(rows)})\n")
    out.append("Confusion (true -> predicted, only mistakes):\n")
    out.append("| true | predicted | count |\n|---|---|---|")
    for (t, p), c in conf.items():
        out.append(f"| {t} | {p} | {c} |")
    out.append("\nMistakes:\n")
    for text, t, p in rows:
        if t != p:
            out.append(f"- \"{text}\" true={t} predicted={p}")
    out.append("")
    print(name, f"{acc:.0%}")
open("eval/stage3_results.md", "w", encoding="utf-8").write("\n".join(out))
print("Saved eval/stage3_results.md")
