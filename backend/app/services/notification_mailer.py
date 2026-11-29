"""Zil bildirimlerini e-postaya donusturur (izleme turunda, docs/DEPLOYMENT.md "E-posta").

Bildirim olay kaydiyla ayni transaction'da yazilir; e-posta oraya konmaz (saglayici yavaslarsa
kullanicinin istegi beklemesin, transaction geri alinirsa e-posta gitmis olmasin). Izleme turu son
bir gunun, henuz okunmamis ve gonderilmemis bildirimlerini toplu gonderir. Kullanici bildirimi
uygulamada zaten okuduysa e-posta gitmez.
"""

import logging
from datetime import datetime, timedelta

import httpx
from sqlalchemy.orm import Session

from app.models import Notification, User
from app.models.enums import UserRole
from app.repositories import notification_repository
from app.services.email import EmailMessage, EmailSender

# Bundan eski bildirim e-postayla gonderilmez (e-posta sonradan acilirsa eski yigin gitmesin)
EMAIL_MAX_AGE = timedelta(days=1)
# Bir turda en fazla bu kadar e-posta (Brevo ucretsiz: gunde 300)
EMAIL_BATCH = 50
SUBJECT_PREFIX = "BakırçayFlow"

# Bildirimdeki kayit, kisinin rolune gore kendi ekraninda acilir (frontend lib/notifications.ts)
CASE_SCREEN: dict[UserRole, str] = {
    UserRole.REPORTER: "/cases",
    UserRole.STAFF: "/staff/cases",
    UserRole.MANAGER: "/manager/cases",
    UserRole.ADMIN: "/manager/cases",
}

logger = logging.getLogger(__name__)


def deliver(session: Session, sender: EmailSender, app_url: str, now: datetime) -> int:
    """Bekleyen e-postalari gonderir; saglayici hata verirse durur, kalanlar sonraki tura kalir."""
    pending = notification_repository.pending_email(session, now - EMAIL_MAX_AGE, EMAIL_BATCH)
    sent = 0
    for notification, user in pending:
        try:
            sender.send(_message(notification, user, app_url))
        except httpx.HTTPError:
            logger.warning("E-posta gonderilemedi; sonraki turda yeniden denenecek", exc_info=True)
            break
        notification.emailed_at = now
        sent += 1
    return sent


def _message(notification: Notification, user: User, app_url: str) -> EmailMessage:
    link = f"{app_url}{CASE_SCREEN[user.role]}/{notification.case_id}"
    text = (
        f"Merhaba {user.full_name},\n\n"
        f"{notification.message}\n\n"
        f"Bildirim: {notification.case_title}\n"
        f"Ayrıntı: {link}\n\n"
        "Bu e-posta BakırçayFlow tarafından otomatik gönderildi."
    )
    return EmailMessage(
        to=user.email,
        to_name=user.full_name,
        subject=f"{SUBJECT_PREFIX}: {notification.message}",
        text=text,
    )
