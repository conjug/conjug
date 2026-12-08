from redis import Redis


class ValkeyProbe:
    def __init__(self, valkey_url: str) -> None:
        self._client: Redis = Redis.from_url(valkey_url)

    def check(self) -> bool:
        return bool(self._client.ping())
