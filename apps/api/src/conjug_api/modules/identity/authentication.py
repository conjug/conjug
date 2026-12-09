from dataclasses import dataclass
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import selectinload

from conjug_api.infrastructure.database import Database
from conjug_api.modules.identity.credentials import CredentialService
from conjug_api.modules.identity.models import Account
from conjug_api.modules.identity.normalization import normalize_email
from conjug_api.modules.identity.sessions import CreatedSession, SessionStore
from conjug_api.modules.identity.throttling import (
    LoginThrottle,
    login_throttle_identifier,
)


@dataclass(frozen=True, slots=True)
class AuthenticatedAccount:
    id: UUID
    email: str
    pseudonym: str
    email_verified: bool


@dataclass(frozen=True, slots=True)
class LoginResult:
    account: AuthenticatedAccount
    session: CreatedSession


class LoginThrottledError(RuntimeError):
    def __init__(self, retry_after_seconds: int) -> None:
        super().__init__()
        self.retry_after_seconds = retry_after_seconds


class AuthenticationService:
    def __init__(
        self,
        database: Database,
        sessions: SessionStore,
        throttle: LoginThrottle,
        *,
        legacy_password_secret: str,
        credentials: CredentialService | None = None,
    ) -> None:
        self._database = database
        self._sessions = sessions
        self._throttle = throttle
        self._legacy_password_secret = legacy_password_secret
        self._credentials = credentials or CredentialService()

    def login(self, email: str, password: str) -> LoginResult | None:
        try:
            email_key = normalize_email(email).key
        except ValueError:
            email_key = None
        throttle_identifier = email_key or login_throttle_identifier(email)
        attempt = self._throttle.begin(throttle_identifier)
        if not attempt.allowed:
            raise LoginThrottledError(attempt.retry_after_seconds)

        if email_key is None:
            self._credentials.consume_verification_time(password)
            return None

        with self._database.transaction() as database_session:
            account = database_session.scalar(
                select(Account)
                .options(
                    selectinload(Account.legacy),
                    selectinload(Account.password_credential),
                )
                .where(Account.email_key == email_key)
                .with_for_update()
            )
            if account is None or not account.is_active:
                self._credentials.consume_verification_time(password)
                return None
            verification = self._credentials.verify_and_upgrade(
                account,
                password,
                self._legacy_password_secret,
            )
            if not verification.verified:
                return None
            authenticated_account = _authenticated_account(account)

        self._throttle.reset(throttle_identifier)
        created_session = self._sessions.create(authenticated_account.id)
        return LoginResult(account=authenticated_account, session=created_session)

    def authenticate(self, token: str) -> AuthenticatedAccount | None:
        account_id = self._sessions.resolve(token)
        if account_id is None:
            return None
        with self._database.session() as database_session:
            account = database_session.get(Account, account_id)
            if account is None or not account.is_active:
                self._sessions.revoke(token)
                return None
            return _authenticated_account(account)

    def logout(self, token: str, csrf_token: str) -> bool:
        if self._sessions.resolve_for_write(token, csrf_token) is None:
            return False
        self._sessions.revoke(token)
        return True


def _authenticated_account(account: Account) -> AuthenticatedAccount:
    return AuthenticatedAccount(
        id=account.id,
        email=account.email,
        pseudonym=account.pseudonym,
        email_verified=account.email_verified,
    )
