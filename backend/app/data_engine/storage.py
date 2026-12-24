"""
Data Engine - Storage Module
Provides private Vercel Blob storage in deployments and filesystem storage locally:
- Atomic file writes using temporary files and safe replacement.
- Maximum upload size enforcement (50 MB) via chunked streaming.
- Automatic 48-hour dataset expiration and cleanup policy.
- Strict UUID format validation guarding against path traversal.
- Zero external database dependencies and zero unsafe global mutable state.
"""

from typing import Tuple, Dict, Any, Optional, List
from datetime import datetime, timezone
from pathlib import Path
import io
import logging
import os
import re
import uuid
import time
import json
import pandas as pd
from fastapi import HTTPException, status, UploadFile, Request
from starlette.concurrency import run_in_threadpool
from app.data_engine.loader import read_csv_dataframe

logger = logging.getLogger(__name__)

# Storage directory inside project workspace
STORAGE_DIR = Path(__file__).resolve().parent.parent.parent / ".dataset_storage"

# Maximum upload size: 50 MB
MAX_UPLOAD_SIZE_BYTES = 50 * 1024 * 1024

# Default dataset retention period: 48 hours
EXPIRATION_HOURS = 48

# Grace period before unfinalized/abandoned CSV Blobs without metadata are removed
ORPHAN_CSV_GRACE_HOURS = 1

# Vercel Blob namespace prefix and API delete batch cap
BLOB_PREFIX = "datasets/"
BLOB_DELETE_BATCH_SIZE = 1000

# Strict dataset Blob pathname matcher (never touch unrelated objects)
DATASET_BLOB_PATTERN = re.compile(
    r"^datasets/([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})\.(csv|json)$",
    re.IGNORECASE,
)


class UploadedBlobTooLargeError(Exception):
    """Raised when an already-uploaded Blob exceeds the dataset size limit."""


# UUID validation pattern to guard against path traversal attacks
UUID_PATTERN = re.compile(
    r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$",
    re.IGNORECASE,
)


def get_storage_dir() -> Path:
    """Returns the filesystem storage path, creating it only for local storage."""
    if not _is_vercel_environment():
        STORAGE_DIR.mkdir(parents=True, exist_ok=True)
    return STORAGE_DIR


def _validate_dataset_id(dataset_id: str) -> None:
    """Validates dataset_id format to prevent directory traversal."""
    if not dataset_id or not isinstance(dataset_id, str):
        raise ValueError("dataset_id must be a non-empty string.")
    if not UUID_PATTERN.match(dataset_id.strip()):
        raise ValueError(f"Invalid dataset_id format: '{dataset_id}'. Must be a valid UUID.")


def _is_vercel_environment() -> bool:
    """Returns whether this process is running in a Vercel deployment."""
    vercel_flag = os.getenv("VERCEL", "").strip().lower()
    return vercel_flag not in ("", "0", "false", "no") or bool(os.getenv("VERCEL_ENV"))


def _get_blob_sdk():
    """Loads the official synchronous Blob SDK and validates deployment credentials."""
    if _is_vercel_environment():
        has_token = any(
            os.getenv(name)
            for name in (
                "VERCEL_OIDC_TOKEN",
                "BLOB_READ_WRITE_TOKEN",
                "VERCEL_BLOB_READ_WRITE_TOKEN",
            )
        )
        if not os.getenv("BLOB_STORE_ID") or not has_token:
            raise RuntimeError(
                "Vercel Blob storage is required in Vercel but is not configured. "
                "Connect a Blob store and provide BLOB_STORE_ID plus "
                "VERCEL_OIDC_TOKEN, BLOB_READ_WRITE_TOKEN, or "
                "VERCEL_BLOB_READ_WRITE_TOKEN."
            )

    try:
        from vercel.blob import sync as blob
    except ImportError as err:
        raise RuntimeError(
            "The Vercel Blob Python SDK is unavailable. Install the backend "
            "requirements, including vercel-blob>=0.5.0."
        ) from err
    return blob


