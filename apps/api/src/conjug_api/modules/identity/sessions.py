import json
from collections.abc import Callable
from dataclasses import dataclass
from hashlib import sha256
from hmac import compare_digest
from re import fullmatch
from secrets import token_urlsafe
from typing import Protocol
from uuid import UUID

from redis import Redis
from redis.exceptions import RedisError

SESSION_ID_BYTES = 18
SESSION_VERIFIER_BYTES = 32
SESSION_ID_LENGTH = 24
SESSION_VERIFIER_LENGTH = 43
SESSION_CREATION_ATTEMPTS = 3
SESSION_KEY_PREFIX = "identity:session:"


class SessionCreationError(RuntimeError):
    pass


class SessionBackendError(RuntimeError):
    pass


class SessionBackend(Protocol):
    def create(self, key: str, value: str, ttl_seconds: int) -> bool: ...

    def read(self, key: str) -> bytes | str | None: ...

    def delete(self, key: str) -> None: ...


class ValkeySessionBackend:
    def __init__(self, url: str) -> None:
        self._client: Redis = Redis.from_url(url)

    def create(self, key: str, value: str, ttl_seconds: int) -> bool:
        try:
            return bool(self._client.set(key, value, ex=ttl_seconds, nx=True))
        except RedisError as error:
            raise SessionBackendError from error

    def read(self, key: str) -> bytes | str | None:
        try:
            value = self._client.get(key)
        except RedisError as error:
            raise SessionBackendError from error
        return value if isinstance(value, (bytes, str)) else None

    def delete(self, key: str) -> None:
        try:
            self._client.delete(key)
        except RedisError as error:
            raise SessionBackendError from error


@dataclass(frozen=True, repr=False, slots=True)
class CreatedSession:
    token: str
    csrf_token: str
    ttl_seconds: int


class SessionStore:
    def __init__(
        self,
        backend: SessionBackend,
        *,
        ttl_seconds: int,
        token_factory: Callable[[int], str] = token_urlsafe,
    ) -> None:
        if ttl_seconds <= 0:
            raise ValueError("Session TTL must be positive.")
        self._backend = backend
        self._ttl_seconds = ttl_seconds
        self._token_factory = token_factory

    @classmethod
    def from_url(cls, url: str, *, ttl_seconds: int) -> SessionStore:
        return cls(ValkeySessionBackend(url), ttl_seconds=ttl_seconds)

    def create(self, account_id: UUID) -> CreatedSession:
        for _ in range(SESSION_CREATION_ATTEMPTS):
            session_id = self._token_factory(SESSION_ID_BYTES)
            verifier = self._token_factory(SESSION_VERIFIER_BYTES)
            csrf_token = self._token_factory(SESSION_VERIFIER_BYTES)
            token = f"{session_id}.{verifier}"
            if not _valid_token_parts(session_id, verifier) or not _valid_verifier(csrf_token):
                raise ValueError("Token factory returned an invalid session token.")
            if self._backend.create(
                _session_key(session_id),
                _serialize_session(account_id, verifier, csrf_token),
                self._ttl_seconds,
            ):
                return CreatedSession(
                    token=token,
                    csrf_token=csrf_token,
                    ttl_seconds=self._ttl_seconds,
                )
        raise SessionCreationError("Could not allocate a unique session identifier.")

    def resolve(self, token: str) -> UUID | None:
        token_parts = _parse_token(token)
        if token_parts is None:
            return None
        return self._resolve_parts(*token_parts)

    def revoke(self, token: str) -> None:
        token_parts = _parse_token(token)
        if token_parts is None:
            return
        session_id, verifier = token_parts
        if self._resolve_parts(session_id, verifier) is not None:
            self._backend.delete(_session_key(session_id))

    def resolve_for_write(self, token: str, csrf_token: str) -> UUID | None:
        token_parts = _parse_token(token)
        if token_parts is None or not _valid_verifier(csrf_token):
            return None
        session_id, verifier = token_parts
        stored_session = self._read_verified_session(session_id, verifier)
        if stored_session is None:
            return None
        account_id, csrf_hash = stored_session
        supplied_csrf_hash = sha256(csrf_token.encode()).hexdigest()
        return account_id if compare_digest(csrf_hash, supplied_csrf_hash) else None

    def _resolve_parts(self, session_id: str, verifier: str) -> UUID | None:
        stored_session = self._read_verified_session(session_id, verifier)
        return stored_session[0] if stored_session is not None else None

    def _read_verified_session(
        self,
        session_id: str,
        verifier: str,
    ) -> tuple[UUID, str] | None:
        stored_session = _deserialize_session(self._backend.read(_session_key(session_id)))
        if stored_session is None:
            return None
        account_id, verifier_hash, csrf_hash = stored_session
        supplied_hash = sha256(verifier.encode()).hexdigest()
        return (account_id, csrf_hash) if compare_digest(verifier_hash, supplied_hash) else None


def _parse_token(token: str) -> tuple[str, str] | None:
    session_id, separator, verifier = token.partition(".")
    if separator and _valid_token_parts(session_id, verifier):
        return session_id, verifier
    return None


def _valid_token_parts(session_id: str, verifier: str) -> bool:
    return bool(
        fullmatch(rf"[A-Za-z0-9_-]{{{SESSION_ID_LENGTH}}}", session_id)
        and _valid_verifier(verifier)
    )


def _valid_verifier(value: str) -> bool:
    return fullmatch(rf"[A-Za-z0-9_-]{{{SESSION_VERIFIER_LENGTH}}}", value) is not None


def _session_key(session_id: str) -> str:
    return f"{SESSION_KEY_PREFIX}{session_id}"


def _serialize_session(account_id: UUID, verifier: str, csrf_token: str) -> str:
    return json.dumps(
        {
            "account_id": str(account_id),
            "csrf_hash": sha256(csrf_token.encode()).hexdigest(),
            "verifier_hash": sha256(verifier.encode()).hexdigest(),
        },
        sort_keys=True,
        separators=(",", ":"),
    )


def _deserialize_session(value: bytes | str | None) -> tuple[UUID, str, str] | None:
    if value is None:
        return None
    try:
        payload = json.loads(value)
        if not isinstance(payload, dict) or set(payload) != {
            "account_id",
            "csrf_hash",
            "verifier_hash",
        }:
            return None
        account_id = UUID(payload["account_id"])
        csrf_hash = payload["csrf_hash"]
        verifier_hash = payload["verifier_hash"]
    except TypeError, ValueError, json.JSONDecodeError:
        return None
    if not _valid_hash(verifier_hash) or not _valid_hash(csrf_hash):
        return None
    return account_id, verifier_hash, csrf_hash


def _valid_hash(value: object) -> bool:
    return isinstance(value, str) and fullmatch(r"[0-9a-f]{64}", value) is not None
