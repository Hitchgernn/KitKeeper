"""End to end route tests against an emulated DynamoDB table (moto). No AWS needed."""
import base64
import json
import re

from conftest import VALID_LOAN, call, make_event
import handler

UUID_RE = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$")


# --- POST /loans ------------------------------------------------------------

def test_post_creates_loan_and_stores_it(table):
    status, body = call("POST /loans", body=VALID_LOAN)
    assert status == 201
    assert UUID_RE.match(body["loanId"])
    assert body["status"] == "BORROWED"
    assert body["overdue"] is False
    assert "returnedAt" not in body
    stored = table.get_item(Key={"loanId": body["loanId"]})["Item"]
    assert stored["equipmentName"] == "Arduino Uno kit"
    assert "overdue" not in stored  # derived, never stored


def test_post_ignores_client_supplied_loan_id_and_status(table):
    _, body = call("POST /loans", body={**VALID_LOAN, "loanId": "evil", "status": "RETURNED"})
    assert body["loanId"] != "evil"
    assert body["status"] == "BORROWED"


def test_post_missing_fields_is_400_and_writes_nothing(table):
    status, body = call("POST /loans", body={})
    assert status == 400
    assert "equipmentName is required" in body["error"]
    assert table.scan()["Count"] == 0


def test_post_invalid_json_is_400(table):
    status, body = call("POST /loans", raw_body="{bad")
    assert status == 400 and body == {"error": "request body must be valid JSON"}


def test_post_without_body_is_400(table):
    status, _ = call("POST /loans")
    assert status == 400


def test_post_base64_body_is_decoded(table):
    raw = base64.b64encode(json.dumps(VALID_LOAN).encode()).decode()
    event = make_event("POST /loans", raw_body=raw)
    event["isBase64Encoded"] = True
    result = handler.lambda_handler(event, None)
    assert result["statusCode"] == 201


def test_post_overdue_flag_for_past_due_date(table):
    _, body = call("POST /loans", body={**VALID_LOAN, "loanDate": "2020-01-01", "dueDate": "2020-01-02"})
    assert body["overdue"] is True


def test_responses_are_json(table):
    result = handler.lambda_handler(make_event("POST /loans", body=VALID_LOAN), None)
    assert result["headers"]["Content-Type"] == "application/json"


# --- GET /loans/{loanId} ----------------------------------------------------

def test_get_returns_the_loan(table):
    _, created = call("POST /loans", body=VALID_LOAN)
    status, body = call("GET /loans/{loanId}", loan_id=created["loanId"])
    assert status == 200
    assert body["loanId"] == created["loanId"]
    assert body["borrowerEmail"] == "sari@example.com"
    assert body["overdue"] is False


def test_get_unknown_id_is_404(table):
    status, body = call("GET /loans/{loanId}", loan_id="does-not-exist")
    assert status == 404 and body == {"error": "loan not found"}


def test_get_derives_overdue_on_read(table):
    table.put_item(Item={"loanId": "old", "equipmentName": "x", "borrowerName": "y",
                         "borrowerEmail": "a@b.co", "loanDate": "2020-01-01",
                         "dueDate": "2020-01-02", "status": "BORROWED"})
    _, body = call("GET /loans/{loanId}", loan_id="old")
    assert body["overdue"] is True


def test_get_returned_loan_is_not_overdue(table):
    table.put_item(Item={"loanId": "done", "equipmentName": "x", "borrowerName": "y",
                         "borrowerEmail": "a@b.co", "loanDate": "2020-01-01",
                         "dueDate": "2020-01-02", "status": "RETURNED", "returnedAt": "2020-01-02"})
    _, body = call("GET /loans/{loanId}", loan_id="done")
    assert body["overdue"] is False


def test_get_without_path_parameter_is_400(table):
    status, _ = call("GET /loans/{loanId}")
    assert status == 400


# --- PUT /loans/{loanId} ----------------------------------------------------

def make_loan(**overrides):
    _, body = call("POST /loans", body={**VALID_LOAN, **overrides})
    return body["loanId"]


def test_put_mark_returned_sets_returned_at_to_today(table):
    from datetime import date
    loan_id = make_loan()
    status, body = call("PUT /loans/{loanId}", loan_id=loan_id, body={"status": "RETURNED"})
    assert status == 200
    assert body["status"] == "RETURNED"
    assert body["returnedAt"] == date.today().isoformat()
    assert body["overdue"] is False
    assert table.get_item(Key={"loanId": loan_id})["Item"]["status"] == "RETURNED"


