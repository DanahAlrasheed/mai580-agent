"""Print a dashboard-style summary of a trace file.
    python eval/summary.py eval/traces_stage12.jsonl"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from app.monitor import load_records, summarize, format_summary

path = sys.argv[1] if len(sys.argv) > 1 else "traces.jsonl"
print(format_summary(summarize(load_records(path))))
