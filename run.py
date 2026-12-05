import uuid
from langchain_core.messages import HumanMessage
from langgraph.types import Command
from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.store.memory import InMemoryStore
from app.graph import build_graph
from app.monitor import run_traced
from app.state import Context
from app.nodes import NAMESPACE

MAX_COST = 0.05      # Stage 14: dollars one request may spend before it is stopped


def new_config():
    return {"configurable": {"thread_id": str(uuid.uuid4())}}


# The store is in memory: it is shared by all threads of this run, but it is empty after a restart.
# The checkpointer is a file (memory.db), so a thread itself survives a restart.
store = InMemoryStore()
user_id = input("user id (set by the app, e.g. s123)> ").strip() or "s123"
context = Context(user_id=user_id)

with SqliteSaver.from_conn_string("memory.db") as saver:
    graph = build_graph(checkpointer=saver, store=store)
    config = new_config()
    print("Commands: /new = new thread, /state = thread state, /profile = long-term profile, "
          "/forget = delete my profile, exit")
    while True:
        question = input(f"{user_id}> ").strip()
        if question in {"exit", "quit"}:
            break
        if question == "/new":
            config = new_config()
            print("(new thread: the conversation is empty, the profile is kept)")
            continue
        if question == "/state":
            print(graph.get_state(config).values)
            print("saved steps in this thread:", len(list(graph.get_state_history(config))))
            continue
        if question == "/profile":
            item = store.get((NAMESPACE, user_id), "profile")
            print(item.value if item else "(no profile)")
            continue
        if question == "/forget":
            store.delete((NAMESPACE, user_id), "profile")
            config = new_config()      # the old thread still holds the messages, so leave it
            print("(profile deleted and a new thread started)")
            continue
        result = run_traced(graph, {"messages": [HumanMessage(question)]}, limit=40,
                            config=config, context=context, user_id=user_id, max_cost=MAX_COST)
        while "__interrupt__" in result:              # Stage 11: a write action is waiting for a human decision
            request = result["__interrupt__"][0].value
            print("APPROVAL NEEDED:", request["question"])
            for call in request["tool_calls"]:
                print("   ", call["name"], call["args"])
            answer = input("approve / reject <reason> / edit <arxiv_id> > ").strip()
            if answer.startswith("edit"):
                new_id = answer[4:].strip()
                calls = [{"name": c["name"], "args": {**c["args"], "arxiv_id": new_id} if "arxiv_id" in c["args"] else c["args"]}
                         for c in request["tool_calls"]]
                decision = {"action": "edit", "tool_calls": calls}
            elif answer.startswith("reject"):
                decision = {"action": "reject", "reason": answer[6:].strip() or "no reason given"}
            elif answer == "approve":
                decision = {"action": "approve"}
            else:
                decision = {"action": "reject", "reason": "unclear answer, treated as no"}
            result = run_traced(graph, Command(resume=decision), limit=40,
                                config=config, context=context, user_id=user_id, max_cost=MAX_COST)
        print("agent>", result["messages"][-1].content)
        t = result["__trace__"]
        guards_fired = [e["type"] for e in t["events"] if e.get("event") == "security"]      # Stage 14
        if guards_fired:
            print("   [security:", ", ".join(guards_fired) + "]")
        refl = [e["type"] for e in t["events"] if e.get("event") == "reflection" and e["type"] in ("retry", "abstain")]   # Stage 15
        if refl:
            print("   [reflection:", ", ".join(refl) + "]")
        print(f"   [{t['request_id']} {t['status']} {t['latency_s']}s {t['in_tokens']}+{t['out_tokens']} tokens ${t['cost_usd']:.5f}]")
