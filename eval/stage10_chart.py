"""One chart for Stage 10: success rate against average cost per request, one point per version.
Needs `pip install matplotlib`. Reads eval/stage10_raw.json, writes eval/stage10_chart.png."""
import os, json
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

HERE = os.path.dirname(os.path.abspath(__file__))
raw = json.load(open(os.path.join(HERE, "stage10_raw.json"), encoding="utf-8"))
versions = ["direct", "workflow", "agent", "hybrid", "hybrid_agent"]
fig, ax = plt.subplots(figsize=(7, 4.5))
for v in versions:
    rs = [x for k, x in raw.items() if k.split("|")[0] == v]
    cost = 1000 * sum(x["cost"] for x in rs) / len(rs)          # USD per 1000 requests
    ok = 100 * sum(x["ok"] for x in rs) / len(rs)
    ax.scatter(cost, ok, s=80)
    ax.annotate(v, (cost, ok), textcoords="offset points", xytext=(6, -14) if v == "hybrid_agent" else (6, 5))
ax.set_xlabel("Average cost per 1,000 requests (USD)")
ax.set_ylabel("Requests answered completely (%)")
ax.set_title("Reliability vs cost, 30 requests")
ax.set_ylim(0, 105)
ax.grid(alpha=0.3)
fig.tight_layout()
fig.savefig(os.path.join(HERE, "stage10_chart.png"), dpi=150)
print("Saved eval/stage10_chart.png")
