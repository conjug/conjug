from unittest.mock import Mock

import pytest
from redis import Redis

from conjug_api.infrastructure.probes import ValkeyProbe


def test_valkey_probe_uses_ping(monkeypatch: pytest.MonkeyPatch) -> None:
    client = Mock(spec=Redis)
    client.ping.return_value = True
    monkeypatch.setattr(Redis, "from_url", Mock(return_value=client))

    probe = ValkeyProbe("redis://example")

    assert probe.check() is True
    client.ping.assert_called_once_with()
