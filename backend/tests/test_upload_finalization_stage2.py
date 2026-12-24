import json
import uuid

import pytest
from fastapi.testclient import TestClient

from app.data_engine import storage
from app.main import app
from app.routes import upload as upload_route


client = TestClient(app)


def _finalize_payload(dataset_id=None, pathname=None):
    dataset_id = dataset_id or str(uuid.uuid4())
    return {
        "dataset_id": dataset_id,
        "pathname": pathname or f"datasets/{dataset_id}.csv",
        "filename": "customers.csv",
    }


def test_finalize_rejects_invalid_uuid_and_mismatched_path(monkeypatch):
    monkeypatch.setattr(
        upload_route,
        "read_uploaded_blob_dataset",
        lambda dataset_id: pytest.fail("Blob must not be read for invalid input"),
    )

    invalid_uuid = client.post(
        "/upload/finalize",
        json=_finalize_payload(dataset_id="not-a-uuid", pathname="datasets/not-a-uuid.csv"),
    )
    assert invalid_uuid.status_code == 400
    assert "UUID" in invalid_uuid.json()["detail"]

    wrong_path = client.post(
        "/upload/finalize",
        json=_finalize_payload(pathname="datasets/another-id.csv"),
    )
    assert wrong_path.status_code == 400
    assert "pathname" in wrong_path.json()["detail"]


def test_finalize_rejects_oversized_blob_before_download(monkeypatch):
    dataset_id = str(uuid.uuid4())

    class BlobMetadata:
        pathname = f"datasets/{dataset_id}.csv"
        size = storage.MAX_UPLOAD_SIZE_BYTES + 1
        content_type = "text/csv"

    class BlobClient:
        def head_blob(self, pathname):
            return BlobMetadata()

        def get_blob(self, pathname, access):
            pytest.fail("Oversized Blob must be rejected before downloading")

    monkeypatch.setattr(storage, "_is_vercel_environment", lambda: True)
    monkeypatch.setattr(storage, "_get_blob_sdk", lambda: BlobClient())

    response = client.post("/upload/finalize", json=_finalize_payload(dataset_id))
    assert response.status_code == 413
    assert "50 MB" in response.json()["detail"]


def test_finalize_returns_not_found_for_missing_blob(monkeypatch):
    class BlobClient:
        def head_blob(self, pathname):
            raise FileNotFoundError("missing")

    monkeypatch.setattr(storage, "_is_vercel_environment", lambda: True)
    monkeypatch.setattr(storage, "_get_blob_sdk", lambda: BlobClient())

    response = client.post("/upload/finalize", json=_finalize_payload())
    assert response.status_code == 404


def test_finalize_parses_and_registers_existing_blob_without_uploading_csv(monkeypatch):
    dataset_id = str(uuid.uuid4())
    contents = b"name,age\nAda,36\n"
    metadata = {}

    monkeypatch.setattr(
        upload_route,
        "read_uploaded_blob_dataset",
        lambda supplied_id: contents if supplied_id == dataset_id else b"",
    )

    def register_existing(dataset_id, filename, size_bytes):
        metadata.update(
            dataset_id=dataset_id,
            filename=filename,
            size_bytes=size_bytes,
        )

    monkeypatch.setattr(upload_route, "register_existing_blob_dataset", register_existing)
    monkeypatch.setattr(
        upload_route,
        "save_dataset",
        lambda **kwargs: pytest.fail("Finalization must not re-upload or create a new ID"),
    )

    response = client.post("/upload/finalize", json=_finalize_payload(dataset_id))
    assert response.status_code == 200
    assert response.json() == {
        "status": "success",
        "message": "CSV file successfully processed.",
        "data": {
            "filename": "customers.csv",
            "row_count": 1,
            "column_count": 2,
            "columns": ["name", "age"],
            "dataset_id": dataset_id,
        },
    }
    assert metadata == {
        "dataset_id": dataset_id,
        "filename": "customers.csv",
        "size_bytes": len(contents),
    }


