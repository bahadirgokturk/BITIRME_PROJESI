"""S3 uyumlu depo (production E7-3): Render diski kalici degil, fotograflar bucket'ta tutulur.

Gercek servis yerine sahte istemci: yalniz put_object/get_object cagrilari ve hata eslemesi denenir.
"""

from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from botocore.exceptions import EndpointConnectionError
from pydantic import ValidationError

from app.core.config import Settings
from app.core.errors import StorageUnavailableError
from app.storage import (
    FallbackStorage,
    InvalidStorageKeyError,
    LocalStorage,
    S3Storage,
    build_storage,
)

KEY = "42/" + "a" * 32 + ".jpg"
BASE = {"database_url": "postgresql://u:p@db/x", "jwt_secret": "x" * 40}
S3_SETTINGS = {
    "storage_backend": "s3",
    "s3_bucket": "campusflow-prod",
    "s3_endpoint_url": "https://abc.supabase.co/storage/v1/s3",
    "s3_access_key_id": "anahtar",
    "s3_secret_access_key": "gizli",
}


class NoSuchKeyError(Exception):
    pass


class FakeClientError(Exception):
    pass


class FakeS3:
    exceptions = SimpleNamespace(NoSuchKey=NoSuchKeyError, ClientError=FakeClientError)

    def __init__(self) -> None:
        self.objects: dict[tuple[str, str], bytes] = {}

    def put_object(self, *, Bucket: str, Key: str, Body: bytes) -> None:  # noqa: N803 - boto3 adlari
        self.objects[(Bucket, Key)] = Body

    def get_object(self, *, Bucket: str, Key: str) -> dict[str, Any]:  # noqa: N803 - boto3 adlari
        if (Bucket, Key) not in self.objects:
            raise NoSuchKeyError(Key)
        body = self.objects[(Bucket, Key)]
        return {"Body": SimpleNamespace(read=lambda: body)}

    def delete_object(self, *, Bucket: str, Key: str) -> None:  # noqa: N803 - boto3 adlari
        self.objects.pop((Bucket, Key), None)


def test_saved_file_is_read_back_from_the_bucket() -> None:
    client = FakeS3()
    storage = S3Storage(client, "kova")

    storage.save(KEY, b"foto")

    assert client.objects == {("kova", KEY): b"foto"}
    assert storage.read(KEY) == b"foto"


def test_bucket_refusing_the_upload_is_a_503_not_a_crash() -> None:
    # Supabase ucretsiz proje 7 gun bostayken durur ve PutObject 540 doner (2026-12 canli olay)
    client = FakeS3()

    def refuse(**_: Any) -> None:
        raise FakeClientError("540")

    client.put_object = refuse  # type: ignore[method-assign]

    with pytest.raises(StorageUnavailableError) as error:
        S3Storage(client, "kova").save(KEY, b"foto")
    assert error.value.status == 503


def test_network_error_is_unavailable_too() -> None:
    client = FakeS3()

    def unreachable(**_: Any) -> None:
        raise EndpointConnectionError(endpoint_url="https://abc.supabase.co")

    client.get_object = unreachable  # type: ignore[assignment, method-assign]

    with pytest.raises(StorageUnavailableError):
        S3Storage(client, "kova").read(KEY)


def test_missing_object_behaves_like_a_missing_local_file() -> None:
    with pytest.raises(FileNotFoundError):
        S3Storage(FakeS3(), "kova").read(KEY)


@pytest.mark.parametrize("key", ["../etc/passwd", "42/x.jpg", "42/" + "a" * 32 + ".exe"])
def test_invalid_key_never_reaches_the_bucket(key: str) -> None:
    client = FakeS3()

    with pytest.raises(InvalidStorageKeyError):
        S3Storage(client, "kova").save(key, b"x")
    assert client.objects == {}


def test_local_is_the_default_backend(tmp_path: Path) -> None:
    settings = Settings(**BASE, storage_local_path=str(tmp_path))

    assert isinstance(build_storage(settings), LocalStorage)


def test_s3_backend_builds_a_bucket_storage(monkeypatch: pytest.MonkeyPatch) -> None:
    seen: dict[str, Any] = {}

    def fake_client(settings: Settings) -> FakeS3:
        seen["endpoint"] = settings.s3_endpoint_url
        return FakeS3()

    monkeypatch.setattr("app.storage._s3_client", fake_client)

    storage = build_storage(Settings(**BASE, **S3_SETTINGS))

    # Bucket'a ulasilamazsa fotograf veritabanina yazilir
    assert isinstance(storage, FallbackStorage)
    assert seen["endpoint"] == S3_SETTINGS["s3_endpoint_url"]


@pytest.mark.parametrize("missing", ["s3_bucket", "s3_access_key_id", "s3_secret_access_key"])
def test_s3_backend_requires_bucket_and_keys(missing: str) -> None:
    incomplete = {k: v for k, v in S3_SETTINGS.items() if k != missing}

    with pytest.raises(ValidationError, match=missing.upper()):
        Settings(**BASE, **incomplete)


def test_secret_key_is_not_shown_in_settings_repr() -> None:
    assert "gizli" not in repr(Settings(**BASE, **S3_SETTINGS))


def test_custom_endpoint_uses_path_style_addresses() -> None:
    # Supabase/MinIO "bucket.alanadi" adresini tanimaz; istek "alanadi/bucket/anahtar" olur
    from app.storage import _s3_client

    client = _s3_client(Settings(**BASE, **S3_SETTINGS, s3_region="eu-central-1"))

    assert client.meta.config.s3["addressing_style"] == "path"
    assert client.meta.region_name == "eu-central-1"
    assert client.meta.endpoint_url == S3_SETTINGS["s3_endpoint_url"]


def test_deleted_file_is_gone_from_the_bucket() -> None:
    client = FakeS3()
    storage = S3Storage(client, "kova")
    storage.save(KEY, b"foto")

    storage.delete(KEY)

    assert client.objects == {}


def test_deleted_file_is_gone_from_the_disk(tmp_path: Path) -> None:
    storage = LocalStorage(tmp_path)
    storage.save(KEY, b"foto")

    storage.delete(KEY)

    with pytest.raises(FileNotFoundError):
        storage.read(KEY)


def test_unreachable_bucket_does_not_keep_the_backup_copy(tmp_path: Path) -> None:
    client = FakeS3()

    def refuse(**_: Any) -> None:
        raise FakeClientError("540")

    client.delete_object = refuse  # type: ignore[method-assign]
    backup = LocalStorage(tmp_path)
    backup.save(KEY, b"foto")

    FallbackStorage(S3Storage(client, "kova"), backup).delete(KEY)

    with pytest.raises(FileNotFoundError):
        backup.read(KEY)
