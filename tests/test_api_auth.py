"""
Concept 46 — tests for the HTTP Basic Auth guardrail itself (src/api/main.py's
_verify_credentials dependency).

Deliberately kept separate from test_api.py, and deliberately does NOT use
test_api.py's dependency_overrides bypass - that bypass exists so route
*logic* tests don't have to think about auth, but this file's whole job is
to exercise the real dependency. Each test's own fixture teardown (pytest's
default function scope) means this file never sees test_api.py's override
lingering, and vice versa.
"""

from __future__ import annotations

from unittest.mock import Mock

import pytest
from fastapi.testclient import TestClient

from src.api import main as api_main
from src.api import rate_limit

client = TestClient(api_main.app)


@pytest.fixture(autouse=True)
def _reset_rate_limit():
    rate_limit.reset()
    yield
    rate_limit.reset()


@pytest.fixture(autouse=True)
def _set_admin_credentials(monkeypatch):
    monkeypatch.setenv("ADMIN_USERNAME", "testadmin")
    monkeypatch.setenv("ADMIN_PASSWORD", "testpass123")


def test_health_stays_open_with_no_credentials():
    # /health is deliberately not on the `protected` router - Render's own
    # health check has no way to send credentials.
    response = client.get("/health")

    assert response.status_code == 200


def test_protected_route_rejects_missing_credentials():
    response = client.get("/stats")

    assert response.status_code == 401
    assert response.headers["www-authenticate"] == "Basic"


def test_protected_route_rejects_wrong_credentials():
    response = client.get("/stats", auth=("wrong", "wrong"))

    assert response.status_code == 401


def test_protected_route_rejects_correct_username_wrong_password():
    response = client.get("/stats", auth=("testadmin", "wrong"))

    assert response.status_code == 401


def test_protected_route_accepts_correct_credentials(monkeypatch):
    monkeypatch.setattr(
        api_main.llm_client, "get_call_counts", Mock(return_value={"groq": 0, "gemini": 0})
    )

    response = client.get("/stats", auth=("testadmin", "testpass123"))

    assert response.status_code == 200
