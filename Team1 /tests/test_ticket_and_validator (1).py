"""
Tests for:
  - models/ticket.py       (Ticket data model)
  - validators/csv_validator.py  (CSV validation)
"""

import csv
import os
import tempfile
from pathlib import Path

import pytest

from models import Ticket, Category, Status
from validator import validate_csv

# =========================================================================== #
#  Ticket model tests                                                          #
# =========================================================================== #

class TestTicketModel:

    def test_valid_ticket_creation(self):
        t = Ticket(code="NG2546", category=Category.GENERAL, status=Status.VALID)
        assert t.code == "NG2546"
        assert t.category == Category.GENERAL
        assert t.status == Status.VALID

    def test_code_is_normalized_to_uppercase(self):
        t = Ticket(code="ng2546", category="general", status="valid")
        assert t.code == "NG2546"

    def test_invalid_code_format_raises(self):
        with pytest.raises(ValueError, match="Invalid ticket code format"):
            Ticket(code="TOOLONG", category="general", status="valid")

    def test_invalid_code_only_letters_raises(self):
        with pytest.raises(ValueError):
            Ticket(code="ABCDEF", category="general", status="valid")

    def test_invalid_category_raises(self):
        with pytest.raises(ValueError, match="Invalid category"):
            Ticket(code="AB1234", category="unknown", status="valid")

    def test_invalid_status_raises(self):
        with pytest.raises(ValueError, match="Invalid status"):
            Ticket(code="AB1234", category="general", status="pending")

    def test_is_valid_returns_true_for_valid_status(self):
        t = Ticket(code="AB1234", category="vip", status="valid")
        assert t.is_valid() is True

    def test_is_valid_returns_false_for_used(self):
        t = Ticket(code="AB1234", category="vip", status="used")
        assert t.is_valid() is False

    def test_mark_as_used(self):
        t = Ticket(code="AB1234", category="vip", status="valid")
        t.mark_as_used()
        assert t.status == Status.USED
        assert t.is_valid() is False

    def test_to_dict(self):
        t = Ticket(code="AB1234", category="vip", status="valid")
        d = t.to_dict()
        assert d == {"code": "AB1234", "category": "vip", "status": "valid"}

    def test_string_category_and_status_are_coerced(self):
        t = Ticket(code="AB1234", category="backstage", status="invalid")
        assert t.category == Category.BACKSTAGE
        assert t.status == Status.INVALID


# =========================================================================== #
#  CSV validator tests                                                         #
# =========================================================================== #

def _write_csv(rows: list[dict], tmpdir) -> Path:
    """Helper: write rows to a temp CSV and return its path."""
    path = Path(tmpdir) / "dataset.csv"
    if rows:
        with open(path, "w", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=rows[0].keys())
            writer.writeheader()
            writer.writerows(rows)
    else:
        path.write_text("")
    return path


class TestCsvValidator:

    def test_valid_csv_loads_tickets(self, tmp_path):
        path = _write_csv([
            {"code": "NG2546", "category": "general", "status": "valid"},
            {"code": "AB1234", "category": "vip",     "status": "used"},
        ], tmp_path)
        result = validate_csv(path)
        assert result.is_valid
        assert len(result.tickets) == 2

    def test_file_not_found(self, tmp_path):
        result = validate_csv(tmp_path / "missing.csv")
        assert not result.is_valid
        assert any("not found" in e for e in result.errors)

    def test_missing_column(self, tmp_path):
        path = _write_csv([
            {"code": "NG2546", "category": "general"},   # 'status' missing
        ], tmp_path)
        result = validate_csv(path)
        assert not result.is_valid
        assert any("status" in e for e in result.errors)

    def test_duplicate_codes(self, tmp_path):
        path = _write_csv([
            {"code": "NG2546", "category": "general", "status": "valid"},
            {"code": "NG2546", "category": "vip",     "status": "valid"},
        ], tmp_path)
        result = validate_csv(path)
        assert not result.is_valid
        assert any("Duplicate" in e for e in result.errors)

    def test_empty_code_field(self, tmp_path):
        path = _write_csv([
            {"code": "",       "category": "general", "status": "valid"},
            {"code": "AB1234", "category": "vip",     "status": "valid"},
        ], tmp_path)
        result = validate_csv(path)
        assert not result.is_valid
        assert any("code" in e for e in result.errors)

    def test_invalid_code_format(self, tmp_path):
        path = _write_csv([
            {"code": "BADCODE!", "category": "general", "status": "valid"},
        ], tmp_path)
        result = validate_csv(path)
        assert not result.is_valid
        assert any("invalid code format" in e for e in result.errors)

    def test_invalid_category(self, tmp_path):
        path = _write_csv([
            {"code": "AB1234", "category": "platinum", "status": "valid"},
        ], tmp_path)
        result = validate_csv(path)
        assert not result.is_valid
        assert any("category" in e for e in result.errors)

    def test_invalid_status(self, tmp_path):
        path = _write_csv([
            {"code": "AB1234", "category": "general", "status": "pending"},
        ], tmp_path)
        result = validate_csv(path)
        assert not result.is_valid
        assert any("status" in e for e in result.errors)

    def test_codes_are_case_insensitive_for_duplicates(self, tmp_path):
        path = _write_csv([
            {"code": "ab1234", "category": "general", "status": "valid"},
            {"code": "AB1234", "category": "vip",     "status": "valid"},
        ], tmp_path)
        result = validate_csv(path)
        assert not result.is_valid
        assert any("Duplicate" in e for e in result.errors)

    def test_extra_columns_are_ignored(self, tmp_path):
        path = _write_csv([
            {"code": "AB1234", "category": "general", "status": "valid", "extra": "ignored"},
        ], tmp_path)
        result = validate_csv(path)
        assert result.is_valid

    def test_summary_on_success(self, tmp_path):
        path = _write_csv([
            {"code": "AB1234", "category": "general", "status": "valid"},
        ], tmp_path)
        result = validate_csv(path)
        assert "✅" in result.summary()

    def test_summary_on_failure(self, tmp_path):
        path = _write_csv([
            {"code": "BAD", "category": "general", "status": "valid"},
        ], tmp_path)
        result = validate_csv(path)
        assert "❌" in result.summary()
