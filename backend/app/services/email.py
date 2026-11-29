"""E-posta gonderimi (docs/DEPLOYMENT.md "E-posta").

Render'in ucretsiz plani SMTP portlarini kapatir; e-posta HTTPS API ile gider (Brevo: ucretsiz
katmanda gunde 300 e-posta, alan adi gerekmez, tek gonderici adresi dogrulanir). Saglayici
ayarlanmamissa e-posta kapalidir; sistem zil bildirimleriyle calismaya devam eder.
"""

from dataclasses import dataclass
from typing import Protocol

import httpx

from app.core.config import EmailProvider, Settings

BREVO_URL = "https://api.brevo.com/v3/smtp/email"
# Saglayici yavas ya da kapaliysa izleme turu takilmasin
REQUEST_TIMEOUT_SECONDS = 10.0


@dataclass(frozen=True)
class EmailMessage:
    to: str
    to_name: str
    subject: str
    text: str


class EmailSender(Protocol):
    def send(self, message: EmailMessage) -> None: ...


class BrevoSender:
    def __init__(
        self, api_key: str, sender: tuple[str, str], client: httpx.Client | None = None
    ) -> None:
        self._api_key = api_key
        self._email, self._name = sender
        self._client = client or httpx.Client(timeout=REQUEST_TIMEOUT_SECONDS)

    def send(self, message: EmailMessage) -> None:
        """Saglayici reddederse ya da ulasilamazsa httpx.HTTPError firlar (cagiran karar verir)."""
        response = self._client.post(
            BREVO_URL,
            headers={"api-key": self._api_key, "accept": "application/json"},
            json={
                "sender": {"email": self._email, "name": self._name},
                "to": [{"email": message.to, "name": message.to_name}],
                "subject": message.subject,
                "textContent": message.text,
            },
        )
        response.raise_for_status()


def build_sender(settings: Settings) -> EmailSender | None:
    """Ayarlanmis saglayicinin gondericisi; e-posta kapaliysa None."""
    if settings.email_provider is EmailProvider.NONE:
        return None
    # Ayarlar dogrulayicisi anahtar ve gondericinin dolu oldugunu garanti eder
    if settings.brevo_api_key is None or settings.email_from is None:
        raise ValueError("BREVO_API_KEY ve EMAIL_FROM gerekli")
    return BrevoSender(
        settings.brevo_api_key.get_secret_value(),
        (settings.email_from, settings.email_from_name),
    )
