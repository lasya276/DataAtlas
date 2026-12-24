"""
Batch 1 tests:
- 48-hour Vercel Blob retention cleanup and 1-hour orphan CSV grace period
- Pagination, non-matching path isolation, and deletion failure reporting
- Invalid upload finalization Blob cleanup
- Filename validation across /upload and /upload/finalize
- Safe Content-Disposition download headers
- Cleaned CSV size limit enforcement
"""

from dataclasses import dataclass
from datetime import datetime, timezone
import json
import os
import time
import uuid

import pytest
from fastapi.testclient import TestClient

from app.data_engine import storage
from app.main import app
from app.routes import clean as clean_route
from app.routes import upload as upload_route


client = TestClient(app)


@dataclass
class FakeListBlob:
    pathname: str
    uploaded_at: datetime
    size: int = 128
    url: str = ""
    download_url: str = ""
    etag: str = "etag"


def _utc_hours_ago(hours: float) -> datetime:
    return datetime.fromtimestamp(time.time() - (hours * 3600), tz=timezone.utc)


def test_blob_cleanup_deletes_expired_and_orphans_while_preserving_active(monkeypatch):
    expired_id = str(uuid.uuid4())
    active_id = str(uuid.uuid4())
    old_orphan_id = str(uuid.uuid4())
    recent_orphan_id = str(uuid.uuid4())
    old_meta_only_id = str(uuid.uuid4())

    listed = [
        FakeListBlob(f"datasets/{expired_id}.csv", _utc_hours_ago(49)),
        FakeListBlob(f"datasets/{expired_id}.json", _utc_hours_ago(49)),
        FakeListBlob(f"datasets/{active_id}.csv", _utc_hours_ago(47)),
        FakeListBlob(f"datasets/{active_id}.json", _utc_hours_ago(47)),
        FakeListBlob(f"datasets/{old_orphan_id}.csv", _utc_hours_ago(2)),
        FakeListBlob(f"datasets/{recent_orphan_id}.csv", _utc_hours_ago(0.5)),
        FakeListBlob(f"datasets/{old_meta_only_id}.json", _utc_hours_ago(49)),
        FakeListBlob("datasets/not-a-uuid.csv", _utc_hours_ago(100)),
        FakeListBlob("datasets/keep-me.txt", _utc_hours_ago(100)),
    ]

    deleted_calls = []

    class FakeBlobClient:
        def query_blobs(self, prefix=None):
            assert prefix == "datasets/"
            return iter(listed)

        def get_blob(self, pathname, access="private"):
            pytest.fail("Cleanup must use listing metadata without downloading Blob bodies")

        def delete_blob(self, targets):
            deleted_calls.append(targets)

    monkeypatch.setattr(storage, "_is_vercel_environment", lambda: True)
    monkeypatch.setattr(storage, "_get_blob_sdk", lambda: FakeBlobClient())

    result = storage.cleanup_expired_blob_datasets()

    assert result["failed_blobs"] == []
    assert result["deleted_datasets"] == 2
    assert result["deleted_orphans"] == 1
    assert set(result["deleted_blobs"]) == {
        f"datasets/{expired_id}.csv",
        f"datasets/{expired_id}.json",
        f"datasets/{old_orphan_id}.csv",
        f"datasets/{old_meta_only_id}.json",
    }
    assert len(deleted_calls) == 1

    # Running through cleanup_expired_datasets returns exact count
    assert storage.cleanup_expired_datasets() == 3


