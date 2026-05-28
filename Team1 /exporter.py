import os
import shutil
import json
from datetime import datetime

def export_evidence_bundle(csv_path, config_path):
    """Requirement: Package dataset, history, config, and summaries."""
    folder_name = f"Evidence_Bundle_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
    os.makedirs(folder_name, exist_ok=True)
    
    # 1. Copy Files
    if os.path.exists(csv_path):
        shutil.copy(csv_path, os.path.join(folder_name, "dataset_snapshot.csv"))
    if os.path.exists(config_path):
        shutil.copy(config_path, os.path.join(folder_name, "configuration_rules.json"))
    
    # 2. Export Session History
    if os.path.exists("scan_session.json"):
        shutil.copy("scan_session.json", os.path.join(folder_name, "session_history.json"))
        
    # 3. Create Summary Report
    with open(os.path.join(folder_name, "audit_summary.txt"), "w") as f:
        f.write(f"Audit Export Generated: {datetime.now()}\n")
        f.write(f"Source Dataset: {csv_path}\n")
    
    return folder_name