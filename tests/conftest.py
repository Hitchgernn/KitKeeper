"""Shared fixtures. DynamoDB is emulated by moto, so no AWS account or network is needed."""
import json
import sys
from pathlib import Path

import boto3
import pytest
from moto import mock_aws

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

import handler  # noqa: E402

TABLE = "KitKeeperLoans"


@pytest.fixture
def table(monkeypatch):
    """An empty KitKeeperLoans table, wired into the handler."""
    for name, value in (("AWS_ACCESS_KEY_ID", "testing"), ("AWS_SECRET_ACCESS_KEY", "testing"),
                        ("AWS_DEFAULT_REGION", "ap-southeast-1")):
        monkeypatch.setenv(name, value)
    with mock_aws():
        ddb = boto3.resource("dynamodb", region_name="ap-southeast-1")
        t = ddb.create_table(
            TableName=TABLE,
            KeySchema=[{"AttributeName": "loanId", "KeyType": "HASH"}],
            AttributeDefinitions=[{"AttributeName": "loanId", "AttributeType": "S"}],
            BillingMode="PAY_PER_REQUEST",
        )
        monkeypatch.setattr(handler, "TABLE_NAME", TABLE)
        monkeypatch.setattr(handler, "_table", None)
        yield t


def make_event(route_key, body=None, loan_id=None, raw_body=None):
    """Build an API Gateway HTTP API (payload 2.0) event."""
    event = {"routeKey": route_key, "requestContext": {"http": {"method": route_key.split()[0]}}}
    if loan_id is not None:
        event["pathParameters"] = {"loanId": loan_id}
    if raw_body is not None:
        event["body"] = raw_body
    elif body is not None:
        event["body"] = json.dumps(body)
    return event


def call(route_key, **kwargs):
    """Invoke the handler and return (status, parsed_body_or_None)."""
    result = handler.lambda_handler(make_event(route_key, **kwargs), None)
    text = result["body"]
    return result["statusCode"], (json.loads(text) if text else None)


VALID_LOAN = {
    "equipmentName": "Arduino Uno kit",
    "borrowerName": "Sari Dewi",
    "borrowerEmail": "sari@example.com",
    "dueDate": "2999-12-31",
}
