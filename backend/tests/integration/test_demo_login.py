"""Afisteki QR'in actigi sifresiz demo girisi (docs/DEMO.md "QR ile demo"): her ziyaretciye kendi
gecici ogrenci hesabi acilir. Ayar kapaliyken uc gorunmez; kotuye kullanim sinirlidir."""

from datetime import timedelta

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import get_app_settings
from app.api.v1.auth import REFRESH_COOKIE_NAME
from app.core.config import Settings
from app.models import Notification, Organization, User
from app.repositories import notification_repository
from app.services import demo_visitor
from tests.integration.conftest import FrozenClock
from tests.integration.factories import make_location, make_organization

DEMO = "/api/v1/auth/demo"
CASES = "/api/v1/cases"
Headers = dict[str, str]


@pytest.fixture
def organization(db_session: Session) -> Organization:
    return make_organization(db_session)


@pytest.fixture
def demo_client(client: TestClient, organization: Organization) -> TestClient:
    app = client.app
    assert isinstance(app, FastAPI)
    settings: Settings = app.state.settings
    enabled = settings.model_copy(update={"demo_login_enabled": True})
    app.dependency_overrides[get_app_settings] = lambda: enabled
    return client


def _enter(client: TestClient) -> Headers:
    response = client.post(DEMO)
    assert response.status_code == 200
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def _report(client: TestClient, headers: Headers, location_id: int, number: int = 0) -> int:
    body = {"description": f"Tuvalette sabun bitmiş {number}", "location_id": location_id}
    return client.post(CASES, json=body, headers=headers).status_code


def test_demo_login_is_hidden_unless_enabled(
    client: TestClient, db_session: Session, organization: Organization
) -> None:
    assert client.post(DEMO).status_code == 404
    assert db_session.scalar(select(func.count()).select_from(User)) == 0


def test_visitor_enters_as_a_general_visitor_without_a_password(demo_client: TestClient) -> None:
    headers = _enter(demo_client)

    me = demo_client.get("/api/v1/auth/me", headers=headers).json()
    assert (me["role"], me["reporter_kind"]) == ("REPORTER", "VISITOR")
    assert me["full_name"] == "Demo Ziyaretçi 1"
    assert me["must_change_password"] is False
    assert REFRESH_COOKIE_NAME in demo_client.cookies


def test_visitors_do_not_see_each_others_reports(
    demo_client: TestClient, db_session: Session, organization: Organization
) -> None:
    location = make_location(db_session, organization)
    first, second = _enter(demo_client), _enter(demo_client)

    assert _report(demo_client, first, location.id) == 201

    assert demo_client.get(CASES, headers=first).json()["total"] == 1
    assert demo_client.get(CASES, headers=second).json()["total"] == 0


def test_daily_visitor_limit_stops_account_flooding(
    demo_client: TestClient, clock: FrozenClock, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(demo_visitor, "DEMO_MAX_VISITORS_PER_DAY", 2)
    _enter(demo_client)
    _enter(demo_client)

    blocked = demo_client.post(DEMO)

    assert blocked.status_code == 429
    assert blocked.json()["error"]["code"] == "DEMO_LIMIT"
    clock.advance(timedelta(days=1))
    _enter(demo_client)


def test_one_visitor_cannot_flood_reports(
    demo_client: TestClient,
    db_session: Session,
    organization: Organization,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(demo_visitor, "DEMO_MAX_CASES_PER_VISITOR", 2)
    location = make_location(db_session, organization)
    headers = _enter(demo_client)

    statuses = [_report(demo_client, headers, location.id, number) for number in range(3)]

    assert statuses == [201, 201, 429]


def test_demo_visitors_never_get_email(
    demo_client: TestClient, db_session: Session, organization: Organization, clock: FrozenClock
) -> None:
    # Adresleri uydurmadir: gonderim geri doner ve gonderici itibarini dusurur
    location = make_location(db_session, organization)
    headers = _enter(demo_client)
    assert _report(demo_client, headers, location.id) == 201
    visitor = db_session.scalars(select(User)).one()
    case_id = demo_client.get(CASES, headers=headers).json()["items"][0]["id"]
    db_session.add(
        Notification(
            user_id=visitor.id,
            case_id=case_id,
            event_type="CASE_CLOSED",
            case_title="Sabun",
            message="Bildiriminiz çözüldü",
            created_at=clock.now(),
        )
    )
    db_session.flush()

    pending = notification_repository.pending_email(
        db_session, clock.now() - timedelta(hours=1), 10
    )

    assert pending == []
