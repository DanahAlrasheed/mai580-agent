"""Stage 7 experiment: two users, two threads each; corrections; Stage 6 vs Stage 7."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from langchain_core.messages import HumanMessage
from langgraph.store.memory import InMemoryStore
from app.graph import build_stage7_graph, build_stage6_graph
from app.state import Context
from app.nodes import NAMESPACE

store = InMemoryStore()
g7 = build_stage7_graph(store=store)
out = ["# Stage 7 experiment\n"]


def say(graph, text, user, thread, ctx=True):
    cfg = {"configurable": {"thread_id": thread}}
    kw = {"context": Context(user_id=user)} if ctx else {}
    return graph.invoke({"messages": [HumanMessage(text)]}, cfg, **kw)["messages"][-1].content


def profile(user):
    item = store.get((NAMESPACE, user), "profile")
    return item.value if item else None


ASK = "Which courses have I completed, what is my programme, and how should you answer me?"
rows = []

# A. user separation
say(g7, "I am in the MAI programme. I completed SE 301 and CS 220. I prefer very short answers.", "A", "A-1")
a2 = say(g7, ASK, "A", "A-2")                       # A, NEW thread
b1 = say(g7, ASK, "B", "B-1")                       # B, never said anything
say(g7, "I am in the Software Engineering programme and I completed MAI 501.", "B", "B-2")
a3 = say(g7, ASK, "A", "A-3")                       # A again, after B stored facts
b3 = say(g7, ASK, "B", "B-3")
s6 = say(build_stage6_graph(), ASK, "A", "S6-new", ctx=False)   # Stage 6 graph: new thread

out += ["## A. Two users, new thread each time\n",
        "| Question asked in a new thread | Answer |", "|---|---|",
        f"| A, new thread (A told facts in thread 1) | {a2!r} |",
        f"| B, first time (B said nothing yet) | {b1!r} |",
        f"| A again, after B stored facts | {a3!r} |",
        f"| B, new thread, after B told facts | {b3!r} |",
        f"| Stage 6 graph (no store), A in a new thread | {s6!r} |", "",
        "Stored profiles:", f"- A: `{profile('A')}`", f"- B: `{profile('B')}`", ""]
leak = ("SE 301" in b1 or "CS 220" in b1 or "SE 301" in b3 or "CS 220" in b3
        or "MAI 501" in a3 or "MAI 501" in str(profile("A")) or "SE 301" in str(profile("B")))
out.append(f"Facts leaked between users: **{'YES' if leak else 'no'}**\n")

# B. corrections
before = dict(profile("A"))
say(g7, "I made a mistake: I did not complete CS 220. I completed CS 230.", "A", "A-4")
after = profile("A")
out += ["## B. Wrong fact, then a correction\n",
        f"- Before: `{before}`", f"- After: `{after}`",
        f"- Old fact removed: **{'CS 220' not in after['completed']}**, new fact stored: "
        f"**{'CS 230' in after['completed']}**, unrelated fact kept: **{'SE 301' in after['completed']}**\n"]

# C. a fact about someone else, and a question (should not change the profile)
say(g7, "My friend Omar completed CS 101. Which paper introduced ReAct?", "A", "A-5")
out += ["## C. Does the profile change when the user speaks about another person?\n",
        f"- Profile after 'My friend Omar completed CS 101...': `{profile('A')}`\n"]

# D. forget
store.delete((NAMESPACE, "A"), "profile")
f2 = say(g7, ASK, "A", "A-6")
out += ["## D. After /forget (store.delete)\n", f"- Answer in a new thread: {f2!r}",
        f"- Stored profile now: `{profile('A')}`\n"]

# E. cost: one extra model call per turn
out += ["## E. Cost\n",
        "Each turn now makes one extra model call (`remember`) besides classify and the agent. "
        "Stage 6 made 2-3 calls for a simple turn, Stage 7 makes 3-4.\n"]

text = "\n".join(out)
print(text)
open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "stage7_results.md"), "w", encoding="utf-8").write(text)
print("Saved eval/stage7_results.md")
