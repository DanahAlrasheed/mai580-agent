import uuid
from langchain_core.messages import HumanMessage
from langgraph.checkpoint.sqlite import SqliteSaver
from app.graph import build_graph, run_with_budget


def new_config():
    return {"configurable": {"thread_id": str(uuid.uuid4())}}


with SqliteSaver.from_conn_string("memory.db") as saver:    # saved to a file: survives a restart
    graph = build_graph(checkpointer=saver)
    config = new_config()
    print("Commands: /new = new thread, /state = show saved state, exit")
    while True:
        question = input("you> ").strip()
        if question in {"exit", "quit"}:
            break
        if question == "/new":
            config = new_config()
            print("(new thread: the agent starts fresh)")
            continue
        if question == "/state":
            print(graph.get_state(config).values)
            print("saved steps in this thread:", len(list(graph.get_state_history(config))))
            continue
        result = run_with_budget(graph, {"messages": [HumanMessage(question)]}, config=config)
        print("agent>", result["messages"][-1].content)