def test_blob_cleanup_handles_pagination_and_batches_of_1000(monkeypatch):
    # 600 expired datasets = 1200 Blob objects (> single 1000-object delete batch)
    expired_ids = [str(uuid.uuid4()) for _ in range(600)]
    page_1 = []
    page_2 = []
    for index, dataset_id in enumerate(expired_ids):
        items = [
            FakeListBlob(f"datasets/{dataset_id}.csv", _utc_hours_ago(50)),
            FakeListBlob(f"datasets/{dataset_id}.json", _utc_hours_ago(50)),
        ]
        if index < 300:
            page_1.extend(items)
        else:
            page_2.extend(items)

    def paginated_iterator():
        yield from page_1
        yield from page_2

    batch_sizes = []

    class FakeBlobClient:
        def query_blobs(self, prefix=None):
            assert prefix == "datasets/"
            return paginated_iterator()

        def delete_blob(self, targets):
            if isinstance(targets, str):
                batch_sizes.append(1)
            else:
                assert len(targets) <= storage.BLOB_DELETE_BATCH_SIZE
                batch_sizes.append(len(targets))

    monkeypatch.setattr(storage, "_is_vercel_environment", lambda: True)
    monkeypatch.setattr(storage, "_get_blob_sdk", lambda: FakeBlobClient())

    result = storage.cleanup_expired_blob_datasets()

    assert result["deleted_datasets"] == 600
    assert result["deleted_orphans"] == 0
    assert result["failed_blobs"] == []
    assert len(result["deleted_blobs"]) == 1200
    assert batch_sizes == [1000, 200]


def test_blob_cleanup_reports_partial_deletion_failures(monkeypatch):
    good_id = str(uuid.uuid4())
    bad_id = str(uuid.uuid4())
    listed = [
        FakeListBlob(f"datasets/{good_id}.csv", _utc_hours_ago(50)),
        FakeListBlob(f"datasets/{good_id}.json", _utc_hours_ago(50)),
        FakeListBlob(f"datasets/{bad_id}.csv", _utc_hours_ago(50)),
        FakeListBlob(f"datasets/{bad_id}.json", _utc_hours_ago(50)),
    ]

    class FakeBlobClient:
        def query_blobs(self, prefix=None):
            return iter(listed)

        def delete_blob(self, targets):
            if isinstance(targets, list):
                raise RuntimeError("batch failure")
            if targets == f"datasets/{bad_id}.csv":
                raise RuntimeError("permission denied")
            if targets == f"datasets/{good_id}.json":
                # Simulate already deleted on repeat attempt (idempotent)
                raise FileNotFoundError("already gone")

    monkeypatch.setattr(storage, "_is_vercel_environment", lambda: True)
    monkeypatch.setattr(storage, "_get_blob_sdk", lambda: FakeBlobClient())

    result = storage.cleanup_expired_blob_datasets()

    assert result["deleted_datasets"] == 1
    assert result["deleted_orphans"] == 0
    assert set(result["deleted_blobs"]) == {
        f"datasets/{good_id}.csv",
        f"datasets/{good_id}.json",
        f"datasets/{bad_id}.json",
    }
    assert result["failed_blobs"] == [
        {"pathname": f"datasets/{bad_id}.csv", "error": "permission denied"}
    ]

    with pytest.raises(RuntimeError, match="Failed to delete 1 expired Blob object"):
        storage.cleanup_expired_datasets()


def test_local_cleanup_still_deletes_expired_and_preserves_active(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, "_is_vercel_environment", lambda: False)
    monkeypatch.setattr(storage, "STORAGE_DIR", tmp_path)

    expired_id = storage.save_dataset(b"a\n1\n", "expired.csv")
    active_id = storage.save_dataset(b"a\n2\n", "active.csv")

    meta_path = tmp_path / f"{expired_id}.json"
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    meta["created_at"] = time.time() - (49 * 3600)
    meta_path.write_text(json.dumps(meta), encoding="utf-8")

    cleaned = storage.cleanup_expired_datasets()

    assert cleaned == 1
    assert not (tmp_path / f"{expired_id}.csv").exists()
    assert not (tmp_path / f"{expired_id}.json").exists()
    assert (tmp_path / f"{active_id}.csv").exists()
    assert (tmp_path / f"{active_id}.json").exists()


