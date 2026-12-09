from pathlib import Path

import pytest
from sqlalchemy import select

from conjug_api.infrastructure.database import Database
from conjug_api.models import metadata
from conjug_api.modules.identity.authentication import (
    AuthenticationService,
    LoginThrottledError,
)
from conjug_api.modules.identity.credentials import PasswordManager
from conjug_api.modules.identity.models import Account, LegacyAccount, PasswordCredential
from conjug_api.modules.identity.sessions import SessionStore
from conjug_api.modules.identity.throttling import LoginThrottle

LEGACY_PASSWORD_HASH = "e1b6d6bbe12737a07e3c5229c536586d7def125ad2f147839929b90c731ae5d5"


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


def build_service(
    tmp_path: Path,
    *,
    attempt_limit: int = 10,
) -> tuple[AuthenticationService, Database, SessionStore, MemorySessionBackend]:
    database = Database(f"sqlite+pysqlite:///{tmp_path / 'authentication.db'}")
    metadata.create_all(database.engine)
    session_backend = MemorySessionBackend()
    sessions = SessionStore(session_backend, ttl_seconds=3600)
    throttle = LoginThrottle(
        MemoryLoginThrottleBackend(),
        attempt_limit=attempt_limit,
        window_seconds=900,
    )
    service = AuthenticationService(
        database,
        sessions,
        throttle,
        legacy_password_secret="production-secret",
    )
    return service, database, sessions, session_backend


def add_modern_account(
    database: Database,
    *,
    active: bool = True,
) -> Account:
    account = Account(
        email="learner@example.com",
        email_key="learner@example.com",
        pseudonym="Learner",
        pseudonym_key="learner",
        is_active=active,
        password_credential=PasswordCredential(
            password_hash=PasswordManager().hash("correct horse")
        ),
    )
    with database.transaction() as database_session:
        database_session.add(account)
    return account


def add_legacy_account(database: Database) -> Account:
    account = Account(
        email="legacy@example.com",
        email_key="legacy@example.com",
        pseudonym="Legacy",
        pseudonym_key="legacy",
        legacy=LegacyAccount(
            legacy_user_id=42,
            legacy_password_hash=LEGACY_PASSWORD_HASH,
            first_name="Ada",
            last_name="Lovelace",
            institution=None,
            creation_date_raw="01/01/2020",
            avatar_reference="default.png",
            day_streak=3,
        ),
    )
    with database.transaction() as database_session:
        database_session.add(account)
    return account


def test_modern_login_creates_a_resolvable_session(tmp_path: Path) -> None:
    service, database, sessions, _ = build_service(tmp_path)
    account = add_modern_account(database)

    result = service.login("Learner@Example.com", "correct horse")

    assert result is not None
    assert result.account.id == account.id
    assert result.account.email == "learner@example.com"
    assert result.account.pseudonym == "Learner"
    assert sessions.resolve(result.session.token) == account.id
    assert service.authenticate(result.session.token) == result.account
    assert service.authenticate("malformed") is None
    database.dispose()


def test_legacy_login_upgrades_the_persisted_credential(tmp_path: Path) -> None:
    service, database, _, _ = build_service(tmp_path)
    account = add_legacy_account(database)

    result = service.login("legacy@example.com", "correct horse")

    assert result is not None
    with database.session() as database_session:
        persisted = database_session.scalar(select(Account).where(Account.id == account.id))
        assert persisted is not None
        assert persisted.password_credential is not None
        assert persisted.password_credential.password_hash.startswith("$argon2id$")
        assert persisted.legacy is not None
        assert persisted.legacy.legacy_password_hash is None
    database.dispose()


@pytest.mark.parametrize(
    ("email", "password", "active"),
    [
        ("learner@example.com", "wrong", True),
        ("missing@example.com", "correct horse", True),
        ("not-an-email", "correct horse", True),
        ("learner@example.com", "correct horse", False),
    ],
)
def test_rejected_logins_do_not_create_sessions(
    tmp_path: Path,
    email: str,
    password: str,
    active: bool,
) -> None:
    service, database, _, session_backend = build_service(tmp_path)
    add_modern_account(database, active=active)

    assert service.login(email, password) is None
    assert not session_backend.records
    database.dispose()


def test_login_throttle_blocks_repeated_attempts(tmp_path: Path) -> None:
    service, database, _, _ = build_service(tmp_path, attempt_limit=1)
    add_modern_account(database)
    assert service.login("learner@example.com", "wrong") is None

    with pytest.raises(LoginThrottledError) as error:
        service.login("learner@example.com", "correct horse")

    assert error.value.retry_after_seconds == 900
    database.dispose()


def test_authenticate_rejects_inactive_accounts_and_revokes_the_session(
    tmp_path: Path,
) -> None:
    service, database, sessions, _ = build_service(tmp_path)
    account = add_modern_account(database)
    login = service.login("learner@example.com", "correct horse")
    assert login is not None
    with database.transaction() as database_session:
        persisted = database_session.get(Account, account.id)
        assert persisted is not None
        persisted.is_active = False

    assert service.authenticate(login.session.token) is None
    assert sessions.resolve(login.session.token) is None
    database.dispose()


def test_logout_requires_the_session_csrf_token(tmp_path: Path) -> None:
    service, database, sessions, _ = build_service(tmp_path)
    add_modern_account(database)
    login = service.login("learner@example.com", "correct horse")
    assert login is not None

    assert service.logout(login.session.token, "A" * 43) is False
    assert sessions.resolve(login.session.token) is not None
    assert service.logout(login.session.token, login.session.csrf_token) is True
    assert sessions.resolve(login.session.token) is None
    database.dispose()