def _blob_path(dataset_id: str, suffix: str) -> str:
    return f"datasets/{dataset_id}{suffix}"


def _read_blob_dataset(dataset_id: str) -> Tuple[bytes, Dict[str, Any], float]:
    """Reads a dataset and metadata from private Blob storage."""
    blob = _get_blob_sdk()
    data_path = _blob_path(dataset_id, ".csv")
    try:
        data_result = blob.get_blob(data_path, access="private")
    except FileNotFoundError as err:
        raise FileNotFoundError(
            f"Dataset '{dataset_id}' was not found in temporary storage."
        ) from err

    metadata: Dict[str, Any] = {}
    try:
        metadata_result = blob.get_blob(
            _blob_path(dataset_id, ".json"),
            access="private",
        )
    except FileNotFoundError:
        metadata_result = None

    if metadata_result is not None:
        try:
            parsed_metadata = json.loads(metadata_result.body.decode("utf-8"))
            if isinstance(parsed_metadata, dict):
                metadata = parsed_metadata
        except (UnicodeDecodeError, ValueError):
            pass

    created_at = metadata.get("created_at")
    try:
        created_at_timestamp = float(created_at)
    except (TypeError, ValueError):
        created_at_timestamp = blob.head_blob(data_path).uploaded_at.timestamp()

    return data_result.body, metadata, created_at_timestamp


def _is_expired(created_at: Any, fallback_timestamp: float, max_age_hours: int) -> bool:
    try:
        created_at_timestamp = float(created_at)
    except (TypeError, ValueError):
        created_at_timestamp = fallback_timestamp
    return time.time() - created_at_timestamp > max_age_hours * 3600


def _blob_timestamp(value: Any) -> Optional[float]:
    """Converts a Blob uploaded_at datetime (or numeric timestamp) to UTC epoch seconds."""
    if value is None:
        return None
    if isinstance(value, datetime):
        if value.tzinfo is None:
            value = value.replace(tzinfo=timezone.utc)
        return value.timestamp()
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def delete_dataset_blob(dataset_id: str, suffix: str = ".csv") -> bool:
    """Deletes a single dataset Blob object by ID and suffix in Vercel deployments.

    Returns:
        True if the object was deleted, False if not running on Vercel or already absent.
    """
    _validate_dataset_id(dataset_id)
    if suffix not in (".csv", ".json"):
        raise ValueError(f"Unsupported dataset Blob suffix: '{suffix}'.")
    if not _is_vercel_environment():
        return False

    clean_id = dataset_id.strip()
    pathname = _blob_path(clean_id, suffix)
    blob = _get_blob_sdk()
    try:
        blob.delete_blob(pathname)
    except FileNotFoundError:
        return False
    return True


def _delete_blob_batch_safely(blob: Any, pathnames: List[str]) -> Tuple[List[str], List[Dict[str, str]]]:
    """Deletes Blob objects in batches, falling back per object so failures are isolated and reported."""
    deleted: List[str] = []
    failed: List[Dict[str, str]] = []

    for start in range(0, len(pathnames), BLOB_DELETE_BATCH_SIZE):
        batch = pathnames[start:start + BLOB_DELETE_BATCH_SIZE]
        if not batch:
            continue
        try:
            blob.delete_blob(batch if len(batch) > 1 else batch[0])
            deleted.extend(batch)
        except Exception as batch_err:
            if len(batch) == 1:
                if isinstance(batch_err, FileNotFoundError):
                    deleted.append(batch[0])
                else:
                    failed.append({"pathname": batch[0], "error": str(batch_err)})
                continue

            for pathname in batch:
                try:
                    blob.delete_blob(pathname)
                    deleted.append(pathname)
                except FileNotFoundError:
                    deleted.append(pathname)
                except Exception as item_err:
                    failed.append({"pathname": pathname, "error": str(item_err)})

    return deleted, failed


