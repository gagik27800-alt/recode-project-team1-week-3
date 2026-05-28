"""
csv_validator.py
----------------
Validates a ticket-list CSV file and loads it as a list of Ticket objects.

Required CSV columns (case-insensitive):
    code      – unique ticket identifier  (e.g. NG2546)
    category  – ticket category           (vip / general / backstage)
    status    – current ticket status     (valid / used / invalid)

Validation rules
----------------
1. File must exist and be readable.
2. File must contain all required columns (extra columns are ignored).
3. No required field may be empty / NaN.
4. Every code must be unique (no duplicates).
5. Every value in 'category' must be an allowed TicketCategory value.
6. Every value in 'status'   must be an allowed TicketStatus value.
7. Every code must match the pattern: 2 letters + 4 digits (e.g. NG2546).
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import List

import pandas as pd

from models.ticket import Ticket, TicketCategory, TicketStatus


# --------------------------------------------------------------------------- #
#  Constants                                                                   #
# --------------------------------------------------------------------------- #

REQUIRED_COLUMNS = {"code", "category", "status"}
CODE_PATTERN = re.compile(r"^[A-Za-z]{2}\d{4}$")

ALLOWED_CATEGORIES = {c.value for c in TicketCategory}
ALLOWED_STATUSES = {s.value for s in TicketStatus}


# --------------------------------------------------------------------------- #
#  Result dataclass                                                             #
# --------------------------------------------------------------------------- #

@dataclass
class ValidationResult:
    """Holds the outcome of a CSV validation run."""
    is_valid: bool = True
    errors: List[str] = field(default_factory=list)
    tickets: List[Ticket] = field(default_factory=list)

    def add_error(self, message: str) -> None:
        self.errors.append(message)
        self.is_valid = False

    def summary(self) -> str:
        if self.is_valid:
            return f"✅ CSV is valid. {len(self.tickets)} ticket(s) loaded."
        lines = [f"❌ CSV validation failed with {len(self.errors)} error(s):"]
        for i, err in enumerate(self.errors, 1):
            lines.append(f"  {i}. {err}")
        return "\n".join(lines)


# --------------------------------------------------------------------------- #
#  Main validator function                                                     #
# --------------------------------------------------------------------------- #

def validate_csv(filepath: str | Path) -> ValidationResult:
    """
    Validate the ticket CSV file at *filepath*.

    Returns a ValidationResult with:
        - is_valid : True if all checks pass
        - errors   : list of human-readable error messages
        - tickets  : list of Ticket objects (only populated when is_valid=True)
    """
    result = ValidationResult()
    path = Path(filepath)

    # ------------------------------------------------------------------ #
    # 1. File existence                                                    #
    # ------------------------------------------------------------------ #
    if not path.exists():
        result.add_error(f"File not found: '{path}'")
        return result  # can't continue without a file

    if path.suffix.lower() != ".csv":
        result.add_error(f"Expected a .csv file, got: '{path.suffix}'")
        return result

    # ------------------------------------------------------------------ #
    # 2. Load with pandas                                                  #
    # ------------------------------------------------------------------ #
    try:
        df = pd.read_csv(path, dtype=str)
    except Exception as exc:
        result.add_error(f"Could not read CSV: {exc}")
        return result

    # Normalize column names (strip whitespace, lower-case)
    df.columns = [col.strip().lower() for col in df.columns]

    # ------------------------------------------------------------------ #
    # 3. Required columns present                                          #
    # ------------------------------------------------------------------ #
    missing_cols = REQUIRED_COLUMNS - set(df.columns)
    if missing_cols:
        result.add_error(
            f"Missing required column(s): {sorted(missing_cols)}. "
            f"Required: {sorted(REQUIRED_COLUMNS)}"
        )
        return result  # can't continue without required columns

    # Keep only the columns we care about (in a predictable order)
    df = df[["code", "category", "status"]].copy()

    # ------------------------------------------------------------------ #
    # 4. No empty / NaN values in required fields                         #
    # ------------------------------------------------------------------ #
    for col in ["code", "category", "status"]:
        df[col] = df[col].str.strip()          # strip whitespace
        empty_rows = df.index[df[col].isna() | (df[col] == "")].tolist()
        if empty_rows:
            # Convert to 1-based row numbers for user-friendly output
            rows_human = [r + 2 for r in empty_rows]  # +1 header, +1 0-index
            result.add_error(
                f"Empty value(s) in column '{col}' at row(s): {rows_human}"
            )

    # Stop here if we already have errors (row-level checks won't be meaningful)
    if not result.is_valid:
        return result

    # ------------------------------------------------------------------ #
    # 5. Duplicate codes                                                   #
    # ------------------------------------------------------------------ #
    codes_upper = df["code"].str.upper()
    duplicates = codes_upper[codes_upper.duplicated(keep=False)].unique().tolist()
    if duplicates:
        result.add_error(
            f"Duplicate ticket code(s) found: {duplicates}"
        )

    # ------------------------------------------------------------------ #
    # 6. Code format validation                                            #
    # ------------------------------------------------------------------ #
    bad_codes = df["code"][~df["code"].str.match(CODE_PATTERN.pattern, case=False)]
    if not bad_codes.empty:
        for idx, code in bad_codes.items():
            result.add_error(
                f"Row {idx + 2}: invalid code format '{code}'. "
                "Expected 2 letters + 4 digits (e.g. NG2546)."
            )

    # ------------------------------------------------------------------ #
    # 7. Category values                                                   #
    # ------------------------------------------------------------------ #
    bad_cats = df["category"][~df["category"].str.lower().isin(ALLOWED_CATEGORIES)]
    if not bad_cats.empty:
        for idx, cat in bad_cats.items():
            result.add_error(
                f"Row {idx + 2}: invalid category '{cat}'. "
                f"Allowed: {sorted(ALLOWED_CATEGORIES)}"
            )

    # ------------------------------------------------------------------ #
    # 8. Status values                                                     #
    # ------------------------------------------------------------------ #
    bad_stats = df["status"][~df["status"].str.lower().isin(ALLOWED_STATUSES)]
    if not bad_stats.empty:
        for idx, stat in bad_stats.items():
            result.add_error(
                f"Row {idx + 2}: invalid status '{stat}'. "
                f"Allowed: {sorted(ALLOWED_STATUSES)}"
            )

    # ------------------------------------------------------------------ #
    # 9. Build Ticket objects (only when fully valid)                      #
    # ------------------------------------------------------------------ #
    if result.is_valid:
        for _, row in df.iterrows():
            ticket = Ticket(
                code=row["code"],
                category=TicketCategory(row["category"].lower()),
                status=TicketStatus(row["status"].lower()),
            )
            result.tickets.append(ticket)

    return result
