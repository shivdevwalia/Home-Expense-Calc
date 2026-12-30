"""Authenticated HTTP client for the Home Expense REST API.

The backend uses cookie sessions plus a CSRF header and an Origin allow-list for mutations.
This client signs in with an ordinary account, so every agent action goes through the same
household scoping, validation, version checks and idempotency as the web app.
"""

from __future__ import annotations

import os
import uuid
from dataclasses import dataclass
from typing import Any

import httpx

SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}


class ApiError(Exception):
    """A backend error with a message that is safe to show to an agent."""


@dataclass(frozen=True)
class Settings:
    email: str
    password: str
    api_url: str = "http://127.0.0.1:8000/api"
    origin: str = "http://localhost:3000"
    writes: bool = False

    @classmethod
    def from_env(cls) -> Settings:
        email = os.environ.get("HOME_EXPENSE_EMAIL", "").strip()
        password = os.environ.get("HOME_EXPENSE_PASSWORD", "")
        if not email or not password:
            raise ApiError("Set HOME_EXPENSE_EMAIL and HOME_EXPENSE_PASSWORD for the MCP server.")
        return cls(
            email=email,
            password=password,
            api_url=os.environ.get("HOME_EXPENSE_API_URL", cls.api_url).rstrip("/"),
            origin=os.environ.get("HOME_EXPENSE_ORIGIN", cls.origin),
            writes=os.environ.get("HOME_EXPENSE_MCP_WRITES", "0").lower() in {"1", "true", "yes"},
        )


class HomeExpenseClient:
    def __init__(self, settings: Settings, transport: httpx.BaseTransport | None = None):
        self.settings = settings
        self._csrf = ""
        self._http = httpx.Client(
            base_url=settings.api_url, timeout=30, transport=transport, follow_redirects=False
        )

    def close(self) -> None:
        self._http.close()

    def login(self) -> None:
        response = self._http.post(
            "/auth/login",
            json={"email": self.settings.email, "password": self.settings.password},
            headers={"Origin": self.settings.origin},
        )
        if response.status_code != 200:
            raise ApiError(self._message(response, "Sign-in to the app failed"))
        self._csrf = response.json()["csrf"]

    def request(
        self,
        method: str,
        path: str,
        *,
        params: dict[str, Any] | None = None,
        json: Any = None,
    ) -> Any:
        params = {k: v for k, v in (params or {}).items() if v is not None}
        # One idempotency key per logical call, reused on the re-login retry so a write can
        # never be applied twice.
        key = str(uuid.uuid4()) if method not in SAFE_METHODS else None
        for attempt in (0, 1):
            if not self._csrf:
                self.login()
            headers = {"Origin": self.settings.origin, "x-csrf-token": self._csrf}
            if key:
                headers["Idempotency-Key"] = key
            try:
                response = self._http.request(
                    method, path, params=params, json=json, headers=headers
                )
            except httpx.HTTPError as error:
                raise ApiError(
                    f"Cannot reach the Home Expense API at {self.settings.api_url} "
                    f"({type(error).__name__}). Is the backend running?"
                ) from None
            if response.status_code == 401 and attempt == 0:
                self._csrf = ""
                continue
            break
        if response.status_code >= 400:
            raise ApiError(self._message(response, "Request failed"))
        return response.json() if response.content else {"ok": True}

    @staticmethod
    def _message(response: httpx.Response, fallback: str) -> str:
        try:
            detail = response.json().get("detail")
        except ValueError:
            detail = None
        if isinstance(detail, list):
            detail = "; ".join(f"{d.get('field')}: {d.get('message')}" for d in detail)
        return f"{fallback} (HTTP {response.status_code}): {detail or 'no detail'}"