def cleanup_expired_blob_datasets(
    max_age_hours: int = EXPIRATION_HOURS,
    orphan_grace_hours: int = ORPHAN_CSV_GRACE_HOURS,
) -> Dict[str, Any]:
    """Deletes expired dataset Blobs and abandoned unfinalized CSV uploads.

    Uses Blob listing metadata (`uploaded_at`) across all paginated results
    without downloading CSV or JSON bodies.
    """
    blob = _get_blob_sdk()
    now = time.time()
    max_age_seconds = max_age_hours * 3600
    orphan_grace_seconds = orphan_grace_hours * 3600

    entries: Dict[str, Dict[str, Any]] = {}
    for item in blob.query_blobs(prefix=BLOB_PREFIX):
        pathname = getattr(item, "pathname", None)
        if not isinstance(pathname, str):
            continue
        match = DATASET_BLOB_PATTERN.match(pathname)
        if not match:
            continue
        dataset_id = match.group(1).lower()
        ext = match.group(2).lower()
        entries.setdefault(dataset_id, {})[ext] = item

    dataset_targets: Dict[str, List[str]] = {}
    orphan_targets: Dict[str, List[str]] = {}
    candidate_paths: List[str] = []

    for dataset_id, pair in entries.items():
        csv_item = pair.get("csv")
        json_item = pair.get("json")
        csv_ts = _blob_timestamp(getattr(csv_item, "uploaded_at", None)) if csv_item else None
        json_ts = _blob_timestamp(getattr(json_item, "uploaded_at", None)) if json_item else None

        if json_item is not None:
            # Registered dataset (or leftover metadata without CSV): age from metadata upload time.
            ref_ts = json_ts if json_ts is not None else csv_ts
            if ref_ts is None or (now - ref_ts) <= max_age_seconds:
                continue
            paths = [json_item.pathname]
            if csv_item is not None:
                paths.insert(0, csv_item.pathname)
            dataset_targets[dataset_id] = paths
            candidate_paths.extend(paths)
        elif csv_item is not None:
            # Unfinalized CSV upload without metadata: apply the orphan grace period.
            if csv_ts is None or (now - csv_ts) <= orphan_grace_seconds:
                continue
            paths = [csv_item.pathname]
            orphan_targets[dataset_id] = paths
            candidate_paths.extend(paths)

    if not candidate_paths:
        return {
            "deleted_datasets": 0,
            "deleted_orphans": 0,
            "deleted_blobs": [],
            "failed_blobs": [],
        }

    deleted_blobs, failed_blobs = _delete_blob_batch_safely(blob, candidate_paths)
    deleted_set = set(deleted_blobs)

    deleted_datasets = sum(
        1 for paths in dataset_targets.values() if all(path in deleted_set for path in paths)
    )
    deleted_orphans = sum(
        1 for paths in orphan_targets.values() if all(path in deleted_set for path in paths)
    )

    if failed_blobs:
        logger.warning(
            "Vercel Blob cleanup completed with %d deletion failure(s).",
            len(failed_blobs),
        )

    return {
        "deleted_datasets": deleted_datasets,
        "deleted_orphans": deleted_orphans,
        "deleted_blobs": deleted_blobs,
        "failed_blobs": failed_blobs,
    }


async def read_upload_file_safely(
    file: UploadFile,
    max_size_bytes: Optional[int] = None,
) -> bytes:
    """
    Reads an uploaded file in chunks to prevent unbounded memory allocation
    and enforces maximum upload size limits.

    Args:
        file: The FastAPI UploadFile instance.
        max_size_bytes: Max allowed bytes (defaults to MAX_UPLOAD_SIZE_BYTES).

    Returns:
        bytes: The full file content.

    Raises:
        HTTPException(413): If file size exceeds max_size_bytes.
        HTTPException(500): If an unexpected reading error occurs.
    """
    limit = max_size_bytes if max_size_bytes is not None else MAX_UPLOAD_SIZE_BYTES

    chunks = []
    total_size = 0
    chunk_size = 1024 * 1024  # 1 MB chunks

    try:
        while True:
            chunk = await file.read(chunk_size)
            if not chunk:
                break
            total_size += len(chunk)
            if total_size > limit:
                limit_mb = limit / (1024 * 1024)
                limit_label = f"{int(limit_mb)} MB" if limit_mb == int(limit_mb) else f"{limit_mb:.2f} MB"
                raise HTTPException(
                    status_code=status.HTTP_413_CONTENT_TOO_LARGE,
                    detail=f"File size exceeds the maximum allowed limit of {limit_label}.",
                )
            chunks.append(chunk)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to read uploaded file: {str(e)}",
        )

    return b"".join(chunks)


