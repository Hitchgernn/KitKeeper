"""Routing tests for src/handler.py. No AWS needed."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

import handler  # noqa: E402


def call(route_key):
    return handler.lambda_handler({"routeKey": route_key}, None)


def test_unknown_route_is_404_json():
    r = call("PATCH /nope")
    assert r["statusCode"] == 404
    assert r["headers"]["Content-Type"] == "application/json"
    assert json.loads(r["body"]) == {"error": "route not found"}


def test_all_four_routes_are_registered():
    for key in ("POST /loans", "GET /loans/{loanId}", "PUT /loans/{loanId}", "DELETE /loans/{loanId}"):
        assert key in handler.ROUTES


def test_unexpected_error_is_generic_500(monkeypatch):
    def boom(event):
        raise RuntimeError("secret detail")

    monkeypatch.setitem(handler.ROUTES, "POST /loans", boom)
    r = call("POST /loans")
    assert r["statusCode"] == 500
    assert json.loads(r["body"]) == {"error": "internal server error"}
    assert "secret detail" not in r["body"]


def test_204_has_empty_body():
    r = handler.response(204)
    assert r["statusCode"] == 204 and r["body"] == ""