def test_local_cleanup_deletes_old_orphan_csv_but_preserves_active_orphan(
    tmp_path,
    monkeypatch,
):
    monkeypatch.setattr(storage, "_is_vercel_environment", lambda: False)
    monkeypatch.setattr(storage, "STORAGE_DIR", tmp_path)

    old_orphan_id = str(uuid.uuid4())
    recent_orphan_id = str(uuid.uuid4())
    old_orphan = tmp_path / f"{old_orphan_id}.csv"
    recent_orphan = tmp_path / f"{recent_orphan_id}.csv"
    old_orphan.write_bytes(b"a\n1\n")
    recent_orphan.write_bytes(b"a\n2\n")

    old_time = time.time() - (2 * 3600)
    os.utime(old_orphan, (old_time, old_time))

    cleaned = storage.cleanup_expired_datasets()

    assert cleaned == 1
    assert not old_orphan.exists()
    assert recent_orphan.exists()


def test_scheduled_cleanup_requires_cron_secret(monkeypatch):
    monkeypatch.setenv("CRON_SECRET", "test-cron-secret-at-least-16")
    monkeypatch.setattr(
        storage,
        "cleanup_expired_blob_datasets",
        lambda: pytest.fail("Unauthorized cleanup must not run"),
    )

    response = client.get("/cron/cleanup")

    assert response.status_code == 401


def test_scheduled_cleanup_reports_partial_failures(monkeypatch):
    monkeypatch.setenv("CRON_SECRET", "test-cron-secret-at-least-16")
    monkeypatch.setattr(
        storage,
        "cleanup_expired_blob_datasets",
        lambda: {
            "deleted_datasets": 1,
            "deleted_orphans": 1,
            "deleted_blobs": ["datasets/a.csv"],
            "failed_blobs": [
                {"pathname": "datasets/b.csv", "error": "permission denied"}
            ],
        },
    )

    response = client.get(
        "/cron/cleanup",
        headers={"Authorization": "Bearer test-cron-secret-at-least-16"},
    )

    assert response.status_code == 500
    assert response.json()["failed_blobs"][0]["pathname"] == "datasets/b.csv"


def test_finalize_attempts_best_effort_blob_deletion_for_invalid_csv(monkeypatch):
    dataset_id = str(uuid.uuid4())
    deleted = []

    monkeypatch.setattr(
        upload_route,
        "read_uploaded_blob_dataset",
        lambda supplied_id: b"\xff\xfe\x00\x00",  # Invalid UTF-8
    )
    monkeypatch.setattr(
        upload_route,
        "delete_dataset_blob",
        lambda supplied_id, suffix=".csv": deleted.append((supplied_id, suffix)) or True,
    )

    response = client.post(
        "/upload/finalize",
        json={
            "dataset_id": dataset_id,
            "pathname": f"datasets/{dataset_id}.csv",
            "filename": "broken.csv",
        },
    )

    assert response.status_code == 400
    assert deleted == [(dataset_id, ".csv")]


def test_finalize_keeps_400_error_if_invalid_blob_deletion_fails(monkeypatch):
    dataset_id = str(uuid.uuid4())

    monkeypatch.setattr(upload_route, "read_uploaded_blob_dataset", lambda supplied_id: b"")

    def boom(supplied_id, suffix=".csv"):
        raise RuntimeError("transient blob error")

    monkeypatch.setattr(upload_route, "delete_dataset_blob", boom)

    response = client.post(
        "/upload/finalize",
        json={
            "dataset_id": dataset_id,
            "pathname": f"datasets/{dataset_id}.csv",
            "filename": "empty.csv",
        },
    )

    assert response.status_code == 400
    assert "empty" in response.json()["detail"].lower()


def test_finalize_does_not_delete_blob_when_metadata_registration_fails(monkeypatch):
    dataset_id = str(uuid.uuid4())
    deleted = []

    monkeypatch.setattr(
        upload_route,
        "read_uploaded_blob_dataset",
        lambda supplied_id: b"a,b\n1,2\n",
    )
    monkeypatch.setattr(
        upload_route,
        "delete_dataset_blob",
        lambda supplied_id, suffix=".csv": deleted.append((supplied_id, suffix)),
    )

    def fail_register(**kwargs):
        raise ValueError("Metadata already exists")

    monkeypatch.setattr(upload_route, "register_existing_blob_dataset", fail_register)

    response = client.post(
        "/upload/finalize",
        json={
            "dataset_id": dataset_id,
            "pathname": f"datasets/{dataset_id}.csv",
            "filename": "valid.csv",
        },
    )

    assert response.status_code == 400
    assert deleted == []


