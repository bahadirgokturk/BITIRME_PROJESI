"""Dosya depolama adaptorleri. Servisler yalniz Storage arayuzunu bilir (docs/ARCHITECTURE.md).

local: disk (gelistirme, staging). s3: S3 uyumlu bucket (production; Render diski her yeniden
baslatmada silinir). Hangisinin kullanilacagi STORAGE_BACKEND ayarindan secilir (build_storage).
Bucket'a ulasilamazsa fotograf veritabanina yazilir (FallbackStorage): ucretsiz Supabase projesi
7 gun bos kalinca durur, gosterim sirasinda yukleme dusmesin.
"""

import logging
import re
from collections.abc import Callable
from contextlib import AbstractContextManager
from pathlib import Path
from typing import Any, Protocol

from botocore.exceptions import BotoCoreError
from sqlalchemy.orm import Session

from app.core.config import Settings, StorageBackend
from app.core.database import get_session_factory
from app.core.errors import StorageUnavailableError
from app.repositories import stored_file_repository

# Anahtarlar sunucuda uretilir: "<case_id>/<rastgele hex>.<uzanti>"; baska bicim reddedilir
_KEY_PATTERN = re.compile(r"^\d+/[0-9a-f]{32}\.(jpg|png|webp|mp4|mov)$")

# Yedek depo veritabanidir (Neon ucretsiz: 0,5 GB): telefon fotografi sigar, video yazilmaz
BACKUP_MAX_BYTES = 10 * 1024 * 1024
# Bucket cevap vermezse kullanici dakikalarca beklemesin; yedege hizla gecilir
S3_CONNECT_TIMEOUT_SECONDS = 5
S3_READ_TIMEOUT_SECONDS = 20
S3_MAX_ATTEMPTS = 2

logger = logging.getLogger(__name__)


class InvalidStorageKeyError(ValueError):
    """Anahtar beklenen bicimde degil (dizin disina cikma girisimi olabilir)."""


class Storage(Protocol):
    def save(self, key: str, data: bytes) -> None: ...

    def read(self, key: str) -> bytes: ...

    def delete(self, key: str) -> None:
        """Dosya zaten yoksa sessizce gecer (S3 davranisi)."""
        ...

    def keep_alive(self) -> None:
        """Gunluk izleme turunda cagrilir: bos duran ucretsiz depo uykuya gecmesin."""
        ...


def _checked(key: str) -> str:
    if not _KEY_PATTERN.fullmatch(key):
        raise InvalidStorageKeyError(key)
    return key


class LocalStorage:
    def __init__(self, root: Path) -> None:
        self._root = root

    def save(self, key: str, data: bytes) -> None:
        path = self._path(key)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)

    def read(self, key: str) -> bytes:
        return self._path(key).read_bytes()

    def delete(self, key: str) -> None:
        self._path(key).unlink(missing_ok=True)

    def keep_alive(self) -> None:
        return None

    def _path(self, key: str) -> Path:
        return self._root / _checked(key)


class S3Storage:
    """boto3 istemcisiyle; testlerde ayni iki metodu olan sahte istemci verilir."""

    def __init__(self, client: Any, bucket: str) -> None:
        self._client = client
        self._bucket = bucket
        # Ret (or. 540 proje durdu) ve ag hatasi (adres yok, zaman asimi)
        self._unavailable = (client.exceptions.ClientError, BotoCoreError)

    def save(self, key: str, data: bytes) -> None:
        checked = _checked(key)
        try:
            self._client.put_object(Bucket=self._bucket, Key=checked, Body=data)
        except self._unavailable as error:
            # Ham 500 yerine kullaniciya anlasilir 503; ayrinti loglara gider
            raise StorageUnavailableError() from error

    def read(self, key: str) -> bytes:
        try:
            response = self._client.get_object(Bucket=self._bucket, Key=_checked(key))
        except self._client.exceptions.NoSuchKey as error:
            # Yerel depodaki eksik dosya ile ayni davranis
            raise FileNotFoundError(key) from error
        except self._unavailable as error:
            raise StorageUnavailableError() from error
        body: bytes = response["Body"].read()
        return body

    def delete(self, key: str) -> None:
        checked = _checked(key)
        try:
            self._client.delete_object(Bucket=self._bucket, Key=checked)
        except self._unavailable as error:
            raise StorageUnavailableError() from error

    def keep_alive(self) -> None:
        try:
            self._client.list_objects_v2(Bucket=self._bucket, MaxKeys=1)
        except self._unavailable as error:
            raise StorageUnavailableError() from error