def cleanup_expired_datasets(
    max_age_hours: int = EXPIRATION_HOURS,
    orphan_grace_hours: int = ORPHAN_CSV_GRACE_HOURS,
) -> int:
    """
    Removes datasets older than max_age_hours from temporary storage.
    - Locally: deletes expired .csv/.json metadata files and orphaned .tmp files.
    - In Vercel Blob: deletes expired registered datasets and unfinalized orphan
      CSV uploads older than orphan_grace_hours using paginated listing metadata.

    Args:
        max_age_hours: Maximum registered dataset age in hours (default: 48).
        orphan_grace_hours: Grace period for unfinalized CSV Blobs in hours (default: 1).

    Returns:
        int: Number of expired datasets (and expired orphan CSVs on Blob) cleaned up.

    Raises:
        RuntimeError: On Vercel Blob if one or more targeted deletions fail.
    """
    if _is_vercel_environment():
        result = cleanup_expired_blob_datasets(
            max_age_hours=max_age_hours,
            orphan_grace_hours=orphan_grace_hours,
        )
        if result["failed_blobs"]:
            failed_paths = ", ".join(item["pathname"] for item in result["failed_blobs"][:10])
            raise RuntimeError(
                f"Failed to delete {len(result['failed_blobs'])} expired Blob object(s): "
                f"{failed_paths}"
            )
        return result["deleted_datasets"] + result["deleted_orphans"]

    s_dir = get_storage_dir()
    now = time.time()
    max_age_seconds = max_age_hours * 3600
    cleaned_count = 0

    # 1. Clean up orphaned temporary files older than 1 hour
    for tmp_file in s_dir.glob("*.tmp"):
        try:
            if (now - tmp_file.stat().st_mtime) > 3600:
                tmp_file.unlink(missing_ok=True)
        except OSError:
            pass

    # 2. Inspect metadata files for expiration
    for meta_file in s_dir.glob("*.json"):
        dataset_id = meta_file.stem
        if not UUID_PATTERN.match(dataset_id):
            continue

        data_file = s_dir / f"{dataset_id}.csv"
        is_expired = False

        try:
            meta = json.loads(meta_file.read_text(encoding="utf-8"))
            created_at = meta.get("created_at")
            if created_at is not None:
                if (now - float(created_at)) > max_age_seconds:
                    is_expired = True
            else:
                # Fallback to file modification time if created_at is missing
                if (now - meta_file.stat().st_mtime) > max_age_seconds:
                    is_expired = True
        except Exception:
            if (now - meta_file.stat().st_mtime) > max_age_seconds:
                is_expired = True

        if is_expired:
            try:
                data_file.unlink(missing_ok=True)
                meta_file.unlink(missing_ok=True)
                cleaned_count += 1
            except OSError:
                pass

    # 3. Remove orphaned local CSV uploads that were never finalized.
    for data_file in s_dir.glob("*.csv"):
        dataset_id = data_file.stem
        if not UUID_PATTERN.match(dataset_id):
            continue
        if (s_dir / f"{dataset_id}.json").is_file():
            continue
        try:
            if (now - data_file.stat().st_mtime) > orphan_grace_hours * 3600:
                data_file.unlink(missing_ok=True)
                cleaned_count += 1
        except OSError:
            pass

    return cleaned_count


