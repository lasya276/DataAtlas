"""
DataSift - Backend Application Entry Point
Universal Data Intelligence & ML Experimentation Platform
"""

import os

from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse
from starlette.types import ASGIApp, Receive, Scope, Send
from vercel.headers import HeadersContext, headers_from_asgi_scope
from app.routes.upload import router as upload_router
from app.routes.profile import router as profile_router
from app.routes.quality import router as quality_router
from app.routes.intelligence import router as intelligence_router
from app.routes.clean import router as clean_router
from app.routes.eda import router as eda_router
from app.routes.anomaly import router as anomaly_router
from app.routes.classification import router as classification_router
from app.routes.regression import router as regression_router
from app.routes.clustering import router as clustering_router
from app.data_engine import storage


class ApiPrefixMiddleware:
    def __init__(self, app: ASGIApp):
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        path = scope.get("path", "")
        if path == "/api" or path.startswith("/api/"):
            scope = dict(scope)
            scope["path"] = path[4:] or "/"

            raw_path = scope.get("raw_path")
            if isinstance(raw_path, bytes) and (
                raw_path == b"/api" or raw_path.startswith(b"/api/")
            ):
                scope["raw_path"] = raw_path[4:] or b"/"

        headers_context = HeadersContext(headers_from_asgi_scope(scope))
        with headers_context.use():
            await self.app(scope, receive, send)


# Initialize the FastAPI application
app = FastAPI(
    title="DataSift API",
    description="Universal Data Intelligence & ML Experimentation Platform - Backend Foundation",
    version="0.1.0"
)
app.add_middleware(ApiPrefixMiddleware)

# Register route modules
app.include_router(upload_router)
app.include_router(profile_router)
app.include_router(quality_router)
app.include_router(intelligence_router)
app.include_router(clean_router)
app.include_router(eda_router)
app.include_router(anomaly_router)
app.include_router(classification_router)
app.include_router(regression_router)
app.include_router(clustering_router)


@app.get("/", summary="Root API Status")
async def root():
    """
    Root endpoint returning a welcoming message and confirmation that the API is active.
    """
    return {
        "service": "DataSift API",
        "status": "online",
        "version": "0.1.0",
        "message": "Welcome to DataSift – Universal Data Intelligence & ML Experimentation Platform API"
    }


@app.get("/health", summary="Health Check")
async def health_check():
    """
    Health-check endpoint for monitoring service availability.
    """
    return {
        "status": "healthy"
    }


@app.get("/cron/cleanup", summary="Scheduled dataset cleanup")
async def scheduled_cleanup(request: Request):
    """Runs Blob cleanup only for authenticated Vercel Cron invocations."""
    cron_secret = os.getenv("CRON_SECRET", "").strip()
    authorization = request.headers.get("authorization", "")
    if not cron_secret or authorization != f"Bearer {cron_secret}":
        return JSONResponse(
            status_code=status.HTTP_401_UNAUTHORIZED,
            content={"error": "Unauthorized"},
        )

    result = storage.cleanup_expired_blob_datasets()
    if result["failed_blobs"]:
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={
                "error": "One or more Blob cleanup deletions failed",
                "failed_blobs": result["failed_blobs"],
                "deleted_datasets": result["deleted_datasets"],
                "deleted_orphans": result["deleted_orphans"],
                "deleted_blobs": result["deleted_blobs"],
            },
        )

    return JSONResponse(
        status_code=status.HTTP_200_OK,
        content=result,
    )