def test_put_mark_returned_with_explicit_date(table):
    loan_id = make_loan()
    _, body = call("PUT /loans/{loanId}", loan_id=loan_id,
                   body={"status": "RETURNED", "returnedAt": "2026-12-08"})
    assert body["returnedAt"] == "2026-12-08"


def test_put_extends_due_date(table):
    loan_id = make_loan()
    status, body = call("PUT /loans/{loanId}", loan_id=loan_id, body={"dueDate": "3000-01-15"})
    assert status == 200 and body["dueDate"] == "3000-01-15"
    assert body["status"] == "BORROWED"


def test_put_reopen_clears_returned_at(table):
    loan_id = make_loan()
    call("PUT /loans/{loanId}", loan_id=loan_id, body={"status": "RETURNED"})
    _, body = call("PUT /loans/{loanId}", loan_id=loan_id, body={"status": "BORROWED"})
    assert body["status"] == "BORROWED" and "returnedAt" not in body


def test_put_unknown_id_is_404_and_creates_nothing(table):
    status, body = call("PUT /loans/{loanId}", loan_id="ghost", body={"status": "RETURNED"})
    assert status == 404 and body == {"error": "loan not found"}
    assert table.scan()["Count"] == 0


def test_put_unknown_id_with_due_date_is_still_404(table):
    status, _ = call("PUT /loans/{loanId}", loan_id="ghost", body={"dueDate": "3000-01-15"})
    assert status == 404


def test_put_due_date_before_loan_date_is_400_and_unchanged(table):
    loan_id = make_loan(loanDate="2026-12-10", dueDate="2026-12-20")
    status, body = call("PUT /loans/{loanId}", loan_id=loan_id, body={"dueDate": "2026-12-01"})
    assert status == 400 and "before loanDate" in body["error"]
    assert table.get_item(Key={"loanId": loan_id})["Item"]["dueDate"] == "2026-12-20"


def test_put_cannot_change_loan_id_or_other_fields(table):
    loan_id = make_loan()
    status, _ = call("PUT /loans/{loanId}", loan_id=loan_id, body={"loanId": "x", "borrowerEmail": "x@y.z"})
    assert status == 400
    status, body = call("PUT /loans/{loanId}", loan_id=loan_id,
                        body={"loanId": "x", "borrowerName": "Hacker", "dueDate": "3000-01-15"})
    assert status == 200
    assert body["loanId"] == loan_id and body["borrowerName"] == "Sari Dewi"


def test_put_bad_input_is_400(table):
    loan_id = make_loan()
    assert call("PUT /loans/{loanId}", loan_id=loan_id, body={"status": "LOST"})[0] == 400
    assert call("PUT /loans/{loanId}", loan_id=loan_id, raw_body="{bad")[0] == 400
    assert call("PUT /loans/{loanId}", loan_id=loan_id)[0] == 400


# --- DELETE /loans/{loanId} -------------------------------------------------

def test_delete_removes_the_loan_with_204_and_no_body(table):
    loan_id = make_loan()
    result = handler.lambda_handler(make_event("DELETE /loans/{loanId}", loan_id=loan_id), None)
    assert result["statusCode"] == 204 and result["body"] == ""
    assert "Item" not in table.get_item(Key={"loanId": loan_id})
    assert call("GET /loans/{loanId}", loan_id=loan_id)[0] == 404


def test_delete_unknown_id_is_404(table):
    status, body = call("DELETE /loans/{loanId}", loan_id="ghost")
    assert status == 404 and body == {"error": "loan not found"}


def test_delete_only_removes_the_requested_loan(table):
    keep, drop = make_loan(), make_loan()
    call("DELETE /loans/{loanId}", loan_id=drop)
    assert call("GET /loans/{loanId}", loan_id=keep)[0] == 200


def test_delete_twice_second_is_404(table):
    loan_id = make_loan()
    assert handler.lambda_handler(make_event("DELETE /loans/{loanId}", loan_id=loan_id), None)["statusCode"] == 204
    assert call("DELETE /loans/{loanId}", loan_id=loan_id)[0] == 404


def test_delete_without_path_parameter_is_400(table):
    assert call("DELETE /loans/{loanId}")[0] == 400
