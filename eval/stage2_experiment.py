"""Stage 2 experiment: Stage 1 graph vs Stage 2 graph on the same 10 questions.

Run:  python eval/stage2_experiment.py
Writes eval/stage2_results.md  (fill in the quality column 1-5 by hand).
"""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from langchain_core.callbacks import UsageMetadataCallbackHandler
from langchain_core.messages import HumanMessage
from app.graph import build_stage2_graph, build_stage1_graph

QUESTIONS = [
    "Who wrote 'Attention Is All You Need'?",
    "What is the arXiv ID of the ReAct paper?",
    "Explain retrieval-augmented generation in two sentences.",
    "What is the difference between a workflow and an agent?",
    "List three well-known papers on LLM agents.",
    "Does the paper 'Neural Cascade Retrieval for Islamic Jurisprudence' (2024) exist?",
    "Summarise the main idea of the Self-RAG paper (arXiv 2310.11511).",
    "How should I cite a preprint from arXiv in APA style?",
    "What is a good way to read a research paper quickly?",
    "Compare ReAct and Reflexion in a short paragraph.",
]


def run(graph, question):
    cb = UsageMetadataCallbackHandler()
    start = time.perf_counter()
    out = graph.invoke({"messages": [HumanMessage(question)]}, config={"callbacks": [cb]})
    latency = time.perf_counter() - start
    tokens = sum(v.get("total_tokens", 0) for v in cb.usage_metadata.values())
    return out["messages"][-1].content, latency, tokens


def main():
    g1, g2 = build_stage1_graph(), build_stage2_graph()
    rows, t1, t2, l1, l2 = [], 0, 0, 0.0, 0.0
    for i, q in enumerate(QUESTIONS, 1):
        a1, lat1, tok1 = run(g1, q)
        a2, lat2, tok2 = run(g2, q)
        t1 += tok1; t2 += tok2; l1 += lat1; l2 += lat2
        rows.append((i, q, a1, lat1, tok1, a2, lat2, tok2))
        print(f"Q{i}: S1 {lat1:.1f}s {tok1} tok | S2 {lat2:.1f}s {tok2} tok")

    lines = ["# Stage 2 experiment: Stage 1 vs Stage 2\n",
             "| # | Question | S1 quality (1-5) | S1 latency (s) | S1 tokens | S2 quality (1-5) | S2 latency (s) | S2 tokens |",
             "|---|----------|------------------|----------------|-----------|------------------|----------------|-----------|"]
    for i, q, a1, lat1, tok1, a2, lat2, tok2 in rows:
        lines.append(f"| {i} | {q} |  | {lat1:.1f} | {tok1} |  | {lat2:.1f} | {tok2} |")
    lines.append(f"| | **Total** | | {l1:.1f} | {t1} | | {l2:.1f} | {t2} |\n")
    lines.append(f"Token ratio S2/S1: {t2 / t1:.1f}x    Latency ratio S2/S1: {l2 / l1:.1f}x\n")
    lines.append("## Answers\n")
    for i, q, a1, _, _, a2, _, _ in rows:
        lines.append(f"### Q{i}: {q}\n**Stage 1:** {a1}\n\n**Stage 2:** {a2}\n")
    Path(__file__).with_name("stage2_results.md").write_text("\n".join(lines), encoding="utf-8")
    print("Saved eval/stage2_results.md")


if __name__ == "__main__":
    main()
