import asyncio
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("ENTRA_TENANT_ID", "00000000-0000-0000-0000-000000000001")
os.environ.setdefault("ENTRA_API_AUDIENCE", "api://asset-management-tests")

import pytest
from fastapi import HTTPException

from app.api import users
from app.services.excel_import import REDACTED_VALUE, _sanitize_cell


def test_graph_user_mapping_matches_vms_identity_fallback():
    rows = users._map_graph_users([
        {
            "id": "1", "displayName": "Amberstone User", "mail": "alias@external.example",
            "userPrincipalName": "amberstone.user@amberstoneproperties.in",
            "employeeId": "EMP-001", "jobTitle": "Analyst", "department": "IT",
            "userType": "Member", "accountEnabled": True,
        },
        {
            "id": "2", "displayName": "Guest", "mail": "guest@amberstoneproperties.in",
            "userPrincipalName": "guest@amberstoneproperties.in", "userType": "Guest",
            "accountEnabled": True,
        },
        {
            "id": "3", "displayName": "Disabled", "mail": "disabled@amberstoneproperties.in",
            "userType": "Member", "accountEnabled": False,
        },
        {
            "id": "4", "displayName": "No email", "userType": "Member", "accountEnabled": True,
        },
        {
            "id": "5", "displayName": "External alias member", "mail": "member@subsidiary.example",
            "userPrincipalName": "member@subsidiary.example", "userType": "Member", "accountEnabled": True,
        },
    ])

    assert rows == [
        {
            "id": "1",
            "name": "Amberstone User",
            "email": "amberstone.user@amberstoneproperties.in",
            "employee_id": "EMP-001",
            "job_title": "Analyst",
            "department": "IT",
        },
        {
            "id": "5",
            "name": "External alias member",
            "email": "member@subsidiary.example",
            "employee_id": None,
            "job_title": None,
            "department": None,
        },
    ]


def test_directory_cache_prevents_repeated_graph_requests(monkeypatch):
    calls = {"token": 0, "graph": 0}

    class Token:
        token = "test-token"

    class Credential:
        def get_token(self, _scope):
            calls["token"] += 1
            return Token()

        def close(self):
            pass

    class Response:
        status_code = 200
        headers = {}

        @staticmethod
        def json():
            return {"value": [{
                "id": "1", "displayName": "Amberstone User",
                "mail": "user@amberstoneproperties.in", "userType": "Member",
                "accountEnabled": True,
            }]}

    class Client:
        def __init__(self, **_kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *_args):
            return None

        async def get(self, *_args, **_kwargs):
            calls["graph"] += 1
            return Response()

    monkeypatch.setattr(users, "DefaultAzureCredential", Credential)
    monkeypatch.setattr(users.httpx, "AsyncClient", Client)
    monkeypatch.setattr(users, "_directory_cache", None)
    monkeypatch.setattr(users, "_directory_lock", asyncio.Lock())

    first = asyncio.run(users.list_microsoft_365_users(_admin={"role": "admin"}))
    second = asyncio.run(users.list_microsoft_365_users(_admin={"role": "admin"}))

    assert first == second
    assert len(first) == 1
    assert calls == {"token": 1, "graph": 1}


def test_graph_permission_failure_is_reported_with_request_id(monkeypatch):
    class Token:
        token = "test-token"

    class Credential:
        def get_token(self, _scope):
            return Token()

        def close(self):
            pass

    class Response:
        status_code = 403
        headers = {"request-id": "graph-request-123"}

        @staticmethod
        def json():
            return {"error": {"code": "Authorization_RequestDenied"}}

    class Client:
        def __init__(self, **_kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *_args):
            return None

        async def get(self, *_args, **_kwargs):
            return Response()

    monkeypatch.setattr(users, "DefaultAzureCredential", Credential)
    monkeypatch.setattr(users.httpx, "AsyncClient", Client)
    monkeypatch.setattr(users, "_directory_cache", None)
    monkeypatch.setattr(users, "_directory_lock", asyncio.Lock())

    with pytest.raises(HTTPException) as error:
        asyncio.run(users.list_microsoft_365_users(_admin={"role": "admin"}))

    assert error.value.status_code == 502
    assert "User.Read.All" in error.value.detail
    assert "Authorization_RequestDenied" in error.value.detail
    assert "graph-request-123" in error.value.detail


def test_excel_notes_redact_password_typos_and_credential_phrases():
    assert _sanitize_cell("Description", "password recovery answer: example") == REDACTED_VALUE
    assert _sanitize_cell("Description", "passwod recovery answer: example") == REDACTED_VALUE
    assert _sanitize_cell("Description", "account login pass: example") == REDACTED_VALUE
    assert _sanitize_cell("Description", "access token: example") == REDACTED_VALUE
    assert _sanitize_cell("Description", "normal device condition: minor scratch") == "normal device condition: minor scratch"
