from langchain_core.messages import HumanMessage
from app.graph import build_stage2_graph

graph = build_stage2_graph()

for update in graph.stream(
    {"messages": [HumanMessage("Can you summarise the ReAct paper in two sentences?")]},
    stream_mode="updates",
):
    print(update)
    print()
