import pytest
from sqlalchemy import text

from conjug_api.infrastructure.database import Database


def test_transaction_commits_changes() -> None:
    database = Database("sqlite+pysqlite:///:memory:")

    with database.transaction() as session:
        session.execute(text("CREATE TABLE records (value TEXT NOT NULL)"))
        session.execute(text("INSERT INTO records (value) VALUES ('committed')"))

    with database.session() as session:
        value = session.scalar(text("SELECT value FROM records"))

    assert value == "committed"
    assert database.check() is True
    database.dispose()


def test_transaction_rolls_back_on_failure() -> None:
    database = Database("sqlite+pysqlite:///:memory:")
    with database.transaction() as session:
        session.execute(text("CREATE TABLE records (value TEXT NOT NULL)"))

    with pytest.raises(RuntimeError), database.transaction() as session:
        session.execute(text("INSERT INTO records (value) VALUES ('rolled back')"))
        raise RuntimeError

    with database.session() as session:
        count = session.scalar(text("SELECT count(*) FROM records"))

    assert count == 0
    database.dispose()
