import pandas as pd
import re

def validate_csv(file_path, extra_categories=None):
    try:
        # Load code column as string to prevent 12-digit truncation
        df = pd.read_csv(file_path, dtype={'code': str})
        df['code'] = df['code'].str.strip()
        
        # Check for empty values
        if df.isnull().values.any():
            raise ValueError("CSV contains empty fields.")
            
        return df
    except Exception as e:
        raise ValueError(f"Error loading CSV: {e}")

def is_valid_format(code: str) -> bool:
    """Requirement: Flags abnormal format. Must be exactly 12 digits."""
    return bool(re.fullmatch(r'\d{12}', str(code).strip()))

def detect_suspicious(code: str, history: list) -> bool:
    """Requirement: Suspicious-pattern detection for near-matches/repeats."""
    # Check for direct repeats of failed attempts
    recent_attempts = [h for h in history[-10:] if h['code'] == code]
    if len(recent_attempts) >= 2:
        return True
    
    # Check for near-matches (11 out of 12 digits identical)
    for entry in history[-20:]:
        diff_count = sum(1 for a, b in zip(code, entry['code']) if a != b)
        if diff_count == 1:
            return True
            
    return False