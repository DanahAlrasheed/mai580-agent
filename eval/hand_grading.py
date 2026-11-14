"""Judge validation. `make` picks 20 cases (fixed seed) from one run of a version and writes eval/hand_grading.csv
WITHOUT the judge's verdict, so you grade blind. Fill the last column with y or n (y = the answer agrees with the
reference on every fact), then `check` computes the agreement.
    python eval/hand_grading.py make stage11
    python eval/hand_grading.py check stage11"""
import os, sys, csv, json, random
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from app.evaluation import load_testset

mode, version = sys.argv[1], sys.argv[2]
cases = {c["id"]: c for c in load_testset(os.path.join(HERE, "testset.jsonl"))}
result = json.load(open(os.path.join(HERE, f"results_{version}.json"), encoding="utf-8"))
rows = {r["id"]: r for r in result["rows"] if r["run"] == 0}
path = sys.argv[3] if len(sys.argv) > 3 else os.path.join(HERE, "hand_grading.csv")

if mode == "make":
    ids = sorted(random.Random(13).sample(sorted(rows), 20))
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["id", "question", "reference", "answer", "my_grade (y/n)"])
        for i in ids:
            w.writerow([i, cases[i]["input"], cases[i]["reference"], rows[i]["answer"], ""])
    print("written", path, "- open it in Excel, fill the last column, save as CSV")
else:
    mine = {r["id"]: r["my_grade (y/n)"].strip().lower() for r in csv.DictReader(open(path, encoding="utf-8-sig"))}
    assert all(v in ("y", "n") for v in mine.values()), "every row needs y or n"
    judge = {i: rows[i]["correct"] for i in mine}
    me = {i: v == "y" for i, v in mine.items()}
    n = len(me)
    agree = sum(me[i] == judge[i] for i in me)
    po = agree / n
    py = sum(me.values()) / n
    pj = sum(judge.values()) / n
    pe = py * pj + (1 - py) * (1 - pj)
    kappa = (po - pe) / (1 - pe) if pe < 1 else 1.0
    print(f"cases: {n}   agreement: {agree}/{n} = {po:.0%}   Cohen's kappa: {kappa:.2f}")
    print(f"I graded correct: {sum(me.values())}   judge graded correct: {sum(judge.values())}")
    for i in me:
        if me[i] != judge[i]:
            print(f"DISAGREE {i}: me={'y' if me[i] else 'n'} judge={'y' if judge[i] else 'n'}  judge reason: {rows[i]['reason']}")
