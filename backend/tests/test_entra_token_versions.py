from fastapi import HTTPException

from app import security


class Settings:
    entra_tenant_id = "tenant-id"
    entra_api_audience = "api://api-client-id"


def test_v1_access_token_uses_v1_issuer_and_uri_audience(monkeypatch):
    monkeypatch.setattr(security, "get_settings", lambda: Settings())
    monkeypatch.setattr(security.jwt, "decode", lambda *_args, **_kwargs: {"ver": "1.0"})

    issuer, audience, version = security._token_profile("test-token")

    assert issuer == "https://sts.windows.net/tenant-id/"
    assert audience == "api://api-client-id"
    assert version == "1.0"


def test_v2_access_token_uses_v2_issuer_and_guid_audience(monkeypatch):
    monkeypatch.setattr(security, "get_settings", lambda: Settings())
    monkeypatch.setattr(security.jwt, "decode", lambda *_args, **_kwargs: {"ver": "2.0"})

    issuer, audience, version = security._token_profile("test-token")

    assert issuer == "https://login.microsoftonline.com/tenant-id/v2.0"
    assert audience == "api-client-id"
    assert version == "2.0"


def test_unknown_access_token_version_is_rejected(monkeypatch):
    monkeypatch.setattr(security, "get_settings", lambda: Settings())
    monkeypatch.setattr(security.jwt, "decode", lambda *_args, **_kwargs: {"ver": "3.0"})

    try:
        security._token_profile("test-token")
    except HTTPException as error:
        assert error.status_code == 401
    else:
        raise AssertionError("Unsupported token versions must be rejected")
