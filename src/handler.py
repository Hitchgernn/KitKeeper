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

from botocore.exceptions import ClientError  # included in the Lambda Python runtime

from validation import is_overdue, validate_create, validate_update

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


def update_loan(event):
    """Mark a loan returned or extend its due date. Only whitelisted fields can change."""
    loan_id = loan_id_from(event)
    if not loan_id:
        return error(400, "loanId is required")
    payload, problem = parse_body(event)
    if problem:
        return error(400, problem)
    changes, errors = validate_update(payload)
    if errors:
        return error(400, "; ".join(errors))

    names, values = {}, {}
    set_parts, remove_parts = [], []
    for i, (field, value) in enumerate(changes["set"].items()):
        names[f"#s{i}"] = field
        values[f":s{i}"] = value
        set_parts.append(f"#s{i} = :s{i}")
    for j, field in enumerate(changes["remove"]):
        names[f"#r{j}"] = field
        remove_parts.append(f"#r{j}")
    expression = ""
    if set_parts:
        expression += "SET " + ", ".join(set_parts)
    if remove_parts:
        expression += (" " if expression else "") + "REMOVE " + ", ".join(remove_parts)

    # The condition stops PUT from creating a record when the id does not exist.
    condition = "attribute_exists(loanId)"
    if "dueDate" in changes["set"]:
        names["#loanDate"] = "loanDate"
        values[":dueCheck"] = changes["set"]["dueDate"]
        condition += " AND #loanDate <= :dueCheck"

    table = get_table()
    kwargs = {
        "Key": {"loanId": loan_id},
        "UpdateExpression": expression,
        "ConditionExpression": condition,
        "ExpressionAttributeNames": names,
        "ReturnValues": "ALL_NEW",
    }
    if values:
        kwargs["ExpressionAttributeValues"] = values
    try:
        result = table.update_item(**kwargs)
    except ClientError as exc:
        if exc.response["Error"]["Code"] != "ConditionalCheckFailedException":
            raise
        # Either the loan does not exist (404) or the new dueDate is before loanDate (400).
        if table.get_item(Key={"loanId": loan_id}).get("Item") is None:
            return error(404, "loan not found")
        return error(400, "dueDate must not be before loanDate")
    return response(200, present(result["Attributes"]))


def delete_loan(event):
    loan_id = loan_id_from(event)
    if not loan_id:
        return error(400, "loanId is required")
    try:
        get_table().delete_item(Key={"loanId": loan_id}, ConditionExpression="attribute_exists(loanId)")
    except ClientError as exc:
        if exc.response["Error"]["Code"] == "ConditionalCheckFailedException":
            return error(404, "loan not found")
        raise
    return response(204)


# route key -> handler
ROUTES = {
    "POST /loans": create_loan,
    "GET /loans/{loanId}": get_loan,
    "PUT /loans/{loanId}": update_loan,
    "DELETE /loans/{loanId}": delete_loan,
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