class DatabaseStorage:
    """Kendi oturumunu acar: dosya, istegin transaction'indan bagimsizdir (bucket gibi)."""

    def __init__(self, sessions: Callable[[], AbstractContextManager[Session]]) -> None:
        self._sessions = sessions

    def save(self, key: str, data: bytes) -> None:
        with self._sessions() as session:
            stored_file_repository.add(session, _checked(key), data)
            session.commit()

    def read(self, key: str) -> bytes:
        with self._sessions() as session:
            data = stored_file_repository.get(session, _checked(key))
        if data is None:
            raise FileNotFoundError(key)
        return data

    def delete(self, key: str) -> None:
        with self._sessions() as session:
            stored_file_repository.delete(session, _checked(key))
            session.commit()

    def keep_alive(self) -> None:
        return None


class FallbackStorage:
    """Once asil depo; ulasilamazsa yedek. Asil depo calisirken veritabanina dosya yazilmaz."""

    def __init__(self, primary: Storage, backup: Storage) -> None:
        self._primary = primary
        self._backup = backup

    def save(self, key: str, data: bytes) -> None:
        try:
            self._primary.save(key, data)
        except StorageUnavailableError:
            if len(data) > BACKUP_MAX_BYTES:
                raise
            logger.warning("Dosya deposuna ulasilamadi; yedege yaziliyor", exc_info=True)
            self._backup.save(key, data)

    def read(self, key: str) -> bytes:
        try:
            return self._primary.read(key)
        except (FileNotFoundError, StorageUnavailableError) as error:
            try:
                return self._backup.read(key)
            except FileNotFoundError:
                # Yedekte de yok: asil sebep (dosya yok ya da depo kapali) soylenir
                raise error from None

    def delete(self, key: str) -> None:
        try:
            self._primary.delete(key)
        except StorageUnavailableError:
            # Kaydi silinmis dosyaya zaten ulasilamaz; bucket'ta sahipsiz kalabilir
            logger.warning("Dosya deposuna ulasilamadi; dosya silinemedi", exc_info=True)
        self._backup.delete(key)

    def keep_alive(self) -> None:
        try:
            self._primary.keep_alive()
        except StorageUnavailableError:
            # Izleme turu dusmesin; yuklemeler bu sirada yedege gider
            logger.warning("Dosya deposu cevap vermiyor", exc_info=True)


def _s3_client(settings: Settings) -> Any:
    # Yalniz s3 secilince yuklenir: gelistirme ve testler boto3'e ihtiyac duymaz
    import boto3
    from botocore.config import Config

    secret = settings.s3_secret_access_key
    return boto3.client(
        "s3",
        endpoint_url=settings.s3_endpoint_url,
        region_name=settings.s3_region,
        aws_access_key_id=settings.s3_access_key_id,
        aws_secret_access_key=secret.get_secret_value() if secret else None,
        # Supabase Storage ve MinIO "bucket.alanadi" adresini tanimaz: alanadi/bucket/anahtar
        config=Config(
            s3={"addressing_style": "path"},
            connect_timeout=S3_CONNECT_TIMEOUT_SECONDS,
            read_timeout=S3_READ_TIMEOUT_SECONDS,
            retries={"max_attempts": S3_MAX_ATTEMPTS},
        ),
    )


def build_storage(settings: Settings) -> Storage:
    if settings.storage_backend is StorageBackend.S3 and settings.s3_bucket:
        bucket = S3Storage(_s3_client(settings), settings.s3_bucket)
        return FallbackStorage(bucket, DatabaseStorage(lambda: get_session_factory()()))
    return LocalStorage(Path(settings.storage_local_path))
