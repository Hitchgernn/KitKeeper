"""Unit tests for src/validation.py. Run with: python -m pytest. No AWS needed."""
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

import validation as v  # noqa: E402

TODAY = date(2026, 12, 9)


def valid_payload(**overrides):
    payload = {
        "equipmentName": "Arduino Uno kit",
        "borrowerName": "Sari Dewi",
        "borrowerEmail": "sari@example.com",
        "dueDate": "2026-12-16",
    }
    payload.update(overrides)
    return payload


# --- parse_date and is_valid_email -----------------------------------------

def test_parse_date_accepts_strict_iso():
    assert v.parse_date("2026-12-09") == date(2026, 12, 9)


def test_parse_date_rejects_other_formats_and_impossible_dates():
    for bad in ("20261209", "2026-13-01", "2026-02-30", "09/12/2026", "", None, 20261209):
        assert v.parse_date(bad) is None


def test_email_check():
    assert v.is_valid_email("a@b.co")
    for bad in ("", "no-at-sign", "a@b", "a b@c.com", None, 5):
        assert not v.is_valid_email(bad)


# --- validate_create --------------------------------------------------------

def test_create_valid_minimal_sets_defaults():
    item, errors = v.validate_create(valid_payload(), TODAY)
    assert errors == []
    assert item["status"] == "BORROWED"
    assert item["loanDate"] == "2026-12-09"
    assert "returnedAt" not in item


def test_create_trims_text_and_keeps_optional_fields():
    item, errors = v.validate_create(
        valid_payload(equipmentName="  Multimeter  ", category="Tools", notes="Lab 2"), TODAY)
    assert errors == []
    assert item["equipmentName"] == "Multimeter"
    assert item["category"] == "Tools"
    assert item["notes"] == "Lab 2"


def test_create_reports_every_missing_required_field():
    item, errors = v.validate_create({}, TODAY)
    assert item is None
    for field in ("equipmentName", "borrowerName", "borrowerEmail", "dueDate"):
        assert any(field in e for e in errors), field


def test_create_rejects_empty_and_non_string_text():
    _, errors = v.validate_create(valid_payload(equipmentName="   ", borrowerName=42), TODAY)
    assert any("equipmentName must not be empty" in e for e in errors)
    assert any("borrowerName must be a string" in e for e in errors)


def test_create_rejects_bad_email():
    _, errors = v.validate_create(valid_payload(borrowerEmail="not-an-email"), TODAY)
    assert any("borrowerEmail" in e for e in errors)


def test_create_rejects_due_date_before_loan_date():
    _, errors = v.validate_create(valid_payload(loanDate="2026-12-10", dueDate="2026-12-09"), TODAY)
    assert any("before loanDate" in e for e in errors)


def test_create_allows_due_date_equal_to_loan_date():
    item, errors = v.validate_create(valid_payload(loanDate="2026-12-09", dueDate="2026-12-09"), TODAY)
    assert errors == [] and item["dueDate"] == "2026-12-09"


def test_create_rejects_bad_date_formats():
    _, errors = v.validate_create(valid_payload(loanDate="9 Dec", dueDate="soon"), TODAY)
    assert any("loanDate" in e for e in errors)
    assert any("dueDate" in e for e in errors)


def test_create_ignores_server_controlled_fields():
    item, errors = v.validate_create(
        valid_payload(loanId="evil", status="RETURNED", returnedAt="2026-01-01", extra="x"), TODAY)
    assert errors == []
    assert "loanId" not in item and "extra" not in item and "returnedAt" not in item
    assert item["status"] == "BORROWED"


def test_create_rejects_non_object_body():
    for bad in (None, [], "text", 5):
        item, errors = v.validate_create(bad, TODAY)
        assert item is None and errors == ["body must be a JSON object"]


# --- validate_update --------------------------------------------------------

def test_update_mark_returned_defaults_returned_at_to_today():
    result, errors = v.validate_update({"status": "RETURNED"}, TODAY)
    assert errors == []
    assert result == {"set": {"status": "RETURNED", "returnedAt": "2026-12-09"}, "remove": []}


def test_update_mark_returned_with_explicit_date():
    result, errors = v.validate_update({"status": "RETURNED", "returnedAt": "2026-12-08"}, TODAY)
    assert errors == [] and result["set"]["returnedAt"] == "2026-12-08"


def test_update_extend_due_date_only():
    result, errors = v.validate_update({"dueDate": "2026-12-30"}, TODAY)
    assert errors == [] and result == {"set": {"dueDate": "2026-12-30"}, "remove": []}


def test_update_back_to_borrowed_clears_returned_at():
    result, errors = v.validate_update({"status": "BORROWED"}, TODAY)
    assert errors == []
    assert result == {"set": {"status": "BORROWED"}, "remove": ["returnedAt"]}


def test_update_rejects_returned_at_without_returned_status():
    _, errors = v.validate_update({"returnedAt": "2026-12-08"}, TODAY)
    assert any("returnedAt" in e for e in errors)


def test_update_rejects_bad_status_and_dates():
    _, errors = v.validate_update({"status": "LOST", "dueDate": "tomorrow"}, TODAY)
    assert any("status" in e for e in errors)
    assert any("dueDate" in e for e in errors)


def test_update_whitelists_fields():
    # loanId and borrowerEmail cannot be changed through PUT.
    result, errors = v.validate_update({"loanId": "x", "borrowerEmail": "x@y.z"}, TODAY)
    assert result is None
    assert errors == ["nothing to update: send status, returnedAt or dueDate"]


def test_update_rejects_non_object_body():
    result, errors = v.validate_update("nope", TODAY)
    assert result is None and errors == ["body must be a JSON object"]


# --- is_overdue -------------------------------------------------------------

def test_overdue_only_when_borrowed_and_past_due():
    assert v.is_overdue({"status": "BORROWED", "dueDate": "2026-12-08"}, TODAY)
    assert not v.is_overdue({"status": "BORROWED", "dueDate": "2026-12-09"}, TODAY)
    assert not v.is_overdue({"status": "BORROWED", "dueDate": "2026-12-10"}, TODAY)
    assert not v.is_overdue({"status": "RETURNED", "dueDate": "2026-01-01"}, TODAY)
    assert not v.is_overdue({"status": "BORROWED"}, TODAY)
