"""Yedek depo: dosya deposu (Supabase) uyudugunda fotograf kaybolmaz, veritabanina yazilir.

2026-12-06 ve 2026-12-12'de ucretsiz Supabase projesi 7 gun bos kalinca durdu ve yuklemeler dustu.
"""

from contextlib import nullcontext

import pytest
from sqlalchemy.orm import Session

from app.core.errors import StorageUnavailableError
from app.storage import DatabaseStorage, FallbackStorage

KEY = "42/" + "a" * 32 + ".jpg"


class FakePrimary:
    def __init__(self) -> None:
        self.files: dict[str, bytes] = {}
        self.down = False

    def save(self, key: str, data: bytes) -> None:
        self._check()
        self.files[key] = data

    def read(self, key: str) -> bytes:
        self._check()
        if key not in self.files:
            raise FileNotFoundError(key)
        return self.files[key]

    def keep_alive(self) -> None:
        self._check()

    def _check(self) -> None:
        if self.down:
            raise StorageUnavailableError()


@pytest.fixture
def primary() -> FakePrimary:
    return FakePrimary()


@pytest.fixture
def backup(db_session: Session) -> DatabaseStorage:
    return DatabaseStorage(lambda: nullcontext(db_session))


def test_upload_survives_a_paused_bucket(primary: FakePrimary, backup: DatabaseStorage) -> None:
    storage = FallbackStorage(primary, backup)
    primary.down = True

    storage.save(KEY, b"foto")

    assert storage.read(KEY) == b"foto"
    # Depo geri gelince yedekteki dosya yine acilir
    primary.down = False
    assert storage.read(KEY) == b"foto"


def test_working_bucket_does_not_fill_the_database(
    primary: FakePrimary, backup: DatabaseStorage
) -> None:
    storage = FallbackStorage(primary, backup)

    storage.save(KEY, b"foto")

    assert primary.files == {KEY: b"foto"}
    with pytest.raises(FileNotFoundError):
        backup.read(KEY)


def test_file_in_a_paused_bucket_is_unavailable_not_missing(
    primary: FakePrimary, backup: DatabaseStorage
) -> None:
    storage = FallbackStorage(primary, backup)
    storage.save(KEY, b"foto")
    primary.down = True

    with pytest.raises(StorageUnavailableError):
        storage.read(KEY)


def test_large_video_is_not_written_to_the_database(
    primary: FakePrimary, backup: DatabaseStorage, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("app.storage.BACKUP_MAX_BYTES", 3)
    primary.down = True

    with pytest.raises(StorageUnavailableError):
        FallbackStorage(primary, backup).save(KEY, b"uzun video")


def test_keep_alive_does_not_fail_the_monitoring_run(
    primary: FakePrimary, backup: DatabaseStorage
) -> None:
    primary.down = True

    FallbackStorage(primary, backup).keep_alive()
