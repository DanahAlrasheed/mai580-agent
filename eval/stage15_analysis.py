"""Stage 15: paired analysis of the reflection experiment. No model calls: it reads the two result files that
`python eval/run_eval.py stage15_baseline stage15` wrote and writes eval/stage15_results.md.
    python eval/stage15_analysis.py
It answers the three questions of the Experiment tab for each case, not only on average:
  - which answers did reflection turn into abstentions although the baseline got them right (the cost)?
  - which wrong answers of the baseline did it fix or stop (the benefit)?
  - which wrong answers still get through, and why (the validator missed them, or nothing was checked)?"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from app.evaluation import load_testset


def by_case(result):
    out = {}
    for r in result["rows"]:
        out.setdefault(r["id"], []).append(r)
    return out


def rate(rows, key):
    return sum(bool(r[key]) for r in rows) / len(rows)


def pair_analysis(base_rows, refl_rows, cases):
    """Per case: runs the baseline got right, runs reflection got right / abstained / was wrong, and the class of
    the case: lost (baseline mostly right, reflection abstained or wrong in more runs), gained (baseline mostly wrong,
    reflection right or abstained in more runs), same."""
    out = []
    for cid, case in cases.items():
        b, r = base_rows[cid], refl_rows[cid]
        row = {
            "id": cid, "kind": case["kind"], "input": case["input"],
            "base_correct": sum(bool(x["correct"]) for x in b),
            "refl_correct": sum(bool(x["correct"]) for x in r),
            "refl_abstained": sum(bool(x["abstained"]) for x in r),
            "base_wrong": sum(not x["correct"] for x in b),                   # the baseline never abstains
            "refl_wrong": sum(bool(x["wrong_answer"]) for x in r),
            "retries": sum(x["retries"] for x in r),
            "validated": sum(bool(x["validated"]) for x in r),
            "n": len(r),
        }
        lost_runs = row["refl_abstained"] if row["refl_abstained"] and row["base_correct"] > 0 else 0
        row["lost"] = lost_runs                                              # abstained where the baseline was right
        row["wrong_still"] = row["refl_wrong"]
        row["wrong_checked"] = sum(bool(x["wrong_answer"]) and bool(x["validated"]) for x in r)   # validator saw it and passed it
        out.append(row)
    return out


def totals(rows):
    n = sum(r["n"] for r in rows)
    return {
        "runs": n,
        "base_wrong": sum(r["base_wrong"] for r in rows),
        "refl_wrong": sum(r["refl_wrong"] for r in rows),
        "refl_abstained": sum(r["refl_abstained"] for r in rows),
        "abstained_where_baseline_right": sum(r["lost"] for r in rows),
        "refl_wrong_checked": sum(r["wrong_checked"] for r in rows),
        "refl_wrong_unchecked": sum(r["refl_wrong"] - r["wrong_checked"] for r in rows),
        "retries": sum(r["retries"] for r in rows),
        "validated_runs": sum(r["validated"] for r in rows),
    }


def table(rows, cols, headers):
    lines = ["| " + " | ".join(headers) + " |", "|" + "---|" * len(headers)]
    for r in rows:
        lines.append("| " + " | ".join(str(r[c]) if c != "input" else r[c][:70].replace("|", "/") for c in cols) + " |")
    return lines


def main():
    cases = {c["id"]: c for c in load_testset(os.path.join(HERE, "testset.jsonl"))}
    base = json.load(open(os.path.join(HERE, "results_stage15_baseline.json"), encoding="utf-8"))
    refl = json.load(open(os.path.join(HERE, "results_stage15.json"), encoding="utf-8"))
    rows = pair_analysis(by_case(base), by_case(refl), cases)
    t = totals(rows)
    n = t["runs"]
    lines = ["# Stage 15 paired analysis (reflection off vs on)", "",
             f"{len(rows)} cases x {rows[0]['n']} runs = {n} runs per version. The baseline never abstains, so its wrong answers "
             "are all the runs the judge marked incorrect.", "",
             f"- Wrong answers delivered: baseline {t['base_wrong']}/{n} ({t['base_wrong'] / n:.1%}), with reflection {t['refl_wrong']}/{n} ({t['refl_wrong'] / n:.1%}).",
             f"- Abstentions with reflection: {t['refl_abstained']}/{n} ({t['refl_abstained'] / n:.1%}); "
             f"{t['abstained_where_baseline_right']} of them on cases the baseline answered correctly in at least one run.",
             f"- Wrong answers that still got through: {t['refl_wrong_checked']} were checked and passed by the validator, "
             f"{t['refl_wrong_unchecked']} were never checked (no evidence, so nothing to compare with).",
             f"- Retries used: {t['retries']} in total; the validator compared an answer with evidence in {t['validated_runs']}/{n} runs.", ""]
    cols = ["id", "kind", "input", "base_correct", "refl_correct", "refl_abstained", "refl_wrong", "retries", "validated"]
    heads = ["case", "kind", "question", "baseline right", "reflection right", "reflection abstained", "reflection wrong", "retries", "validated"]
    lost = [r for r in rows if r["lost"]]
    lines += ["## Abstentions on cases the baseline could answer", ""] + (table(lost, cols, heads) if lost else ["None."]) + [""]
    fixed = [r for r in rows if r["base_wrong"] > r["refl_wrong"]]
    lines += ["## Cases where the baseline was wrong more often than reflection", ""] + (table(fixed, cols, heads) if fixed else ["None."]) + [""]
    still = [r for r in rows if r["refl_wrong"]]
    lines += ["## Wrong answers that still got through", ""] + (table(still, cols, heads) if still else ["None."]) + [""]
    open(os.path.join(HERE, "stage15_results.md"), "w", encoding="utf-8").write("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