def test_register_existing_blob_writes_metadata_only(monkeypatch):
    dataset_id = str(uuid.uuid4())
    calls = []

    class BlobClient:
        def get_blob(self, pathname, access):
            raise FileNotFoundError("metadata not found")

        def put_blob(self, pathname, body, **options):
            calls.append((pathname, body, options))

    monkeypatch.setattr(storage, "_is_vercel_environment", lambda: True)
    monkeypatch.setattr(storage, "_get_blob_sdk", lambda: BlobClient())

    metadata = storage.register_existing_blob_dataset(
        dataset_id,
        "customers.csv",
        size_bytes=16,
    )

    assert len(calls) == 1
    pathname, body, options = calls[0]
    assert pathname == f"datasets/{dataset_id}.json"
    assert json.loads(body.decode("utf-8")) == metadata
    assert metadata["dataset_id"] == dataset_id
    assert metadata["filename"] == "customers.csv"
    assert metadata["size_bytes"] == 16
    assert "created_at" in metadata
    assert options == {
        "access": "private",
        "content_type": "application/json",
        "allow_overwrite": False,
    }


def test_register_existing_blob_is_idempotent_for_matching_retry(monkeypatch):
    dataset_id = str(uuid.uuid4())
    existing = {
        "dataset_id": dataset_id,
        "filename": "customers.csv",
        "size_bytes": 16,
        "created_at": 1234.5,
    }

    class BlobClient:
        def get_blob(self, pathname, access):
            return type(
                "BlobResult",
                (),
                {"body": json.dumps(existing).encode("utf-8")},
            )()

        def put_blob(self, *args, **kwargs):
            pytest.fail("A matching retry must not write metadata again")

    monkeypatch.setattr(storage, "_is_vercel_environment", lambda: True)
    monkeypatch.setattr(storage, "_get_blob_sdk", lambda: BlobClient())

    result = storage.register_existing_blob_dataset(
        dataset_id,
        "customers.csv",
        size_bytes=16,
    )

    assert result == existing


def test_register_existing_blob_rejects_different_existing_metadata(monkeypatch):
    dataset_id = str(uuid.uuid4())
    existing = {
        "dataset_id": dataset_id,
        "filename": "different.csv",
        "size_bytes": 16,
        "created_at": 1234.5,
    }

    class BlobClient:
        def get_blob(self, pathname, access):
            return type(
                "BlobResult",
                (),
                {"body": json.dumps(existing).encode("utf-8")},
            )()

        def put_blob(self, *args, **kwargs):
            pytest.fail("Different metadata must never be overwritten")

    monkeypatch.setattr(storage, "_is_vercel_environment", lambda: True)
    monkeypatch.setattr(storage, "_get_blob_sdk", lambda: BlobClient())

    with pytest.raises(
        ValueError,
        match="A different dataset is already registered",
    ):
        storage.register_existing_blob_dataset(
            dataset_id,
            "customers.csv",
            size_bytes=16,
        )


def test_finalize_repeated_request_is_successful(monkeypatch):
    dataset_id = str(uuid.uuid4())
    calls = []

    monkeypatch.setattr(
        upload_route,
        "read_uploaded_blob_dataset",
        lambda supplied_id: b"name,age\nAda,36\n",
    )

    def register_existing(dataset_id, filename, size_bytes):
        calls.append(
            {
                "dataset_id": dataset_id,
                "filename": filename,
                "size_bytes": size_bytes,
            }
        )

    monkeypatch.setattr(
        upload_route,
        "register_existing_blob_dataset",
        register_existing,
    )

    payload = _finalize_payload(dataset_id)
    first = client.post("/upload/finalize", json=payload)
    second = client.post("/upload/finalize", json=payload)

    assert first.status_code == 200
    assert second.status_code == 200
    assert first.json()["data"]["dataset_id"] == dataset_id
    assert second.json()["data"]["dataset_id"] == dataset_id
    assert calls == [
        {
            "dataset_id": dataset_id,
            "filename": "customers.csv",
            "size_bytes": len(b"name,age\nAda,36\n"),
        },
        {
            "dataset_id": dataset_id,
            "filename": "customers.csv",
            "size_bytes": len(b"name,age\nAda,36\n"),
        },
    ]
