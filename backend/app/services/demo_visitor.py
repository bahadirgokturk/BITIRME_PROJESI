"""Sifresiz demo ziyaretcisi (docs/DEMO.md "QR ile demo").

Afisteki QR'i okutan herkese kendi gecici ziyaretci hesabi acilir: ortak hesap olsaydi ziyaretciler
birbirinin bildirimini ve fotografini gorurdu. Yetkisi siradan bildirenle aynidir; parolasi rastgele
uretilip atildigi icin normal giris ekranindan bu hesaba girilemez.
"""

import secrets
import uuid
from datetime import datetime, timedelta

from sqlalchemy.orm import Session

from app.core.constants import (
    DEMO_EMAIL_DOMAIN,
    DEMO_MAX_CASES_PER_VISITOR,
    DEMO_MAX_VISITORS_PER_DAY,
)
from app.core.errors import DemoCaseLimitError, DemoLimitError, NotFoundError
from app.core.security import hash_password
from app.models import User
from app.models.enums import ReporterKind, UserRole
from app.repositories import case_repository, organization_repository, user_repository

DEMO_NAME = "Demo Ziyaretçi"
_DAY = timedelta(days=1)
_PASSWORD_BYTES = 32


def is_demo(user: User) -> bool:
    return user.email.endswith(f"@{DEMO_EMAIL_DOMAIN}")


def create(session: Session, now: datetime) -> User:
    if user_repository.count_by_domain(session, DEMO_EMAIL_DOMAIN, now - _DAY) >= (
        DEMO_MAX_VISITORS_PER_DAY
    ):
        raise DemoLimitError()
    organizations = organization_repository.list_all(session)
    if not organizations:
        raise NotFoundError()
    number = user_repository.count_by_domain(session, DEMO_EMAIL_DOMAIN) + 1
    return user_repository.add(
        session,
        User(
            organization_id=organizations[0].id,
            email=f"ziyaretci-{uuid.uuid4().hex}@{DEMO_EMAIL_DOMAIN}",
            password_hash=hash_password(secrets.token_urlsafe(_PASSWORD_BYTES)),
            full_name=f"{DEMO_NAME} {number}",
            role=UserRole.REPORTER,
            reporter_kind=ReporterKind.VISITOR,
            is_active=True,
            must_change_password=False,
            created_at=now,
        ),
    )


def ensure_can_report(session: Session, user: User) -> None:
    if not is_demo(user):
        return
    if case_repository.count_by_reporter(session, user.id) >= DEMO_MAX_CASES_PER_VISITOR:
        raise DemoCaseLimitError()