def save_dataset(file_bytes: bytes, filename: str) -> str:
    """
    Saves raw CSV bytes to local temporary storage or private Vercel Blob storage
    and records metadata with a creation timestamp.

    Args:
        file_bytes: Raw bytes of the uploaded CSV.
        filename: Original filename.

    Returns:
        str: Unique dataset_id (UUID).
    """
    dataset_id = str(uuid.uuid4())
    s_dir = get_storage_dir()

    data_file = s_dir / f"{dataset_id}.csv"
    meta_file = s_dir / f"{dataset_id}.json"
    temp_data_file = s_dir / f"{dataset_id}.csv.tmp"
    temp_meta_file = s_dir / f"{dataset_id}.json.tmp"

    metadata: Dict[str, Any] = {
        "dataset_id": dataset_id,
        "filename": filename,
        "size_bytes": len(file_bytes),
        "created_at": time.time(),
    }

    if _is_vercel_environment():
        blob = _get_blob_sdk()
        blob.put_blob(
            _blob_path(dataset_id, ".csv"),
            file_bytes,
            access="private",
            content_type="text/csv",
        )
        blob.put_blob(
            _blob_path(dataset_id, ".json"),
            json.dumps(metadata).encode("utf-8"),
            access="private",
            content_type="application/json",
        )
        return dataset_id

    try:
        # Write to temporary files first to prevent partial/truncated writes
        temp_data_file.write_bytes(file_bytes)
        temp_meta_file.write_text(json.dumps(metadata), encoding="utf-8")

        # Atomically replace destination files
        temp_data_file.replace(data_file)
        temp_meta_file.replace(meta_file)
    except Exception:
        temp_data_file.unlink(missing_ok=True)
        temp_meta_file.unlink(missing_ok=True)
        raise

    # Opportunistically prune expired datasets
    try:
        cleanup_expired_datasets(max_age_hours=EXPIRATION_HOURS)
    except Exception:
        pass

    return dataset_id


def read_uploaded_blob_dataset(dataset_id: str) -> bytes:
    """Reads and validates a private CSV Blob uploaded by the browser."""
    _validate_dataset_id(dataset_id)
    if not _is_vercel_environment():
        raise RuntimeError(
            "Direct Blob finalization is only available in a Vercel deployment."
        )

    clean_id = dataset_id.strip()
    data_path = _blob_path(clean_id, ".csv")
    blob = _get_blob_sdk()
    try:
        blob_metadata = blob.head_blob(data_path)
    except FileNotFoundError as err:
        raise FileNotFoundError(
            f"Uploaded dataset '{clean_id}' was not found in private Blob storage."
        ) from err

    if blob_metadata.pathname != data_path:
        raise ValueError("Uploaded Blob pathname does not match the dataset ID.")
    if blob_metadata.size > MAX_UPLOAD_SIZE_BYTES:
        raise UploadedBlobTooLargeError(
            "File size exceeds the maximum allowed limit of 50 MB."
        )
    if (blob_metadata.content_type or "").split(";", 1)[0].strip().lower() != "text/csv":
        raise ValueError("Uploaded Blob is not an allowed CSV object.")

    try:
        result = blob.get_blob(data_path, access="private")
    except FileNotFoundError as err:
        raise FileNotFoundError(
            f"Uploaded dataset '{clean_id}' was not found in private Blob storage."
        ) from err

    contents = result.body
    content_type = (
        result.metadata.content_type or ""
    ).split(";", 1)[0].strip().lower()
    if content_type != "text/csv":
        raise ValueError("Uploaded Blob is not an allowed CSV object.")
    if len(contents) > MAX_UPLOAD_SIZE_BYTES:
        raise UploadedBlobTooLargeError(
            "File size exceeds the maximum allowed limit of 50 MB."
        )
    if len(contents) != blob_metadata.size:
        raise ValueError("Uploaded Blob size changed while it was being verified.")
    return contents


