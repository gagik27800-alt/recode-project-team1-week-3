import json
import pandas as pd
from session import SESSION_FILE, load_session, load_run, list_runs

def show_summary(run_name=None):
    history = load_run(run_name) if run_name else load_session()
    if not history:
        print(f"\n[!] No history found for {run_name or 'current session'}.")
        return

    total = len(history)
    accepted = sum(1 for e in history if e.get("decision") == "ACCEPTED")
    print(f"\n--- SUMMARY: {run_name or 'GLOBAL'} ---")
    print(f"Total Scans: {total}")
    print(f"Accepted   : {accepted}")
    print(f"Rejected   : {total - accepted}")

def show_recent_scans(n=5):
    history = load_session()
    for entry in history[-n:]:
        print(f"{entry.get('timestamp')} | {entry.get('code')} | {entry.get('decision')}")

def show_runs():
    print(f"Available runs: {', '.join(list_runs())}")

def lookup_code(code):
    history = load_session()
    matches = [h for h in history if h['code'] == code]
    for m in matches:
        print(f"[{m['timestamp']}] {m['decision']}")

def compare_runs(run_a, run_b):
    show_summary(run_a)
    show_summary(run_b)