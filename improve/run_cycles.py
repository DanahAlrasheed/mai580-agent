"""Run improvement cycles. YOU are the approver: when a candidate passes the gate, the script shows the numbers
(including the held-out set) and asks you to type  approve  or  reject.

    python improve/run_cycles.py --baseline     # measure v001 once (saved in improve/results/v001.json)
    python improve/run_cycles.py --cycles 3     # run three cycles
    python improve/run_cycles.py --rollback v001 --reason "why"
"""
import os
import sys
import json
from pathlib import Path

os.environ["LANGSMITH_TRACING"] = "false"
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "improve"))
from langgraph.types import Command
from app import config as cfg
from improve.graph import build_improve_graph, ensure_scores, rollback


def ask(payload: dict) -> dict:
    print("\n=== APPROVAL NEEDED ===")
    print(json.dumps(payload, indent=2, ensure_ascii=False))
    while True:
        a = input("approve or reject? ").strip().lower()
        if a in ("approve", "reject"):
            note = input("note (optional): ").strip()
            return {"action": a, "note": note}


def main():
    args = sys.argv[1:]
    cfg.activate(cfg.load_active())
    if "--baseline" in args:
        s = ensure_scores(cfg.active_version())
        print(cfg.active_version(), {k: {m: v for m, v in s[k].items() if m != "rows"} for k in s})
        return
    if "--rollback" in args:
        reason = args[args.index("--reason") + 1] if "--reason" in args else ""
        print("active:", rollback(args[args.index("--rollback") + 1], reason))
        return
    n = int(args[args.index("--cycles") + 1]) if "--cycles" in args else 1
    graph = build_improve_graph()
    for i in range(1, n + 1):
        print(f"\n##### cycle {i}: live version {cfg.active_version()}")
        thread = {"configurable": {"thread_id": f"cycle-{i}-{cfg.active_version()}"}}
        out = graph.invoke({"cycle": i, "base_version": cfg.active_version()}, thread)
        while "__interrupt__" in out:
            out = graph.invoke(Command(resume=ask(out["__interrupt__"][0].value)), thread)
        print("proposal:", out.get("proposal"), "| problems:", out.get("proposal_problems"))
        print("gate:", out.get("gate"), "| decision:", out.get("decision"), "| deployed:", out.get("deployed"))


if __name__ == "__main__":
    main()
