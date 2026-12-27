import asyncio
import uuid

import httpx
import pytest
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.testclient import TestClient
from vercel.blob import BlobCredentialsError, CredentialKind
from vercel.blob._internal.credentials import default_sync_credentials
from vercel.oidc import get_vercel_oidc_token_sync
from vercel.headers import HeadersContext

from app.data_engine import storage
from app.main import ApiPrefixMiddleware


def _oidc_probe_app():
    probe_app = FastAPI(docs_url=None, openapi_url=None)

    @probe_app.get("/check")
    async def check_oidc_context(request: Request):
        token = get_vercel_oidc_token_sync()
        credentials = default_sync_credentials()
        return JSONResponse(
            {
                "request_matches_context": token
                == request.headers.get("x-vercel-oidc-token"),
                "sdk_uses_request_oidc": (
                    credentials.token == token
                    and credentials.kind == CredentialKind.OIDC
                ),
            }
        )

    probe_app.add_middleware(ApiPrefixMiddleware)
    return probe_app


def test_request_scoped_oidc_is_accepted_without_environment_token(monkeypatch):
    monkeypatch.setattr(storage, "_is_vercel_environment", lambda: True)
    monkeypatch.setenv("BLOB_STORE_ID", "test-store")
    monkeypatch.delenv("VERCEL_OIDC_TOKEN", raising=False)
    monkeypatch.delenv("VERCEL_OIDC_TOKEN_FILE", raising=False)
    monkeypatch.delenv("BLOB_READ_WRITE_TOKEN", raising=False)
    monkeypatch.delenv("VERCEL_BLOB_READ_WRITE_TOKEN", raising=False)

    blob = storage._get_blob_sdk()
    assert blob is not None

    token = f"test-oidc-{uuid.uuid4().hex}"
    response = TestClient(_oidc_probe_app()).get(
        "/check",
        headers={"x-vercel-oidc-token": token},
    )
    assert response.status_code == 200
    assert response.json() == {
        "request_matches_context": True,
        "sdk_uses_request_oidc": True,
    }


@pytest.mark.parametrize(
    "token_variable",
    ["BLOB_READ_WRITE_TOKEN", "VERCEL_BLOB_READ_WRITE_TOKEN"],
)
def test_static_read_write_token_fallback(monkeypatch, token_variable):
    monkeypatch.setattr(storage, "_is_vercel_environment", lambda: True)
    monkeypatch.setenv("BLOB_STORE_ID", "test-store")
    monkeypatch.delenv("VERCEL_OIDC_TOKEN", raising=False)
    monkeypatch.delenv("VERCEL_OIDC_TOKEN_FILE", raising=False)
    monkeypatch.delenv("BLOB_READ_WRITE_TOKEN", raising=False)
    monkeypatch.delenv("VERCEL_BLOB_READ_WRITE_TOKEN", raising=False)
    monkeypatch.setenv(
        token_variable,
        f"vercel_blob_rw_test-store_{uuid.uuid4().hex}",
    )

    assert storage._get_blob_sdk() is not None

    with HeadersContext({}).use():
        credentials = default_sync_credentials()

    assert credentials.kind == CredentialKind.READ_WRITE
    assert credentials.store_id == "test-store"


def test_missing_blob_credentials_are_reported_by_sdk(monkeypatch):
    monkeypatch.setattr(storage, "_is_vercel_environment", lambda: True)
    monkeypatch.setenv("BLOB_STORE_ID", "test-store")
    monkeypatch.delenv("VERCEL_OIDC_TOKEN", raising=False)
    monkeypatch.delenv("VERCEL_OIDC_TOKEN_FILE", raising=False)
    monkeypatch.delenv("BLOB_READ_WRITE_TOKEN", raising=False)
    monkeypatch.delenv("VERCEL_BLOB_READ_WRITE_TOKEN", raising=False)

    with HeadersContext({}).use():
        with pytest.raises(BlobCredentialsError, match="Missing Blob credentials"):
            default_sync_credentials()

    with pytest.raises(RuntimeError, match="BLOB_STORE_ID"):
        monkeypatch.delenv("BLOB_STORE_ID")
        storage._get_blob_sdk()


def test_request_oidc_headers_are_isolated_between_concurrent_requests(monkeypatch):
    monkeypatch.setenv("BLOB_STORE_ID", "test-store")
    monkeypatch.delenv("VERCEL_OIDC_TOKEN", raising=False)
    monkeypatch.delenv("VERCEL_OIDC_TOKEN_FILE", raising=False)
    monkeypatch.delenv("BLOB_READ_WRITE_TOKEN", raising=False)
    monkeypatch.delenv("VERCEL_BLOB_READ_WRITE_TOKEN", raising=False)
    app = _oidc_probe_app()

    async def send_requests():
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(
            transport=transport,
            base_url="http://test",
        ) as client:
            return await asyncio.gather(
                client.get(
                    "/check",
                    headers={
                        "x-vercel-oidc-token": f"test-oidc-left-{uuid.uuid4().hex}"
                    },
                ),
                client.get(
                    "/check",
                    headers={
                        "x-vercel-oidc-token": f"test-oidc-right-{uuid.uuid4().hex}"
                    },
                ),
            )

    responses = asyncio.run(send_requests())

    assert [response.status_code for response in responses] == [200, 200]
    assert [response.json() for response in responses] == [
        {
            "request_matches_context": True,
            "sdk_uses_request_oidc": True,
        },
        {
            "request_matches_context": True,
            "sdk_uses_request_oidc": True,
        },
    ]
