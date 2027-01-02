import asyncio
import json

import httpx
import pytest

from home_expense_mcp.client import ApiError, HomeExpenseClient, Settings
from home_expense_mcp.server import create_server

SETTINGS = Settings(email="a@example.com", password="pw-12345678")


def make_client(handler):
    return HomeExpenseClient(SETTINGS, transport=httpx.MockTransport(handler))


def backend(calls, expire_first_session=False):
    state = {"expired": expire_first_session}

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        if request.url.path == "/api/auth/login":
            return httpx.Response(200, json={"csrf": "csrf-token"})
        if state["expired"]:
            state["expired"] = False
            return httpx.Response(401, json={"detail": "Sign in to continue"})
        return httpx.Response(200, json={"path": request.url.path})

    return handler


def tool_names(server):
    return {t.name for t in asyncio.run(server.list_tools())}


def test_read_only_by_default_hides_write_tools():
    names = tool_names(create_server(make_client(backend([])), writes=False))
    assert "get_report" in names and "set_expense" not in names and "pay_obligation" not in names


def test_writes_flag_registers_write_tools():
    names = tool_names(create_server(make_client(backend([])), writes=True))
    assert {"set_expense", "remove_expense", "add_staff", "pay_obligation"} <= names


def test_get_sends_no_csrf_requirement_but_logs_in_and_filters_empty_params():
    calls = []
    client = make_client(backend(calls))
    client.request("GET", "/reports", params={"period": None})
    assert calls[-1].url.query == b""
    assert calls[0].url.path == "/api/auth/login"
    assert "idempotency-key" not in calls[-1].headers


def test_write_sends_origin_csrf_and_idempotency_key():
    calls = []
    client = make_client(backend(calls))
    client.request("PUT", "/expenses/x", json={"amount": "10.00"})
    sent = calls[-1]
    assert sent.headers["origin"] == SETTINGS.origin
    assert sent.headers["x-csrf-token"] == "csrf-token"
    assert sent.headers["idempotency-key"]
    assert json.loads(sent.content) == {"amount": "10.00"}


def test_expired_session_relogs_in_and_retries_write_with_same_key():
    calls = []
    client = make_client(backend(calls, expire_first_session=True))
    client.request("POST", "/staff", json={"name": "A"})
    writes = [c for c in calls if c.url.path == "/api/staff"]
    assert len(writes) == 2
    assert writes[0].headers["idempotency-key"] == writes[1].headers["idempotency-key"]


def test_backend_errors_become_safe_messages():
    def handler(request):
        if request.url.path.endswith("/login"):
            return httpx.Response(200, json={"csrf": "c"})
        return httpx.Response(
            422, json={"detail": [{"field": "body.amount", "message": "too large"}]}
        )

    with pytest.raises(ApiError, match="body.amount: too large"):
        make_client(handler).request("PUT", "/expenses/x", json={})


def test_failed_login_reports_without_echoing_credentials():
    def handler(request):
        return httpx.Response(401, json={"detail": "Incorrect email or password"})

    with pytest.raises(ApiError) as error:
        make_client(handler).request("GET", "/catalog")
    assert "pw-12345678" not in str(error.value)


def test_missing_credentials_are_rejected(monkeypatch):
    monkeypatch.delenv("HOME_EXPENSE_EMAIL", raising=False)
    with pytest.raises(ApiError):
        Settings.from_env()
