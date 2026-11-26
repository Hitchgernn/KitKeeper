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
