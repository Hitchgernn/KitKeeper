"""KitKeeper Lambda entry point.

One function serves all four routes of the HTTP API (payload format 2.0). Routing uses the
"METHOD /path" route key that API Gateway puts on every event.

The CRUD handlers are stubs for now and answer 501. They are filled in one route at a time.
"""
import json
import logging
import os

logger = logging.getLogger()
logger.setLevel(logging.INFO)

# Read once per container. Never hard-code the table name.
TABLE_NAME = os.environ.get("TABLE_NAME", "")

JSON_HEADERS = {"Content-Type": "application/json"}


def response(status, body=None):
    """Build an API Gateway response. 204 has no body, everything else is JSON."""
    if status == 204 or body is None:
        return {"statusCode": status, "headers": JSON_HEADERS, "body": ""}
    return {"statusCode": status, "headers": JSON_HEADERS, "body": json.dumps(body)}


def error(status, message):
    return response(status, {"error": message})


def not_implemented(event):
    return error(501, "not implemented yet")


# route key -> handler
ROUTES = {
    "POST /loans": not_implemented,
    "GET /loans/{loanId}": not_implemented,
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
