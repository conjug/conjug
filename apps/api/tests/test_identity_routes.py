from pathlib import Path
from typing import Any, Literal
from uuid import UUID

import pytest
from apiflask import APIFlask
from flask.testing import FlaskClient
from pydantic import SecretStr
from werkzeug.test import TestResponse

from conjug_api import create_app
from conjug_api.config import Settings
from conjug_api.infrastructure.database import Database
from conjug_api.models import metadata
from conjug_api.modules.identity.credentials import PasswordManager
from conjug_api.modules.identity.models import Account, PasswordCredential
from conjug_api.modules.identity.sessions import SessionStore
from conjug_api.modules.identity.throttling import LoginThrottle
from conjug_api.modules.system.service import ReadinessService


class MemorySessionBackend:
    def __init__(self) -> None:
        self.records: dict[str, str] = {}

    def create(self, key: str, value: str, ttl_seconds: int) -> bool:
        if key in self.records:
            return False
        self.records[key] = value
        return True

    def read(self, key: str) -> bytes | str | None:
        return self.records.get(key)

    def delete(self, key: str) -> None:
        self.records.pop(key, None)


class MemoryLoginThrottleBackend:
    def __init__(self) -> None:
        self.attempts: dict[str, int] = {}

    def increment(self, key: str, window_seconds: int) -> tuple[int, int]:
        self.attempts[key] = self.attempts.get(key, 0) + 1
        return self.attempts[key], window_seconds

    def delete(self, key: str) -> None:
        self.attempts.pop(key, None)


def build_app(
    tmp_path: Path,
    *,
    environment: Literal["test", "production"] = "test",
    attempt_limit: int = 10,
) -> tuple[APIFlask, Database]:
    database_url = f"sqlite+pysqlite:///{tmp_path / f'{environment}.db'}"
    settings = Settings(
        environment=environment,
        database_url=database_url,
        valkey_url="redis://unused/0",
        session_ttl_seconds=3600,
        login_attempt_limit=attempt_limit,
        login_attempt_window_seconds=900,
        legacy_password_secret=SecretStr("production-secret"),
    )
    database = Database(database_url)
    metadata.create_all(database.engine)
    sessions = SessionStore(MemorySessionBackend(), ttl_seconds=3600)
    throttle = LoginThrottle(
        MemoryLoginThrottleBackend(),
        attempt_limit=attempt_limit,
        window_seconds=900,
    )
    app = create_app(
        settings,
        database=database,
        readiness=ReadinessService({}),
        session_store=sessions,
        login_throttle=throttle,
    )
    return app, database


def add_account(database: Database, *, active: bool = True) -> None:
    with database.transaction() as database_session:
        database_session.add(
            Account(
                email="learner@example.com",
                email_key="learner@example.com",
                pseudonym="Learner",
                pseudonym_key="learner",
                email_verified=True,
                is_active=active,
                password_credential=PasswordCredential(
                    password_hash=PasswordManager().hash("correct horse")
                ),
            )
        )


def login(client: FlaskClient) -> TestResponse:
    return client.post(
        "/identity/session",
        json={"email": "learner@example.com", "password": "correct horse"},
    )


def json_object(response: TestResponse) -> dict[str, Any]:
    payload = response.get_json()
    assert isinstance(payload, dict)
    return payload


def test_login_session_lookup_and_logout_round_trip(tmp_path: Path) -> None:
    app, database = build_app(tmp_path)
    add_account(database)
    client = app.test_client()

    login_response = login(client)

    assert login_response.status_code == 201
    account_response = dict(json_object(login_response)["account"])
    assert UUID(account_response.pop("id")).version == 7
    assert account_response == {
        "email": "learner@example.com",
        "email_verified": True,
        "pseudonym": "Learner",
    }
    assert login_response.headers["Cache-Control"] == "no-store"
    session_cookie = client.get_cookie("id")
    csrf_cookie = client.get_cookie("csrf")
    assert session_cookie is not None
    assert csrf_cookie is not None
    cookies = login_response.headers.getlist("Set-Cookie")
    session_header = next(value for value in cookies if value.startswith("id="))
    csrf_header = next(value for value in cookies if value.startswith("csrf="))
    assert "HttpOnly" in session_header
    assert "HttpOnly" not in csrf_header
    assert "SameSite=Lax" in session_header
    assert "Max-Age=3600" in session_header
    assert "Secure" not in session_header

    current_response = client.get("/identity/session")
    assert current_response.status_code == 200
    assert json_object(current_response)["account"]["email"] == "learner@example.com"
    assert current_response.headers["Cache-Control"] == "no-store"

    rejected_logout = client.delete(
        "/identity/session",
        headers={"X-CSRF-Token": "A" * 43},
    )
    assert rejected_logout.status_code == 403
    assert client.get("/identity/session").status_code == 200

    logout_response = client.delete(
        "/identity/session",
        headers={"X-CSRF-Token": csrf_cookie.value},
    )
    assert logout_response.status_code == 204
    assert logout_response.headers["Cache-Control"] == "no-store"
    assert client.get_cookie("id") is None
    assert client.get_cookie("csrf") is None
    assert client.get("/identity/session").status_code == 401
    database.dispose()


@pytest.mark.parametrize(
    ("email", "password", "active"),
    [
        ("learner@example.com", "wrong", True),
        ("missing@example.com", "correct horse", True),
        ("learner@example.com", "correct horse", False),
    ],
)
def test_login_returns_the_same_error_for_rejected_credentials(
    tmp_path: Path,
    email: str,
    password: str,
    active: bool,
) -> None:
    app, database = build_app(tmp_path)
    add_account(database, active=active)

    response = app.test_client().post(
        "/identity/session",
        json={"email": email, "password": password},
    )

    assert response.status_code == 401
    assert json_object(response)["message"] == "Invalid email or password."
    assert response.headers["Cache-Control"] == "no-store"
    database.dispose()


def test_login_throttle_returns_retry_after(tmp_path: Path) -> None:
    app, database = build_app(tmp_path, attempt_limit=1)
    add_account(database)
    client = app.test_client()
    credentials = {"email": "learner@example.com", "password": "wrong"}
    assert client.post("/identity/session", json=credentials).status_code == 401

    response = client.post("/identity/session", json=credentials)

    assert response.status_code == 429
    assert response.headers["Retry-After"] == "900"
    database.dispose()


def test_logout_requires_a_csrf_header(tmp_path: Path) -> None:
    app, database = build_app(tmp_path)
    add_account(database)
    client = app.test_client()
    assert login(client).status_code == 201

    response = client.delete("/identity/session")

    assert response.status_code == 403
    database.dispose()


def test_production_cookies_use_host_prefixes_and_secure_transport(tmp_path: Path) -> None:
    app, database = build_app(tmp_path, environment="production")
    add_account(database)

    response = login(app.test_client())

    assert response.status_code == 201
    cookies = response.headers.getlist("Set-Cookie")
    session_header = next(value for value in cookies if value.startswith("__Host-id="))
    csrf_header = next(value for value in cookies if value.startswith("__Host-csrf="))
    assert "Secure" in session_header
    assert "HttpOnly" in session_header
    assert "Secure" in csrf_header
    database.dispose()


def test_openapi_describes_identity_session_endpoints(tmp_path: Path) -> None:
    app, database = build_app(tmp_path)

    spec = app.spec
    assert isinstance(spec, dict)
    paths = spec["paths"]

    assert isinstance(paths, dict)
    assert set(paths["/identity/session"]) == {"post", "get", "delete"}
    database.dispose()
