"""Stage 5: my hand-built agent graph vs the prebuilt create_agent graph (Mermaid diagrams)."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from langchain.agents import create_agent
from app.llm import model
from app.tools import TOOLS
from app.graph import build_stage5_graph

mine = build_stage5_graph().get_graph().draw_mermaid()
prebuilt = create_agent(model, tools=TOOLS).get_graph().draw_mermaid()
text = "# Stage 5: hand-built vs create_agent\n\n## Mine\n```mermaid\n" + mine + "\n```\n\n## create_agent\n```mermaid\n" + prebuilt + "\n```\n"
open("eval/stage5_graphs.md", "w", encoding="utf-8").write(text)
print(text)
