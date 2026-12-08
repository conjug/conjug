from types import TracebackType
from typing import cast
from unittest.mock import Mock

import pytest
from redis import Redis
from sqlalchemy.engine import Connection, Engine

from conjug_api.infrastructure import probes
from conjug_api.infrastructure.probes import DatabaseProbe, ValkeyProbe


class ConnectionContext:
    def __init__(self, connection: Connection) -> None:
        self._connection = connection

    def __enter__(self) -> Connection:
        return self._connection

    def __exit__(
        self,
        exception_type: type[BaseException] | None,
        exception: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        return None


def test_database_probe_executes_a_query(monkeypatch: pytest.MonkeyPatch) -> None:
    connection = Mock(spec=Connection)
    engine = Mock(spec=Engine)
    engine.connect.return_value = ConnectionContext(cast(Connection, connection))
    monkeypatch.setattr(probes, "create_engine", Mock(return_value=engine))

    probe = DatabaseProbe("postgresql+psycopg://example")

    assert probe.check() is True
    connection.execute.assert_called_once()


def test_valkey_probe_uses_ping(monkeypatch: pytest.MonkeyPatch) -> None:
    client = Mock(spec=Redis)
    client.ping.return_value = True
    monkeypatch.setattr(Redis, "from_url", Mock(return_value=client))

    probe = ValkeyProbe("redis://example")

    assert probe.check() is True
    client.ping.assert_called_once_with()
