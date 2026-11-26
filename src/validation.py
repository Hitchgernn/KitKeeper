"""Pure validation helpers for KitKeeper. No AWS calls, so they can be unit tested anywhere.

Each validator returns (result, errors). If errors is not empty, result must not be used.
Only whitelisted fields are ever copied. Server-controlled fields (loanId, status on create,
returnedAt on create) can never be set by the client.
"""
import re
from datetime import date

STATUSES = ("BORROWED", "RETURNED")
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")

CREATE_REQUIRED = ("equipmentName", "borrowerName", "borrowerEmail", "dueDate")
CREATE_OPTIONAL = ("category", "loanDate", "notes")


def parse_date(value):
    """Return a date for a strict YYYY-MM-DD string, otherwise None."""
    if not isinstance(value, str) or not DATE_RE.match(value):
        return None
    try:
        return date.fromisoformat(value)
    except ValueError:
        return None


def is_valid_email(value):
    return isinstance(value, str) and len(value) <= 254 and bool(EMAIL_RE.match(value))


def _clean_text(payload, field, errors, required):
    value = payload.get(field)
    if value is None:
        if required:
            errors.append(f"{field} is required")
        return None
    if not isinstance(value, str):
        errors.append(f"{field} must be a string")
        return None
    value = value.strip()
    if required and not value:
        errors.append(f"{field} must not be empty")
        return None
    return value


def validate_create(payload, today=None):
    """Validate the body of POST /loans. Returns (item_fields, errors)."""
    today = today or date.today()
    errors = []
    if not isinstance(payload, dict):
        return None, ["body must be a JSON object"]

    item = {}
    for field in ("equipmentName", "borrowerName"):
        value = _clean_text(payload, field, errors, required=True)
        if value is not None:
            item[field] = value

    email = _clean_text(payload, "borrowerEmail", errors, required=True)
    if email is not None:
        if is_valid_email(email):
            item["borrowerEmail"] = email
        else:
            errors.append("borrowerEmail is not a valid email address")

    for field in ("category", "notes"):
        value = _clean_text(payload, field, errors, required=False)
        if value:
            item[field] = value

    loan_date = today
    if payload.get("loanDate") is not None:
        loan_date = parse_date(payload["loanDate"])
        if loan_date is None:
            errors.append("loanDate must be a date in YYYY-MM-DD format")
    due_raw = payload.get("dueDate")
    due_date = None
    if due_raw is None:
        errors.append("dueDate is required")
    else:
        due_date = parse_date(due_raw)
        if due_date is None:
            errors.append("dueDate must be a date in YYYY-MM-DD format")
    if loan_date and due_date and due_date < loan_date:
        errors.append("dueDate must not be before loanDate")

    if errors:
        return None, errors
    item["loanDate"] = loan_date.isoformat()
    item["dueDate"] = due_date.isoformat()
    item["status"] = "BORROWED"
    return item, []


def validate_update(payload, today=None):
    """Validate the body of PUT /loans/{loanId}.

    Only status, returnedAt and dueDate can change. Returns ({"set": {...}, "remove": [...]}, errors).
    Marking a loan RETURNED without returnedAt sets returnedAt to today.
    Setting it back to BORROWED clears returnedAt.
    """
    today = today or date.today()
    errors = []
    if not isinstance(payload, dict):
        return None, ["body must be a JSON object"]

    to_set, to_remove = {}, []
    status = payload.get("status")
    if status is not None:
        if status not in STATUSES:
            errors.append("status must be BORROWED or RETURNED")
            status = None

    if "returnedAt" in payload and payload["returnedAt"] is not None:
        returned = parse_date(payload["returnedAt"])
        if returned is None:
            errors.append("returnedAt must be a date in YYYY-MM-DD format")
        elif status != "RETURNED":
            errors.append("returnedAt can only be set together with status RETURNED")
        else:
            to_set["returnedAt"] = returned.isoformat()

    if status == "RETURNED":
        to_set["status"] = "RETURNED"
        to_set.setdefault("returnedAt", today.isoformat())
    elif status == "BORROWED":
        to_set["status"] = "BORROWED"
        to_remove.append("returnedAt")

    if payload.get("dueDate") is not None:
        due = parse_date(payload["dueDate"])
        if due is None:
            errors.append("dueDate must be a date in YYYY-MM-DD format")
        else:
            to_set["dueDate"] = due.isoformat()

    if not errors and not to_set and not to_remove:
        errors.append("nothing to update: send status, returnedAt or dueDate")
    if errors:
        return None, errors
    return {"set": to_set, "remove": to_remove}, []


def is_overdue(item, today=None):
    """A loan is overdue when it is still BORROWED and its due date has passed. Never stored."""
    today = today or date.today()
    due = parse_date(item.get("dueDate"))
    return item.get("status") == "BORROWED" and due is not None and due < today
