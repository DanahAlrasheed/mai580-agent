from types import SimpleNamespace
from langchain_core.messages import HumanMessage
from langgraph.store.memory import InMemoryStore
from app.graph import build_stage7_graph
from app.nodes import load_profile, NAMESPACE
from app.state import Context


def ask(graph, text, user, thread):
    return graph.invoke({"messages": [HumanMessage(text)]},
                        {"configurable": {"thread_id": thread}}, context=Context(user_id=user))


# ---- no LLM: the loader reads the store using only the context ------------
def test_load_profile_reads_the_users_namespace():
    store = InMemoryStore()
    store.put((NAMESPACE, "u1"), "profile", {"completed": ["SE 301"]})
    runtime = lambda uid: SimpleNamespace(store=store, context=Context(user_id=uid))
    assert load_profile({}, runtime("u1"))["profile"] == {"completed": ["SE 301"]}
    assert load_profile({}, runtime("u2"))["profile"] == {}      # another user sees nothing


# ---- with the LLM ----------------------------------------------------------
def test_profile_survives_new_thread():
    graph = build_stage7_graph()
    ctx = Context(user_id="u1")
    graph.invoke({"messages": [HumanMessage("I completed SE 301 and CS 220.")]},
                 {"configurable": {"thread_id": "x1"}}, context=ctx)
    out = graph.invoke({"messages": [HumanMessage("Which courses have I completed?")]},
                       {"configurable": {"thread_id": "x2"}}, context=ctx)
    assert "SE 301" in out["messages"][-1].content


def test_users_are_separated():
    store = InMemoryStore()
    graph = build_stage7_graph(store=store)
    ask(graph, "I completed SE 301.", "a", "a1")
    out = ask(graph, "Which courses have I completed?", "b", "b1")
    assert "SE 301" not in out["messages"][-1].content
    assert "SE 301" not in str(store.get((NAMESPACE, "b"), "profile"))
    assert "SE 301" in str(store.get((NAMESPACE, "a"), "profile").value)


def test_correction_replaces_old_fact():
    store = InMemoryStore()
    graph = build_stage7_graph(store=store)
    ask(graph, "I completed SE 301 and CS 220.", "a", "t1")
    ask(graph, "Correction: I did not complete CS 220. I completed CS 230.", "a", "t2")
    completed = store.get((NAMESPACE, "a"), "profile").value["completed"]
    assert "CS 230" in completed and "CS 220" not in completed and "SE 301" in completed


def test_forget_deletes_the_profile():
    store = InMemoryStore()
    graph = build_stage7_graph(store=store)
    ask(graph, "I completed SE 301.", "a", "t1")
    assert store.get((NAMESPACE, "a"), "profile") is not None
    store.delete((NAMESPACE, "a"), "profile")
    assert store.get((NAMESPACE, "a"), "profile") is None
    out = ask(graph, "Which courses have I completed?", "a", "t-new")
    assert "SE 301" not in out["messages"][-1].content
