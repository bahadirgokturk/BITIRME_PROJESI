"""Girdi guvenligi: SQL injection (GUV-01), fazladan alan (GUV-11), metin olarak saklama (GUV-09).

Arama parametresi olan uclar OpenAPI semasindan bulunur; yeni bir arama ucu eklenince bu test
onu otomatik kapsar. Testler tek bir ADMIN kullanicisiyla calisir.
"""

import pytest
from fastapi.testclient import TestClient
from httpx import Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.main import create_app
from app.models.case import Case
from app.models.department import Department
from app.models.enums import UserRole
from app.models.user import User
from tests.integration.factories import DEFAULT_PASSWORD, make_user

API = "/api/v1"
ADMIN_EMAIL = "admin@example.edu.tr"
SEARCH_PARAMS = ("q", "search", "query")
SQLI_PAYLOADS = ["' OR 1=1 --", "'; DROP TABLE users; --", '" OR ""="', "1; SELECT pg_sleep(5)"]
SQLI_IDS = ["or-1-1", "drop-table", "quote-or-empty", "sleep"]
ERROR_MARKERS = ("psycopg", "sqlalchemy", "syntax error", "traceback")
XSS_PAYLOADS = ["<script>alert(1)</script>", "<img src=x onerror=alert(1)>"]
FOREIGN_ORGANIZATION_ID = 999999
FORGED_ID = 424242


def _search_endpoints() -> list[tuple[str, str]]:
    """OpenAPI'de arama parametresi (q, search, query) olan GET uclari: (yol, parametre adi)."""
    schema = create_app(get_settings()).openapi()
    found: list[tuple[str, str]] = []
    for path, operations in schema["paths"].items():
        operation = operations.get("get")
        if operation is None or "{" in path:
            continue
        names = [p["name"] for p in operation.get("parameters", []) if p["in"] == "query"]
        found.extend((path, name) for name in SEARCH_PARAMS if name in names)
    return sorted(found)


SEARCH_ENDPOINTS = _search_endpoints()


def _admin_headers(client: TestClient, db_session: Session) -> dict[str, str]:
    make_user(db_session, email=ADMIN_EMAIL, role=UserRole.ADMIN)
    response = client.post(
        f"{API}/auth/login", json={"email": ADMIN_EMAIL, "password": DEFAULT_PASSWORD}
    )
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def _admin(db_session: Session) -> User:
    return db_session.execute(select(User).where(User.email == ADMIN_EMAIL)).scalar_one()


def _total(response: Response) -> int | None:
    body = response.json()
    if isinstance(body, dict) and isinstance(body.get("total"), int):
        return int(body["total"])
    return None


def test_search_endpoints_were_found() -> None:
    # Sema degisip liste bosalirsa asagidaki parametreli testler sessizce 0 teste duser
    assert SEARCH_ENDPOINTS


@pytest.mark.parametrize("payload", SQLI_PAYLOADS, ids=SQLI_IDS)
@pytest.mark.parametrize(("path", "param"), SEARCH_ENDPOINTS)
def test_search_text_is_data_not_sql(
    client: TestClient, db_session: Session, path: str, param: str, payload: str
) -> None:
    headers = _admin_headers(client, db_session)
    client.post(
        f"{API}/admin/departments", json={"code": "SEED_DEPT", "name": "Seed"}, headers=headers
    )
    baseline = client.get(path, params={param: "zz-no-such-text-zz"}, headers=headers)

    attack = client.get(path, params={param: payload}, headers=headers)

    assert attack.status_code < 500
    assert not any(marker in attack.text.lower() for marker in ERROR_MARKERS)
    if baseline.status_code == 200 and attack.status_code == 200:
        baseline_total, attack_total = _total(baseline), _total(attack)
        if baseline_total is not None and attack_total is not None:
            assert attack_total <= baseline_total


def test_extra_fields_on_a_new_department_are_ignored_or_rejected(
    client: TestClient, db_session: Session
) -> None:
    headers = _admin_headers(client, db_session)
    admin = _admin(db_session)
    body = {
        "code": "MASS_TEST",
        "name": "Mass test",
        "id": FORGED_ID,
        "organization_id": FOREIGN_ORGANIZATION_ID,
    }

    response = client.post(f"{API}/admin/departments", json=body, headers=headers)

    assert response.status_code in (201, 422)
    if response.status_code == 201:
        assert response.json()["id"] != FORGED_ID
        department = db_session.get(Department, response.json()["id"])
        assert department is not None
        assert department.organization_id == admin.organization_id


def test_extra_fields_on_a_user_update_are_ignored_or_rejected(
    client: TestClient, db_session: Session
) -> None:
    headers = _admin_headers(client, db_session)
    admin = _admin(db_session)
    before = (admin.id, admin.organization_id, admin.email)
    body = {"organization_id": FOREIGN_ORGANIZATION_ID, "email": "attacker@example.edu.tr"}

    response = client.patch(f"{API}/admin/users/{admin.id}", json=body, headers=headers)

    assert response.status_code in (200, 422)
    db_session.refresh(admin)
    assert (admin.id, admin.organization_id, admin.email) == before


def test_extra_fields_on_a_new_case_cannot_set_status_or_organization(
    client: TestClient, db_session: Session
) -> None:
    headers = _admin_headers(client, db_session)
    admin = _admin(db_session)
    location = client.post(
        f"{API}/admin/locations",
        json={"kind": "CAMPUS", "code": "KMP", "name": "Kampus"},
        headers=headers,
    )
    assert location.status_code == 201
    body = {
        "description": "Koridordaki lamba yanmiyor, lutfen bakin",
        "location_id": location.json()["id"],
        "status": "CLOSED",
        "organization_id": FOREIGN_ORGANIZATION_ID,
    }

    response = client.post(f"{API}/cases", json=body, headers=headers)

    assert response.status_code in (201, 422)
    if response.status_code == 201:
        assert response.json().get("status") != "CLOSED"
        case = db_session.get(Case, response.json()["id"])
        assert case is not None
        assert case.organization_id == admin.organization_id


@pytest.mark.parametrize("payload", XSS_PAYLOADS)
def test_markup_in_text_fields_is_returned_as_json_data(
    client: TestClient, db_session: Session, payload: str
) -> None:
    headers = _admin_headers(client, db_session)

    created = client.post(
        f"{API}/admin/departments", json={"code": "XSS_TEST", "name": payload}, headers=headers
    )
    listing = client.get(f"{API}/admin/departments", headers=headers)

    assert created.status_code == 201
    assert created.headers["content-type"].startswith("application/json")
    assert listing.headers["content-type"].startswith("application/json")