@pytest.mark.parametrize(
    "bad_filename",
    [
        "../secret.csv",
        "dir/file.csv",
        "dir\\file.csv",
        "a..b.csv",
        'evil"name.csv',
        "evil'name.csv",
        "evil\rname.csv",
        "evil\nname.csv",
        "evil\tname.csv",
        "evil\x00name.csv",
        " leading.csv",
        "trailing.csv ",
        ".csv",
        ("a" * 252) + ".csv",
    ],
)
def test_upload_and_finalize_reject_unsafe_filenames(bad_filename, monkeypatch):
    from fastapi import HTTPException

    dataset_id = str(uuid.uuid4())
    monkeypatch.setattr(
        upload_route,
        "read_uploaded_blob_dataset",
        lambda supplied_id: pytest.fail("Must reject unsafe filename before Blob read"),
    )

    # 1. Shared validator rejects every literal unsafe filename
    with pytest.raises(HTTPException) as exc_info:
        upload_route._validate_original_filename(bad_filename)
    assert exc_info.value.status_code == 400

    # 2. JSON /upload/finalize passes literal filename straight to server validation
    finalize_res = client.post(
        "/upload/finalize",
        json={
            "dataset_id": dataset_id,
            "pathname": f"datasets/{dataset_id}.csv",
            "filename": bad_filename,
        },
    )
    assert finalize_res.status_code == 400

    # 3. Multipart /upload rejects unsafe filenames that httpx does not percent-encode
    if not any(ch in bad_filename for ch in ('"', "\r", "\n", "\t", "\x00")):
        upload_res = client.post(
            "/upload",
            files={"file": (bad_filename, b"a\n1\n", "text/csv")},
        )
        assert upload_res.status_code == 400


def test_download_header_sanitizes_unsafe_filenames(monkeypatch):
    header = clean_route._build_content_disposition('evil"\r\nX-Injected: 1/..\\data.csv')
    assert "\r" not in header
    assert "\n" not in header
    assert "X-Injected" not in header or 'filename="' in header
    assert header.startswith('attachment; filename="')
    assert header.count('"') == 2

    unicode_header = clean_route._build_content_disposition("café_data.csv")
    assert "filename*=UTF-8''" in unicode_header
    assert "\r" not in unicode_header and "\n" not in unicode_header

    dataset_id = str(uuid.uuid4())
    monkeypatch.setattr(
        clean_route,
        "get_dataset",
        lambda supplied_id: (b"a\n1\n", 'bad"\r\nname.csv'),
    )
    response = client.get(f"/clean/download/{dataset_id}")
    assert response.status_code == 200
    disposition = response.headers["content-disposition"]
    assert "\r" not in disposition
    assert "\n" not in disposition
    assert disposition.startswith('attachment; filename="')
    assert disposition.count('"') == 2


def test_clean_rejects_cleaned_csv_exceeding_max_size(monkeypatch):
    # Upload small CSV first
    upload_res = client.post(
        "/upload",
        files={"file": ("small.csv", b"col\na\na\n", "text/csv")},
    )
    assert upload_res.status_code == 200
    dataset_id = upload_res.json()["data"]["dataset_id"]

    # Shrink limit AFTER upload so value expansion pushes cleaned CSV past the cap
    monkeypatch.setattr(storage, "MAX_UPLOAD_SIZE_BYTES", 64)
    monkeypatch.setattr(
        clean_route,
        "save_dataset",
        lambda **kwargs: pytest.fail("Oversized cleaned CSV must not be saved"),
    )

    response = client.post(
        "/clean",
        json={
            "dataset_id": dataset_id,
            "operations": {"value_mapping": {"col": {"a": "x" * 100}}},
        },
    )
    assert response.status_code == 413
    assert "Cleaned CSV size exceeds" in response.json()["detail"]
