from datetime import datetime
from collections import defaultdict
from session import load_session, load_run


def _build_snapshot(entries: list, up_to_index: int) -> dict:
    """
    Replays entries 0..up_to_index and returns counters at that point.
    """
    counts = defaultdict(lambda: {"accepted": 0, "rejected": 0})
    total_accepted = 0
    total_rejected = 0
    seen_codes = {}  # code -> last decision

    for e in entries[: up_to_index + 1]:
        code     = e.get("code", "?")
        decision = e.get("decision", "?")
        category = e.get("category", "unknown")

        if decision == "ACCEPTED":
            counts[category]["accepted"] += 1
            total_accepted += 1
        else:
            counts[category]["rejected"] += 1
            total_rejected += 1

        seen_codes[code] = decision

    return {
        "total_accepted": total_accepted,
        "total_rejected": total_rejected,
        "by_category":    dict(counts),
        "unique_codes":   len(seen_codes),
    }


def _format_snapshot(snap: dict) -> str:
    lines = [
        f"    Total accepted : {snap['total_accepted']}",
        f"    Total rejected : {snap['total_rejected']}",
        f"    Unique codes   : {snap['unique_codes']}",
    ]
    for cat, c in snap["by_category"].items():
        lines.append(f"    [{cat}] accepted={c['accepted']}  rejected={c['rejected']}")
    return "\n".join(lines)


def replay_session(run_name: str = "default", step: bool = True):
    """
    Replays a session entry by entry.
    run_name : 'default' for the main session, or a named run.
    step     : if True, pause for input between entries.
    """
    entries = load_session() if run_name == "default" else load_run(run_name)

    if not entries:
        print(f"\n[!] No entries found for run '{run_name}'.")
        return

    total = len(entries)
    print(f"\n{'='*50}")
    print(f"  REPLAY MODE — '{run_name}'  ({total} entries)")
    print(f"  Press [enter] to step, 's' to skip to end, 'q' to quit.")
    print(f"{'='*50}")

    for i, entry in enumerate(entries):
        ts       = entry.get("timestamp", "N/A")
        code     = entry.get("code", "N/A")
        decision = entry.get("decision", "N/A")
        reason   = entry.get("reason", "")
        emoji    = "✅" if decision == "ACCEPTED" else "❌"

        print(f"\n  [{i+1}/{total}]  {ts}")
        print(f"  Code     : {code}")
        print(f"  Decision : {decision} {emoji}")
        if reason:
            print(f"  Reason   : {reason}")

        snap = _build_snapshot(entries, i)
        print(f"\n  State after this scan:")
        print(_format_snapshot(snap))

        if step:
            key = input("\n  [enter] next  |  s skip  |  q quit : ").strip().lower()
            if key == "q":
                print("\n  Replay stopped.")
                return
            if key == "s":
                step = False  # fall through to print remaining without pausing

    print(f"\n{'='*50}")
    print(f"  REPLAY COMPLETE — {total} entries replayed.")
    print(f"{'='*50}")