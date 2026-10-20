"""Rol x endpoint matrisi: docs/WORKFLOW.md bolum 4 ve docs/API.md yetki tablolari.

Yalniz rol kontrolunun kayit aramasindan once calistigi endpoint'ler. Yasak roller 403 FORBIDDEN
alir; izinli roller 401 ya da 403 disinda bir sonuc almalidir (200, 422 gibi).
"""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models.enums import UserRole
from tests.integration.factories import DEFAULT_PASSWORD, make_user

REPORTER = UserRole.REPORTER
STAFF = UserRole.STAFF
MANAGER = UserRole.MANAGER
ADMIN = UserRole.ADMIN
ALL_ROLES = (REPORTER, STAFF, MANAGER, ADMIN)

API = "/api/v1"

ADMIN_ONLY = [
    ("GET", f"{API}/admin/users"),
    ("POST", f"{API}/admin/users"),
    ("PATCH", f"{API}/admin/users/1"),
    ("GET", f"{API}/admin/departments"),
    ("POST", f"{API}/admin/departments"),
    ("PATCH", f"{API}/admin/departments/1"),
    ("GET", f"{API}/admin/locations"),
    ("POST", f"{API}/admin/locations"),
    ("PATCH", f"{API}/admin/locations/1"),
    ("GET", f"{API}/admin/audit-logs"),
    ("GET", f"{API}/admin/case-types"),
    ("POST", f"{API}/admin/case-types"),
    ("PATCH", f"{API}/admin/case-types/1"),
    ("GET", f"{API}/admin/sla-rules"),
    ("POST", f"{API}/admin/sla-rules"),
    ("PATCH", f"{API}/admin/sla-rules/1"),
    ("GET", f"{API}/admin/agent-policies"),
    ("PATCH", f"{API}/admin/agent-policies/1"),
]

MANAGER_OR_ADMIN = [
    ("GET", f"{API}/analytics/kpis"),
    ("GET", f"{API}/analytics/trend"),
    ("GET", f"{API}/analytics/categories"),
    ("GET", f"{API}/analytics/locations"),
    ("GET", f"{API}/analytics/resolution-times"),
    ("GET", f"{API}/analytics/sla"),
    ("GET", f"{API}/analytics/aging"),
    ("GET", f"{API}/analytics/departments"),
    ("GET", f"{API}/analytics/recurring"),
    ("GET", f"{API}/analytics/process"),
    ("POST", f"{API}/analytics/summary"),
    ("GET", f"{API}/agents/metrics"),
    ("GET", f"{API}/case-types"),
    ("GET", f"{API}/departments"),
]

# (method, path, roles that are allowed)
RULES = (
    [(m, p, {ADMIN}) for m, p in ADMIN_ONLY]
    + [(m, p, {MANAGER, ADMIN}) for m, p in MANAGER_OR_ADMIN]
    + [("GET", f"{API}/manager/review-queue", {MANAGER})]
)

FORBIDDEN = [(m, p, r) for m, p, ok in RULES for r in ALL_ROLES if r not in ok]
ALLOWED = [(m, p, r) for m, p, ok in RULES for r in ALL_ROLES if r in ok]


def _ids(cases: list[tuple[str, str, UserRole]]) -> list[str]:
    return [f"{m} {p} {r.value}" for m, p, r in cases]


def _headers(client: TestClient, db_session: Session, role: UserRole) -> dict[str, str]:
    email = f"{role.value.lower()}@example.edu.tr"
    make_user(db_session, email=email, role=role)
    response = client.post(f"{API}/auth/login", json={"email": email, "password": DEFAULT_PASSWORD})
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


@pytest.mark.parametrize(("method", "path", "role"), FORBIDDEN, ids=_ids(FORBIDDEN))
def test_forbidden_roles_get_403(
    client: TestClient, db_session: Session, method: str, path: str, role: UserRole
) -> None:
    headers = _headers(client, db_session, role)

    response = client.request(method, path, json={}, headers=headers)

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "FORBIDDEN"


@pytest.mark.parametrize(("method", "path", "role"), ALLOWED, ids=_ids(ALLOWED))
def test_allowed_roles_pass_the_role_check(
    client: TestClient, db_session: Session, method: str, path: str, role: UserRole
) -> None:
    headers = _headers(client, db_session, role)

    response = client.request(method, path, json={}, headers=headers)

    assert response.status_code not in (401, 403)
