"""Brevo e-posta gondericisi: HTTPS API (Render ucretsiz plani SMTP portlarini kapatir)."""

import json

import httpx
import pytest

from app.core.config import EmailProvider, Settings
from app.services.email import BREVO_URL, BrevoSender, EmailMessage, build_sender

MESSAGE = EmailMessage(
    to="ogrenci@kampus.edu.tr", to_name="Ali Veli", subject="Konu", text="Merhaba"
)


def test_brevo_request_carries_the_key_sender_and_message() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(201, json={"messageId": "x"})

    client = httpx.Client(transport=httpx.MockTransport(handler))
    BrevoSender("gizli-anahtar", ("bildirim@kampus.edu.tr", "BakırçayFlow"), client).send(MESSAGE)

    [request] = seen
    assert str(request.url) == BREVO_URL
    assert request.headers["api-key"] == "gizli-anahtar"
    body = json.loads(request.content)
    assert body["sender"] == {"email": "bildirim@kampus.edu.tr", "name": "BakırçayFlow"}
    assert body["to"] == [{"email": "ogrenci@kampus.edu.tr", "name": "Ali Veli"}]
    assert (body["subject"], body["textContent"]) == ("Konu", "Merhaba")


def test_a_refused_request_is_an_error() -> None:
    client = httpx.Client(transport=httpx.MockTransport(lambda _: httpx.Response(401)))

    with pytest.raises(httpx.HTTPStatusError):
        BrevoSender("yanlis", ("a@b.c", "X"), client).send(MESSAGE)


def _settings(**values: object) -> Settings:
    base = {"database_url": "postgresql://x/y", "jwt_secret": "s" * 32}
    return Settings(**{**base, **values})  # type: ignore[arg-type]


def test_email_is_off_unless_a_provider_is_configured() -> None:
    assert build_sender(_settings()) is None
    sender = build_sender(
        _settings(
            email_provider=EmailProvider.BREVO,
            brevo_api_key="anahtar",
            email_from="bildirim@kampus.edu.tr",
        )
    )
    assert isinstance(sender, BrevoSender)


def test_brevo_without_a_key_or_sender_is_a_configuration_error() -> None:
    with pytest.raises(ValueError, match="BREVO_API_KEY"):
        _settings(email_provider=EmailProvider.BREVO)
