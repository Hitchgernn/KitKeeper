"""KitKeeper Lambda entry point.

One function serves all four routes of the HTTP API (payload format 2.0). Routing uses the
"METHOD /path" route key that API Gateway puts on every event.
"""
import base64
import json
import logging
import os
import uuid
from decimal import Decimal

from validation import is_overdue, validate_create

logger = logging.getLogger()
logger.setLevel(logging.INFO)

# Read once per container. Never hard-code the table name.
TABLE_NAME = os.environ.get("TABLE_NAME", "")

JSON_HEADERS = {"Content-Type": "application/json"}

_table = None


def get_table():
    """Create the DynamoDB table handle on first use, so unit tests need no AWS setup."""
    global _table
    if _table is None:
        import boto3  # included in the Lambda Python runtime

        _table = boto3.resource("dynamodb").Table(TABLE_NAME)
    return _table


def _json_default(value):
    # DynamoDB returns numbers as Decimal. Loans have no numeric fields, but stay safe.
    if isinstance(value, Decimal):
        return int(value) if value == value.to_integral_value() else float(value)
    raise TypeError(f"cannot serialise {type(value).__name__}")


def response(status, body=None):
    """Build an API Gateway response. 204 has no body, everything else is JSON."""
    if status == 204 or body is None:
        return {"statusCode": status, "headers": JSON_HEADERS, "body": ""}
    return {"statusCode": status, "headers": JSON_HEADERS, "body": json.dumps(body, default=_json_default)}


def error(status, message):
    return response(status, {"error": message})


def parse_body(event):
    """Return (payload, error_message). Handles base64 bodies. Never logs the body."""
    raw = event.get("body")
    if raw is None or raw == "":
        return None, "request body must be valid JSON"
    if event.get("isBase64Encoded"):
        try:
            raw = base64.b64decode(raw).decode("utf-8")
        except (ValueError, UnicodeDecodeError):
            return None, "request body must be valid JSON"
    try:
        return json.loads(raw), None
    except json.JSONDecodeError:
        return None, "request body must be valid JSON"


def present(item):
    """Add the derived overdue flag. It is computed on every read and never stored."""
    out = dict(item)
    out["overdue"] = is_overdue(out)
    return out


def create_loan(event):
    payload, problem = parse_body(event)
    if problem:
        return error(400, problem)
    item, errors = validate_create(payload)
    if errors:
        return error(400, "; ".join(errors))
    item["loanId"] = str(uuid.uuid4())  # generated here, never taken from the client
    get_table().put_item(Item=item, ConditionExpression="attribute_not_exists(loanId)")
    return response(201, present(item))


def loan_id_from(event):
    return ((event.get("pathParameters") or {}).get("loanId") or "").strip()


def get_loan(event):
    loan_id = loan_id_from(event)
    if not loan_id:
        return error(400, "loanId is required")
    item = get_table().get_item(Key={"loanId": loan_id}).get("Item")
    if item is None:
        return error(404, "loan not found")
    return response(200, present(item))


def not_implemented(event):
    return error(501, "not implemented yet")


# route key -> handler
ROUTES = {
    "POST /loans": create_loan,
    "GET /loans/{loanId}": get_loan,
    "PUT /loans/{loanId}": not_implemented,
    "DELETE /loans/{loanId}": not_implemented,
}


def lambda_handler(event, context):
    route_key = event.get("routeKey", "")
    handler = ROUTES.get(route_key)
    if handler is None:
        return error(404, "route not found")
    try:
        return handler(event)
    except Exception:
        # Details go to the logs only. The request body is never logged (it contains emails).
        logger.exception("unhandled error on %s", route_key)
        return error(500, "internal server error")
