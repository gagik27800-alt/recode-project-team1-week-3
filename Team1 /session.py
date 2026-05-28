import json
import os
from typing import Optional, List, Dict

SESSION_FILE = "scan_session.json"

def reset_session():
    """Requirement 4: Resets all data."""
    if os.path.exists(SESSION_FILE): os.remove(SESSION_FILE)
    if os.path.exists("active_run.txt"): os.remove("active_run.txt")
    print("[OK] Session data reset.")

def get_active_run() -> Optional[str]:
    if os.path.exists("active_run.txt"):
        with open("active_run.txt", "r") as f: return f.read().strip()
    return None

def set_active_run(name: str):
    with open("active_run.txt", "w") as f: f.write(name)

def clear_active_run():
    if os.path.exists("active_run.txt"): os.remove("active_run.txt")

def list_runs() -> List[str]:
    if not os.path.exists(SESSION_FILE): return []
    with open(SESSION_FILE, "r") as f:
        data = json.load(f)
        return list(set(e.get("run_name", "default") for e in data))

def load_session() -> List[Dict]:
    if not os.path.exists(SESSION_FILE): return []
    with open(SESSION_FILE, "r") as f: return json.load(f)

def load_run(name: str) -> List[Dict]:
    return [e for e in load_session() if e.get("run_name") == name]

def append_to_session(result: dict):
    history = load_session()
    result["run_name"] = get_active_run() or "default"
    history.append(result)
    with open(SESSION_FILE, "w") as f: json.dump(history, f, indent=2)

def append_to_run(run_name: str, result: dict):
    append_to_session(result)