def register_existing_blob_dataset(
    dataset_id: str,
    filename: str,
    size_bytes: int,
) -> Dict[str, Any]:
    """Registers metadata for an existing private CSV Blob without re-uploading or overwriting it."""
    _validate_dataset_id(dataset_id)
    if not _is_vercel_environment():
        raise RuntimeError(
            "Direct Blob finalization is only available in a Vercel deployment."
        )
    if not isinstance(size_bytes, int) or size_bytes < 0:
        raise ValueError("size_bytes must be a non-negative integer.")
    if size_bytes > MAX_UPLOAD_SIZE_BYTES:
        raise UploadedBlobTooLargeError(
            "File size exceeds the maximum allowed limit of 50 MB."
        )

    clean_id = dataset_id.strip()
    metadata: Dict[str, Any] = {
        "dataset_id": clean_id,
        "filename": filename,
        "size_bytes": size_bytes,
        "created_at": time.time(),
    }
    blob = _get_blob_sdk()

    try:
        existing_result = blob.get_blob(
            _blob_path(clean_id, ".json"),
            access="private",
        )
    except FileNotFoundError:
        existing_result = None

    if existing_result is not None:
        try:
            existing = json.loads(existing_result.body.decode("utf-8"))
        except (UnicodeDecodeError, ValueError) as err:
            raise ValueError("Existing dataset metadata is invalid.") from err
        if not isinstance(existing, dict):
            raise ValueError("Existing dataset metadata is invalid.")
        if (
            existing.get("dataset_id") != clean_id
            or existing.get("filename") != filename
            or existing.get("size_bytes") != size_bytes
        ):
            raise ValueError(
                "A different dataset is already registered for this dataset ID."
            )
        return existing

    try:
        blob.put_blob(
            _blob_path(clean_id, ".json"),
            json.dumps(metadata).encode("utf-8"),
            access="private",
            content_type="application/json",
            allow_overwrite=False,
        )
    except Exception:
        try:
            existing_result = blob.get_blob(
                _blob_path(clean_id, ".json"),
                access="private",
            )
            existing = json.loads(existing_result.body.decode("utf-8"))
        except Exception as err:
            raise ValueError(
                "Metadata registration failed and no matching metadata could be verified."
            ) from err

        if (
            not isinstance(existing, dict)
            or existing.get("dataset_id") != clean_id
            or existing.get("filename") != filename
            or existing.get("size_bytes") != size_bytes
        ):
            raise ValueError(
                "A different dataset is already registered for this dataset ID."
            )
        return existing

    return metadata


def get_dataset(dataset_id: str) -> Tuple[bytes, str]:
    """
    Retrieves stored dataset bytes and original filename.

    Args:
        dataset_id: UUID of the dataset.

    Returns:
        Tuple of (file_bytes, filename).

    Raises:
        ValueError: If dataset_id format is invalid.
        FileNotFoundError: If dataset does not exist in storage.
    """
    _validate_dataset_id(dataset_id)
    clean_id = dataset_id.strip()

    if _is_vercel_environment():
        file_bytes, metadata, created_at = _read_blob_dataset(clean_id)
        if _is_expired(metadata.get("created_at"), created_at, EXPIRATION_HOURS):
            raise FileNotFoundError(
                f"Dataset '{clean_id}' has expired and is no longer available."
            )
        return file_bytes, metadata.get("filename", "dataset.csv")

    s_dir = get_storage_dir()

    data_file = s_dir / f"{clean_id}.csv"
    meta_file = s_dir / f"{clean_id}.json"

    if not data_file.is_file():
        raise FileNotFoundError(f"Dataset '{clean_id}' was not found in temporary storage.")

    file_bytes = data_file.read_bytes()

    filename = "dataset.csv"
    metadata: Dict[str, Any] = {}
    if meta_file.is_file():
        try:
            meta = json.loads(meta_file.read_text(encoding="utf-8"))
            if isinstance(meta, dict):
                metadata = meta
            filename = meta.get("filename", filename)
        except Exception:
            pass

    if _is_expired(
        metadata.get("created_at"),
        data_file.stat().st_mtime,
        EXPIRATION_HOURS,
    ):
        raise FileNotFoundError(
            f"Dataset '{clean_id}' has expired and is no longer available."
        )

    return file_bytes, filename


