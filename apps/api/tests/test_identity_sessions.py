import json
from collections.abc import Iterator
from uuid import UUID, uuid7

import pytest

from conjug_api.modules.identity.sessions import (
    SESSION_CREATION_ATTEMPTS,
    SESSION_KEY_PREFIX,
    SessionCreationError,
    SessionStore,
)


class MemorySessionBackend:
    def __init__(self) -> None:
        self.records: dict[str, bytes | str] = {}
        self.ttls: dict[str, int] = {}
        self.reads = 0
        self.deletes = 0

    def create(self, key: str, value: str, ttl_seconds: int) -> bool:
        if key in self.records:
            return False
        self.records[key] = value
        self.ttls[key] = ttl_seconds
        return True

    def read(self, key: str) -> bytes | str | None:
        self.reads += 1
        return self.records.get(key)

    def delete(self, key: str) -> None:
        self.deletes += 1
        self.records.pop(key, None)
        self.ttls.pop(key, None)


def token_factory(values: list[str]) -> Iterator[str]:
    yield from values


def test_session_round_trip_stores_only_a_verifier_hash() -> None:
    backend = MemorySessionBackend()
    account_id = uuid7()
    store = SessionStore(backend, ttl_seconds=3600)

    created = store.create(account_id)

    session_id, verifier = created.token.split(".")
    key = f"{SESSION_KEY_PREFIX}{session_id}"
    stored_value = backend.records[key]
    assert isinstance(stored_value, str)
    payload = json.loads(stored_value)
    assert created.ttl_seconds == 3600
    assert backend.ttls[key] == 3600
    assert payload["account_id"] == str(account_id)
    assert payload["verifier_hash"] != verifier
    assert verifier not in stored_value
    assert payload["csrf_hash"] != created.csrf_token
    assert created.csrf_token not in stored_value
    assert store.resolve(created.token) == account_id
    assert store.resolve_for_write(created.token, created.csrf_token) == account_id


def test_session_resolution_accepts_byte_responses() -> None:
    backend = MemorySessionBackend()
    account_id = uuid7()
    store = SessionStore(backend, ttl_seconds=3600)
    created = store.create(account_id)
    key = next(iter(backend.records))
    stored_value = backend.records[key]
    assert isinstance(stored_value, str)
    backend.records[key] = stored_value.encode()

    assert store.resolve(created.token) == account_id


def test_wrong_or_malformed_tokens_are_rejected() -> None:
    backend = MemorySessionBackend()
    account_id = uuid7()
    store = SessionStore(backend, ttl_seconds=3600)
    created = store.create(account_id)
    session_id, verifier = created.token.split(".")
    replacement = "A" if verifier[-1] != "A" else "B"

    assert store.resolve(f"{session_id}.{verifier[:-1]}{replacement}") is None
    reads_after_wrong_verifier = backend.reads
    assert store.resolve("malformed") is None
    assert store.resolve(f"{session_id}.{verifier}.extra") is None
    assert backend.reads == reads_after_wrong_verifier


@pytest.mark.parametrize(
    "stored_value",
    [
        "not-json",
        "[]",
        '{"account_id":"invalid","verifier_hash":"invalid"}',
        '{"account_id":"00000000-0000-0000-0000-000000000000"}',
        (
            '{"account_id":"00000000-0000-0000-0000-000000000000",'
            '"csrf_hash":"invalid","verifier_hash":"invalid"}'
        ),
    ],
)
def test_invalid_stored_sessions_are_rejected(stored_value: str) -> None:
    backend = MemorySessionBackend()
    store = SessionStore(backend, ttl_seconds=3600)
    created = store.create(uuid7())
    key = next(iter(backend.records))
    backend.records[key] = stored_value

    assert store.resolve(created.token) is None


def test_revoke_requires_the_verifier_and_is_idempotent() -> None:
    backend = MemorySessionBackend()
    store = SessionStore(backend, ttl_seconds=3600)
    created = store.create(uuid7())
    session_id, verifier = created.token.split(".")
    replacement = "A" if verifier[-1] != "A" else "B"

    store.revoke("malformed")
    store.revoke(f"{session_id}.{verifier[:-1]}{replacement}")
    assert store.resolve(created.token) is not None
    store.revoke(created.token)
    store.revoke(created.token)

    assert backend.deletes == 1
    assert store.resolve(created.token) is None


def test_write_resolution_requires_the_session_csrf_token() -> None:
    backend = MemorySessionBackend()
    store = SessionStore(backend, ttl_seconds=3600)
    created = store.create(uuid7())

    assert store.resolve_for_write(created.token, "A" * 43) is None
    assert store.resolve_for_write(created.token, "malformed") is None
    assert store.resolve_for_write("malformed", created.csrf_token) is None
    assert store.resolve_for_write(created.token, created.csrf_token) is not None


def test_session_creation_retries_identifier_collisions() -> None:
    backend = MemorySessionBackend()
    session_id = "A" * 24
    first_verifier = "B" * 43
    second_verifier = "C" * 43
    values = token_factory(
        [
            session_id,
            first_verifier,
            "C" * 43,
            session_id,
            second_verifier,
            "D" * 43,
            "E" * 24,
            "F" * 43,
            "G" * 43,
        ]
    )
    store = SessionStore(
        backend,
        ttl_seconds=3600,
        token_factory=lambda _: next(values),
    )

    first = store.create(UUID(int=1))
    second = store.create(UUID(int=2))

    assert first.token == f"{session_id}.{first_verifier}"
    assert second.token == f"{'E' * 24}.{'F' * 43}"


def test_session_creation_stops_after_repeated_collisions() -> None:
    backend = MemorySessionBackend()
    session_id = "A" * 24
    verifier = "B" * 43
    backend.records[f"{SESSION_KEY_PREFIX}{session_id}"] = "occupied"
    values = token_factory([session_id, verifier, "C" * 43] * SESSION_CREATION_ATTEMPTS)
    store = SessionStore(
        backend,
        ttl_seconds=3600,
        token_factory=lambda _: next(values),
    )

    with pytest.raises(SessionCreationError):
        store.create(uuid7())


def test_session_configuration_rejects_invalid_values() -> None:
    backend = MemorySessionBackend()

    with pytest.raises(ValueError, match="TTL"):
        SessionStore(backend, ttl_seconds=0)

    invalid_values = token_factory(["short", "also-short", "still-short"])
    store = SessionStore(
        backend,
        ttl_seconds=3600,
        token_factory=lambda _: next(invalid_values),
    )
    with pytest.raises(
        ValueError,
        match="Token factory",
    ):
        store.create(uuid7())
