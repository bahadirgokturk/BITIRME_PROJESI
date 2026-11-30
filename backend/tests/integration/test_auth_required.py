"""Kimlik dogrulama: token isteyen her endpoint token'siz ya da bozuk token'la 401 doner.

Endpoint listesi OpenAPI semasindan uretilir; yeni bir korumali endpoint eklenince bu test
onu otomatik kapsar (docs/WORKFLOW.md bolum 4, GUV-06).
"""

import re

import pytest
from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.main import create_app

HTTP_METHODS = {"get", "post", "put", "patch", "delete"}
PATH_PARAM = re.compile(r"\{[^}]+\}")

BAD_HEADERS = {
    "no-token": {},
    "garbage-token": {"Authorization": "Bearer not-a-real-token"},
}


def _protected_endpoints() -> list[tuple[str, str]]:
    """OpenAPI'de guvenlik semasi olan (token isteyen) endpoint'ler: (method, path)."""
    schema = create_app(get_settings()).openapi()
    endpoints: list[tuple[str, str]] = []
    for path, operations in schema["paths"].items():
        for method, operation in operations.items():
            if method in HTTP_METHODS and operation.get("security"):
                endpoints.append((method.upper(), PATH_PARAM.sub("1", path)))
    return sorted(endpoints)


PROTECTED = _protected_endpoints()


def test_the_protected_endpoint_list_is_not_empty() -> None:
    # Sema degisip liste bosalirsa asagidaki parametreli testler sessizce 0 teste duser
    assert len(PROTECTED) >= 50


@pytest.mark.parametrize("headers", list(BAD_HEADERS.values()), ids=list(BAD_HEADERS))
@pytest.mark.parametrize(("method", "path"), PROTECTED)
def test_protected_endpoints_require_a_valid_token(
    client: TestClient, method: str, path: str, headers: dict[str, str]
) -> None:
    response = client.request(method, path, json={}, headers=headers)

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "UNAUTHORIZED"
