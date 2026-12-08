from redis import Redis
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine


class DatabaseProbe:
    def __init__(self, database_url: str) -> None:
        self._engine: Engine = create_engine(database_url, pool_pre_ping=True)

    def check(self) -> bool:
        with self._engine.connect() as connection:
            connection.execute(text("SELECT 1"))
        return True


class ValkeyProbe:
    def __init__(self, valkey_url: str) -> None:
        self._client: Redis = Redis.from_url(valkey_url)

    def check(self) -> bool:
        return bool(self._client.ping())
