from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.testclient import TestClient

from app.main import ApiPrefixMiddleware, app


async def _inspect_request(request: Request):
    return JSONResponse(
        {
            "path": request.scope["path"],
            "raw_path": request.scope["raw_path"].decode("ascii"),
            "query_string": request.scope["query_string"].decode("ascii"),
            "method": request.method,
            "header": request.headers.get("x-test-header"),
            "body": (await request.body()).decode("ascii"),
        }
    )


def _client_with_path_probe():
    probe_app = FastAPI(docs_url=None, openapi_url=None)
    probe_app.add_middleware(ApiPrefixMiddleware)
    probe_app.add_route("/{path:path}", _inspect_request, methods=["GET", "POST"])
    return TestClient(probe_app)


def test_api_upload_finalize_path_is_stripped_and_request_data_is_preserved():
    response = _client_with_path_probe().post(
        "/api/upload/finalize?source=test",
        headers={"x-test-header": "preserved"},
        content=b"request-body",
    )

    assert response.status_code == 200
    assert response.json() == {
        "path": "/upload/finalize",
        "raw_path": "/upload/finalize",
        "query_string": "source=test",
        "method": "POST",
        "header": "preserved",
        "body": "request-body",
    }


def test_upload_finalize_without_api_prefix_is_unchanged():
    response = _client_with_path_probe().post("/upload/finalize")

    assert response.status_code == 200
    assert response.json()["path"] == "/upload/finalize"
    assert response.json()["raw_path"] == "/upload/finalize"


def test_api_docs_path_is_stripped():
    response = _client_with_path_probe().get("/api/docs")

    assert response.status_code == 200
    assert response.json()["path"] == "/docs"
    assert response.json()["raw_path"] == "/docs"


def test_unrelated_paths_are_unchanged():
    response = _client_with_path_probe().get("/health?check=1")

    assert response.status_code == 200
    assert response.json()["path"] == "/health"
    assert response.json()["raw_path"] == "/health"
    assert response.json()["query_string"] == "check=1"


def test_main_app_routes_api_prefixed_finalize_request():
    response = TestClient(app).post("/api/upload/finalize", json={})

    assert response.status_code == 422


def test_main_app_serves_docs_under_api_prefix():
    response = TestClient(app).get("/api/docs")

    assert response.status_code == 200
    assert "SwaggerUIBundle" in response.text
