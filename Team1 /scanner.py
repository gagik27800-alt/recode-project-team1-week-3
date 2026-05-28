import re
import pandas as pd
from datetime import datetime
from models import Status
from detector import check_suspicious
from session import append_to_session, get_active_run, append_to_run

CODE_PATTERN = re.compile(r"^\d{12}$")

def scan_ticket(code: str, df: pd.DataFrame, rules_config: dict = None) -> dict:
    timestamp = datetime.now().isoformat()
    base_result = {"code": code, "timestamp": timestamp}

    if not CODE_PATTERN.match(code):
        return {**base_result, "decision": "REJECTED", "reason": "Invalid code format (must be 12 digits)"}

    row = df[df["code"] == str(code)]
    if row.empty:
        return {**base_result, "decision": "REJECTED", "reason": "Code not found in database"}

    return {**base_result, "decision": "ACCEPTED", "category": row.iloc[0]["category"]}

# FIXED: Added file_path to arguments to match main.py call
def interactive_scanning_mode(df, file_path=None, rules_config=None):
    print("\n========================================")
    print("   INTERACTIVE SCANNING MODE")
    print("========================================")
    
    while True:
        code = input("Enter ticket code (or 'exit'): ").strip()
        if code.lower() == 'exit': break
        if not code: continue
        
        result = scan_ticket(code, df, rules_config)
        
        # Save to session history
        active_run = get_active_run()
        if active_run:
            append_to_run(active_run, result)
        else:
            append_to_session(result)
        
        emoji = "✅" if result["decision"] == "ACCEPTED" else "❌"
        print(f"  >> [DECISION] : {result['decision']} {emoji}")
        if "reason" in result: print(f"  >> [REASON]   : {result['reason']}")