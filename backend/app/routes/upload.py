"""
Routes - Upload
Defines endpoints for file uploads and initial structural validation.
"""

import logging
import re
import uuid

from fastapi import APIRouter, File, UploadFile, HTTPException, status
from pydantic import BaseModel
from starlette.concurrency import run_in_threadpool
from app.data_engine.loader import load_csv
from app.data_engine.storage import (
    UploadedBlobTooLargeError,
    delete_dataset_blob,
    read_uploaded_blob_dataset,
    register_existing_blob_dataset,
    save_dataset,
    read_upload_file_safely,
)

logger = logging.getLogger(__name__)

# Create an isolated router for upload-related operations
router = APIRouter(tags=["Upload"])


class FinalizeUploadRequest(BaseModel):
    dataset_id: str
    pathname: str
    filename: str


def _validate_original_filename(filename: str) -> None:
    if (
        not isinstance(filename, str)
        or not filename
        or filename != filename.strip()
        or len(filename) > 255
        or len(filename) <= 4
        or filename in (".", "..")
        or ".." in filename
        or re.search(r"[\x00-\x1f\x7f/\\\"']", filename)
        or not filename.lower().endswith(".csv")
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid filename. Only CSV filenames are supported.",
        )


@router.post("/upload", summary="Upload and inspect a CSV dataset")
async def upload_csv_file(file: UploadFile = File(...)):
    """
    Accepts an uploaded CSV file, validates its extension, reads it with Pandas,
    and returns basic structural metadata (filename, row count, column count, columns).
    """
    # 1. Validate that a file was provided with a filename
    if not file.filename:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No filename provided in upload."
        )

    # 2. Validate the file extension (must be .csv)
    if not file.filename.lower().endswith(".csv"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid file type. Only CSV files (.csv) are supported."
        )
    _validate_original_filename(file.filename)

    # 3. Read file contents safely with upload size enforcement
    contents = await read_upload_file_safely(file)

    # 4. Process and parse CSV using data_engine.loader
    try:
        dataset_info = load_csv(file_bytes=contents, filename=file.filename)
        # Preserve dataset in temporary server-side storage for subsequent analysis
        dataset_id = await run_in_threadpool(
            save_dataset,
            file_bytes=contents,
            filename=file.filename,
        )
        dataset_info["dataset_id"] = dataset_id

        return {
            "status": "success",
            "message": "CSV file successfully processed.",
            "data": dataset_info
        }
    except ValueError as err:
        # Gracefully handle empty or malformed CSV errors with HTTP 400
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(err)
        )
    finally:
        # Always close the file handle after reading
        await file.close()


@router.post("/upload/finalize", summary="Finalize a direct-to-Blob CSV upload")
async def finalize_blob_upload(payload: FinalizeUploadRequest):
    """Validates and registers a CSV already uploaded to private Vercel Blob."""
    try:
        canonical_id = str(uuid.UUID(payload.dataset_id))
    except (ValueError, AttributeError):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid dataset_id. A UUID is required.",
        )

    expected_pathname = f"datasets/{canonical_id}.csv"
    if payload.pathname != expected_pathname:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Blob pathname does not match the dataset ID.",
        )
    _validate_original_filename(payload.filename)

    try:
        contents = await run_in_threadpool(read_uploaded_blob_dataset, canonical_id)
    except UploadedBlobTooLargeError as err:
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail=str(err),
        )
    except FileNotFoundError as err:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(err),
        )
    except ValueError as err:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(err),
        )
    except RuntimeError as err:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(err),
        )

    try:
        dataset_info = await run_in_threadpool(
            load_csv,
            file_bytes=contents,
            filename=payload.filename,
        )
    except ValueError as err:
        try:
            await run_in_threadpool(delete_dataset_blob, canonical_id, ".csv")
        except Exception:
            logger.warning(
                "Best-effort deletion failed for invalid uploaded Blob '%s'.",
                canonical_id,
                exc_info=True,
            )
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(err),
        )

    try:
        await run_in_threadpool(
            register_existing_blob_dataset,
            dataset_id=canonical_id,
            filename=payload.filename,
            size_bytes=len(contents),
        )
    except UploadedBlobTooLargeError as err:
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail=str(err),
        )
    except ValueError as err:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(err),
        )
    except RuntimeError as err:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(err),
        )

    dataset_info["dataset_id"] = canonical_id
    return {
        "status": "success",
        "message": "CSV file successfully processed.",
        "data": dataset_info,
    }