def get_dataset_preview(dataset_id: str, preview_limit: int = 20) -> Dict[str, Any]:
    """Reads a bounded CSV preview and counts rows without loading the full dataset."""
    _validate_dataset_id(dataset_id)
    clean_id = dataset_id.strip()
    if _is_vercel_environment():
        file_bytes, metadata, created_at = _read_blob_dataset(clean_id)
        data_source = io.BytesIO(file_bytes)
        data_size = len(file_bytes)
    else:
        s_dir = get_storage_dir()
        data_file = s_dir / f"{clean_id}.csv"
        meta_file = s_dir / f"{clean_id}.json"

        if not data_file.is_file():
            raise FileNotFoundError(
                f"Dataset '{clean_id}' was not found in temporary storage."
            )

        metadata = {}
        if meta_file.is_file():
            try:
                parsed_metadata = json.loads(meta_file.read_text(encoding="utf-8"))
                if isinstance(parsed_metadata, dict):
                    metadata = parsed_metadata
            except (OSError, ValueError):
                pass

        data_source = data_file
        data_size = data_file.stat().st_size
        created_at = data_file.stat().st_mtime

    if _is_expired(metadata.get("created_at"), created_at, EXPIRATION_HOURS):
        raise FileNotFoundError(f"Dataset '{clean_id}' has expired and is no longer available.")

    if data_size == 0:
        return {
            "dataset_id": clean_id,
            "columns": [],
            "rows": [],
            "total_rows": 0,
            "total_columns": 0,
        }

    try:
        preview_df = pd.read_csv(data_source, nrows=preview_limit)
        columns = [str(column) for column in preview_df.columns]
        preview_rows = [
            [
                _preview_value(value)
                for value in row
            ]
            for row in preview_df.itertuples(index=False, name=None)
        ]
        if isinstance(data_source, io.BytesIO):
            data_source.seek(0)
        total_rows = sum(
            len(chunk)
            for chunk in pd.read_csv(data_source, chunksize=10_000)
        )
    except pd.errors.EmptyDataError:
        return {
            "dataset_id": clean_id,
            "columns": [],
            "rows": [],
            "total_rows": 0,
            "total_columns": 0,
        }
    except (pd.errors.ParserError, UnicodeDecodeError) as err:
        raise ValueError(f"Unable to preview the stored CSV dataset: {err}") from err

    return {
        "dataset_id": clean_id,
        "columns": columns,
        "rows": preview_rows,
        "total_rows": total_rows,
        "total_columns": len(columns),
    }


def _preview_value(value: Any) -> Any:
    if pd.isna(value):
        return None
    if hasattr(value, "item"):
        value = value.item()
    if isinstance(value, float) and not pd.notna(value):
        return None
    if isinstance(value, float) and value in (float("inf"), float("-inf")):
        return str(value)
    return value


def get_dataset_metadata(dataset_id: str) -> Dict[str, Any]:
    """
    Retrieves stored dataset metadata.

    Raises:
        ValueError: If dataset_id format is invalid.
        FileNotFoundError: If dataset does not exist.
    """
    _validate_dataset_id(dataset_id)
    clean_id = dataset_id.strip()

    if _is_vercel_environment():
        blob = _get_blob_sdk()
        try:
            data_metadata = blob.head_blob(
                _blob_path(clean_id, ".csv"),
            )
        except FileNotFoundError as err:
            raise FileNotFoundError(
                f"Dataset '{clean_id}' was not found in temporary storage."
            ) from err

        try:
            metadata_result = blob.get_blob(
                _blob_path(clean_id, ".json"),
                access="private",
            )
        except FileNotFoundError:
            if _is_expired(None, data_metadata.uploaded_at.timestamp(), EXPIRATION_HOURS):
                raise FileNotFoundError(
                    f"Dataset '{clean_id}' has expired and is no longer available."
                )
            return {
                "dataset_id": clean_id,
                "filename": "dataset.csv",
                "size_bytes": data_metadata.size,
            }
        metadata = json.loads(metadata_result.body.decode("utf-8"))
        created_at = metadata.get("created_at") if isinstance(metadata, dict) else None
        if _is_expired(
            created_at,
            data_metadata.uploaded_at.timestamp(),
            EXPIRATION_HOURS,
        ):
            raise FileNotFoundError(
                f"Dataset '{clean_id}' has expired and is no longer available."
            )
        return metadata

    s_dir = get_storage_dir()

    meta_file = s_dir / f"{clean_id}.json"
    data_file = s_dir / f"{clean_id}.csv"

    if not data_file.is_file():
        raise FileNotFoundError(f"Dataset '{clean_id}' was not found in temporary storage.")

    if meta_file.is_file():
        metadata = json.loads(meta_file.read_text(encoding="utf-8"))
        created_at = metadata.get("created_at") if isinstance(metadata, dict) else None
        if _is_expired(
            created_at,
            data_file.stat().st_mtime,
            EXPIRATION_HOURS,
        ):
            raise FileNotFoundError(
                f"Dataset '{clean_id}' has expired and is no longer available."
            )
        return metadata

    if _is_expired(None, data_file.stat().st_mtime, EXPIRATION_HOURS):
        raise FileNotFoundError(
            f"Dataset '{clean_id}' has expired and is no longer available."
        )

    return {
        "dataset_id": clean_id,
        "filename": "dataset.csv",
        "size_bytes": data_file.stat().st_size,
    }


