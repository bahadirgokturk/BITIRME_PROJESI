from sqlalchemy import delete as sql_delete
from sqlalchemy.orm import Session

from app.models import StoredFile


def add(session: Session, key: str, data: bytes) -> None:
    session.add(StoredFile(key=key, data=data))
    session.flush()


def get(session: Session, key: str) -> bytes | None:
    stored = session.get(StoredFile, key)
    return None if stored is None else stored.data


def delete(session: Session, key: str) -> None:
    session.execute(sql_delete(StoredFile).where(StoredFile.key == key))
