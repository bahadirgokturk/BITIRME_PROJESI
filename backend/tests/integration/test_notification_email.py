"""Bildirim e-postalari (docs/DEPLOYMENT.md "E-posta"): zil bildirimleri izleme turunda e-postaya
donusur. Okunmus, eski ya da pasif kullaniciya ait bildirim gonderilmez; saglayici hata verirse
bildirim bir sonraki tura kalir."""

from dataclasses import dataclass, field
from datetime import timedelta

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models import Notification, User
from app.models.enums import UserRole
from app.services.email import EmailMessage
from app.services.monitoring_service import MonitoringService
from tests.integration.conftest import FrozenClock
from tests.integration.factories import (
    bearer,
    make_department,
    make_location,
    make_organization,
    make_user,
)

APP_URL = "https://kampus.example.com"
Headers = dict[str, str]


@dataclass
class FakeSender:
    sent: list[EmailMessage] = field(default_factory=list)
    fail: bool = False
    attempts: int = 0

    def send(self, message: EmailMessage) -> None:
        self.attempts += 1
        if self.fail:
            raise httpx.ConnectError("saglayiciya ulasilamadi")
        self.sent.append(message)


@dataclass
class World:
    session: Session
    clock: FrozenClock
    staff: User
    manager: Headers
    case_id: int
    department_id: int


@pytest.fixture
def world(client: TestClient, db_session: Session, clock: FrozenClock) -> World:
    organization = make_organization(db_session)
    support = make_department(db_session, organization, "SUPPORT_SERVICES")
    reporter = make_user(db_session, email="ogrenci@kampus.edu.tr", organization=organization)
    staff = make_user(
        db_session,
        email="temizlik@kampus.edu.tr",
        role=UserRole.STAFF,
        organization=organization,
        department_id=support.id,
    )
    staff.full_name = "Ayşe Temiz"
    make_user(
        db_session,
        email="mudur@kampus.edu.tr",
        role=UserRole.MANAGER,
        organization=organization,
        department_id=support.id,
    )
    body = {
        "description": "Tuvalette sabunluk tamamen boş.",
        "location_id": make_location(db_session, organization).id,
    }
    created = client.post("/api/v1/cases", json=body, headers=bearer(client, reporter.email))
    return World(
        db_session,
        clock,
        staff,
        bearer(client, "mudur@kampus.edu.tr"),
        created.json()["id"],
        support.id,
    )


def _assign_to_staff(client: TestClient, world: World) -> None:
    body = {"department_id": world.department_id, "user_id": world.staff.id}
    url = f"/api/v1/cases/{world.case_id}/assign"
    assert client.post(url, json=body, headers=world.manager).status_code == 200


def _tick(world: World, sender: FakeSender) -> None:
    MonitoringService(
        world.session, world.clock, agents_enabled=False, mailer=(sender, APP_URL)
    ).tick()


def test_a_new_notification_is_emailed_once_with_a_link_to_the_case(
    client: TestClient, world: World
) -> None:
    _assign_to_staff(client, world)
    sender = FakeSender()

    _tick(world, sender)
    _tick(world, sender)

    [message] = sender.sent
    assert message.to == "temizlik@kampus.edu.tr"
    assert message.to_name == "Ayşe Temiz"
    # Resmi dil: role gore hitap, kurum imzasi
    assert message.text.startswith("Sayın Personelimiz,")
    assert "Size yeni bir görev atandı." in message.text
    assert "Saygılarımızla,\nİzmir Bakırçay Üniversitesi" in message.text
    assert f"{APP_URL}/staff/cases/{world.case_id}" in message.text
    assert message.subject.startswith("BakırçayFlow:")


def test_read_old_or_inactive_notifications_are_not_emailed(
    client: TestClient, world: World
) -> None:
    _assign_to_staff(client, world)
    [notification] = world.session.query(Notification).all()
    sender = FakeSender()

    notification.read_at = world.clock.now()
    world.session.flush()
    _tick(world, sender)
    notification.read_at = None
    notification.created_at = world.clock.now() - timedelta(days=2)
    world.session.flush()
    _tick(world, sender)
    notification.created_at = world.clock.now()
    world.staff.is_active = False
    world.session.flush()
    _tick(world, sender)

    assert sender.sent == []


def test_a_provider_failure_leaves_the_email_for_the_next_round(
    client: TestClient, world: World
) -> None:
    _assign_to_staff(client, world)
    failing = FakeSender(fail=True)

    _tick(world, failing)
    working = FakeSender()
    _tick(world, working)

    assert [m.to for m in working.sent] == ["temizlik@kampus.edu.tr"]


def test_a_provider_outage_stops_the_round_instead_of_waiting_on_every_email(
    client: TestClient, world: World
) -> None:
    # Saglayici kapaliyken her e-posta zaman asimini bekletirse izleme turu dakikalarca takilir
    _assign_to_staff(client, world)
    [first] = world.session.query(Notification).all()
    world.session.add(
        Notification(
            user_id=first.user_id,
            case_id=first.case_id,
            event_type="SLA_WARNING",
            case_title=first.case_title,
            message="İşin çözüm süresi dolmak üzere; öncelik verin.",
            created_at=world.clock.now(),
        )
    )
    world.session.flush()
    failing = FakeSender(fail=True)

    _tick(world, failing)

    assert failing.attempts == 1