def load_stored_dataframe(dataset_id: str) -> pd.DataFrame:
    """
    Loads a stored dataset into a validated pandas DataFrame.

    Raises:
        ValueError: If dataset_id format is invalid or CSV parsing fails.
        FileNotFoundError: If dataset does not exist.
    """
    file_bytes, _ = get_dataset(dataset_id)
    return read_csv_dataframe(file_bytes)


async def resolve_dataset_from_request(
    request: Request,
    file: Optional[UploadFile] = None,
    dataset_id: Optional[str] = None,
) -> Tuple[pd.DataFrame, str, str]:
    """
    Extracts and parses a DataFrame, filename, and dataset_id from either:
    1. An uploaded CSV file.
    2. A dataset_id provided via query, form, or JSON body.

    Returns:
        Tuple[pd.DataFrame, str, str]: (df, filename, dataset_id)

    Raises:
        HTTPException(400): If validation fails or neither input is provided.
        HTTPException(404): If dataset_id is not found.
        HTTPException(413): If file exceeds size limit.
        HTTPException(500): On unexpected server error.
    """
    # 1. If file was provided
    if file is not None:
        if not file.filename:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="No filename provided in upload.",
            )
        if not file.filename.lower().endswith(".csv"):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid file type. Only CSV files (.csv) are supported.",
            )
        try:
            contents = await read_upload_file_safely(file)
        finally:
            await file.close()

        try:
            df = read_csv_dataframe(contents)
        except ValueError as err:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=str(err),
            )

        stored_id = await run_in_threadpool(
            save_dataset,
            file_bytes=contents,
            filename=file.filename,
        )
        return df, file.filename, stored_id

    # 2. If dataset_id was not provided in query, inspect request body
    if not dataset_id:
        content_type = request.headers.get("content-type", "").lower()
        if "application/json" in content_type:
            try:
                body = await request.json()
                if isinstance(body, dict):
                    dataset_id = body.get("dataset_id")
            except Exception:
                pass
        elif (
            "multipart/form-data" in content_type
            or "application/x-www-form-urlencoded" in content_type
        ):
            try:
                form = await request.form()
                dataset_id = form.get("dataset_id")
                if not file and "file" in form:
                    potential_file = form["file"]
                    if isinstance(potential_file, UploadFile):
                        file = potential_file
                        return await resolve_dataset_from_request(request, file=file, dataset_id=None)
            except Exception:
                pass

    # 3. If neither file nor dataset_id is found
    if not dataset_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No file or dataset_id provided. Please upload a CSV file or provide an existing dataset_id.",
        )

    # 4. Load from stored dataset_id
    try:
        df = await run_in_threadpool(load_stored_dataframe, dataset_id)
        metadata = await run_in_threadpool(get_dataset_metadata, dataset_id)
    except ValueError as err:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(err),
        )
    except FileNotFoundError as err:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(err),
        )

    return df, metadata.get("filename", "dataset.csv"), dataset_id

