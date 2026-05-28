from collections import defaultdict
from datetime import datetime, timedelta


# How far back to look (minutes)
WINDOW_MINUTES = 5
# How many failures in the window trigger a flag
FAILURE_THRESHOLD = 3
# How similar two codes must be (shared prefix length) to count as "near-match"
NEAR_MATCH_PREFIX = 4


def _recent_entries(session_history: list, window_minutes: int = WINDOW_MINUTES) -> list:
    """Returns entries from the last N minutes."""
    cutoff = datetime.now() - timedelta(minutes=window_minutes)
    result = []
    for entry in session_history:
        try:
            ts = datetime.fromisoformat(entry.get("timestamp", ""))
            if ts >= cutoff:
                result.append(entry)
        except ValueError:
            continue
    return result


def _near_match_groups(codes: list[str]) -> list[list[str]]:
    """
    Groups codes that share a prefix of length >= NEAR_MATCH_PREFIX.
    Returns only groups with more than one member.
    """
    groups = defaultdict(list)
    for code in codes:
        key = code[:NEAR_MATCH_PREFIX]
        groups[key].append(code)
    return [members for members in groups.values() if len(members) > 1]


def check_suspicious(session_history: list) -> list[str]:
    """
    Analyses recent scan history and returns a list of warning strings.
    Empty list means nothing suspicious detected.
    """
    warnings = []
    recent = _recent_entries(session_history)

    if not recent:
        return warnings

    rejected = [e for e in recent if e.get("decision") == "REJECTED"]

    # --- Rule 1: too many failures in the window ---
    if len(rejected) >= FAILURE_THRESHOLD:
        warnings.append(
            f"[SUSPICIOUS] {len(rejected)} rejected scans in the last "
            f"{WINDOW_MINUTES} min (threshold: {FAILURE_THRESHOLD})"
        )

    # --- Rule 2: repeated identical code failures ---
    code_counts = defaultdict(int)
    for e in rejected:
        code_counts[e.get("code", "")] += 1
    repeated = {code: n for code, n in code_counts.items() if n >= 2}
    for code, n in repeated.items():
        warnings.append(
            f"[SUSPICIOUS] Code '{code}' failed {n} times in the last "
            f"{WINDOW_MINUTES} min"
        )

    # --- Rule 3: near-matching codes (probing/guessing pattern) ---
    rejected_codes = [e.get("code", "") for e in rejected if e.get("code")]
    groups = _near_match_groups(rejected_codes)
    for group in groups:
        unique = list(dict.fromkeys(group))  # preserve order, deduplicate
        warnings.append(
            f"[SUSPICIOUS] Near-matching failed codes detected "
            f"(prefix '{unique[0][:NEAR_MATCH_PREFIX]}'): {unique}"
        )

    return warnings