import json
from pathlib import Path
from typing import Never

import pytest
from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Engine,
    Integer,
    MetaData,
    String,
    Table,
    create_engine,
    select,
)
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from conjug_api.migration.__main__ import main
from conjug_api.migration.importer import LegacyImporter
from conjug_api.migration.legacy import LegacyAnalyzer, LegacySchemaError, LegacySnapshot
from conjug_api.models import metadata as target_metadata
from conjug_api.modules.identity.models import Account

VALID_PASSWORD_HASH = "e1b6d6bbe12737a07e3c5229c536586d7def125ad2f147839929b90c731ae5d5"


def create_legacy_schema(engine: Engine) -> dict[str, Table]:
    metadata = MetaData()
    users = Table(
        "user",
        metadata,
        Column("id", Integer),
        Column("email", String(100)),
        Column("first_name", String(100)),
        Column("last_name", String(100)),
        Column("username", String(150)),
        Column("institution", String(100)),
        Column("date_creation", String(100)),
        Column("logo", String(100)),
        Column("password", String(100)),
        Column("day_streak", Integer),
    )
    leaderboards = Table(
        "leaderboard",
        metadata,
        Column("id", Integer),
        Column("user_id", Integer),
        Column("level", String(100)),
        Column("xp", Integer),
        Column("xp_week", Integer),
        Column("xp_month", Integer),
        Column("rank", Integer),
    )
    verifications = Table(
        "auth_v",
        metadata,
        Column("id", Integer),
        Column("user_id", Integer),
        Column("verif", Boolean),
        Column("token", String(24)),
        Column("token_created_at", DateTime),
    )
    metadata.create_all(engine)
    return {
        "user": users,
        "leaderboard": leaderboards,
        "auth_v": verifications,
    }


def account_values(
    legacy_user_id: int,
    *,
    email: str = "learner@example.com",
    pseudonym: str = "learner",
    password_hash: str = VALID_PASSWORD_HASH,
    day_streak: object = 0,
) -> dict[str, object]:
    return {
        "id": legacy_user_id,
        "email": email,
        "first_name": "Ada",
        "last_name": "Lovelace",
        "username": pseudonym,
        "institution": None,
        "date_creation": "01/01/2020",
        "logo": "default.png",
        "password": password_hash,
        "day_streak": day_streak,
    }


def leaderboard_values(
    row_id: int,
    legacy_user_id: int,
    *,
    lifetime_xp: object = 10,
) -> dict[str, object]:
    return {
        "id": row_id,
        "user_id": legacy_user_id,
        "level": "Débutant",
        "xp": lifetime_xp,
        "xp_week": 0,
        "xp_month": 0,
        "rank": 0,
    }


def verification_values(row_id: int, legacy_user_id: int) -> dict[str, object]:
    return {
        "id": row_id,
        "user_id": legacy_user_id,
        "verif": True,
        "token": "ignored",
        "token_created_at": None,
    }


def test_valid_legacy_source_is_ready() -> None:
    engine = create_engine("sqlite+pysqlite:///:memory:")
    tables = create_legacy_schema(engine)
    with engine.begin() as connection:
        connection.execute(tables["user"].insert(), account_values(1))
        connection.execute(tables["leaderboard"].insert(), leaderboard_values(1, 1))
        connection.execute(tables["auth_v"].insert(), verification_values(1, 1))

    report = LegacyAnalyzer(engine).analyze()

    assert report.ready is True
    assert report.as_dict() == {
        "schema_version": 1,
        "ready": True,
        "counts": {"accounts": 1, "leaderboards": 1, "verifications": 1},
        "issues": [],
    }
    engine.dispose()


def test_analyzer_reports_every_blocking_data_shape_without_personal_data() -> None:
    engine = create_engine("sqlite+pysqlite:///:memory:")
    tables = create_legacy_schema(engine)
    with engine.begin() as connection:
        connection.execute(
            tables["user"].insert(),
            [
                account_values(1, email="First@example.com", pseudonym="Office"),
                account_values(
                    2,
                    email="first@example.com",
                    pseudonym="O\ufb03ce",
                    password_hash="invalid",
                    day_streak=-1,
                ),
                account_values(3, email="invalid", pseudonym="   "),
            ],
        )
        connection.execute(
            tables["leaderboard"].insert(),
            [
                leaderboard_values(1, 1),
                leaderboard_values(2, 1),
                leaderboard_values(3, 2, lifetime_xp=-1),
                leaderboard_values(4, 4),
            ],
        )
        connection.execute(
            tables["auth_v"].insert(),
            [
                verification_values(1, 1),
                verification_values(2, 1),
                verification_values(3, 4),
            ],
        )

    report = LegacyAnalyzer(engine).analyze()
    report_json = json.dumps(report.as_dict())
    issues = {(issue.code, issue.legacy_user_ids) for issue in report.issues}

    assert report.ready is False
    assert issues == {
        ("duplicate_email_key", (1, 2)),
        ("duplicate_leaderboard", (1,)),
        ("duplicate_pseudonym_key", (1, 2)),
        ("duplicate_verification", (1,)),
        ("invalid_email", (3,)),
        ("invalid_password_hash", (2,)),
        ("invalid_pseudonym", (3,)),
        ("missing_leaderboard", (3,)),
        ("negative_day_streak", (2,)),
        ("negative_lifetime_xp", (2,)),
        ("orphan_leaderboard", (4,)),
        ("orphan_verification", (4,)),
    }
    assert "First@example.com" not in report_json
    assert "Office" not in report_json
    assert VALID_PASSWORD_HASH not in report_json
    engine.dispose()


def test_empty_source_is_blocking() -> None:
    engine = create_engine("sqlite+pysqlite:///:memory:")
    create_legacy_schema(engine)

    report = LegacyAnalyzer(engine).analyze()

    assert [(issue.code, issue.legacy_user_ids) for issue in report.issues] == [
        ("empty_source", ())
    ]
    engine.dispose()


def test_invalid_numeric_and_profile_values_are_blocking() -> None:
    engine = create_engine("sqlite+pysqlite:///:memory:")
    tables = create_legacy_schema(engine)
    account = account_values(1, day_streak="invalid")
    account["first_name"] = None
    with engine.begin() as connection:
        connection.execute(tables["user"].insert(), account)
        connection.execute(
            tables["leaderboard"].insert(),
            leaderboard_values(1, 1, lifetime_xp="invalid"),
        )

    report = LegacyAnalyzer(engine).analyze()

    assert {issue.code for issue in report.issues} == {
        "invalid_day_streak",
        "invalid_first_name",
        "invalid_lifetime_xp",
    }
    engine.dispose()


def test_missing_legacy_schema_is_rejected() -> None:
    engine = create_engine("sqlite+pysqlite:///:memory:")

    with pytest.raises(LegacySchemaError, match="Missing legacy tables"):
        LegacyAnalyzer(engine).analyze()

    engine.dispose()


def test_missing_legacy_column_is_rejected() -> None:
    engine = create_engine("sqlite+pysqlite:///:memory:")
    create_legacy_schema(engine)
    with engine.begin() as connection:
        connection.exec_driver_sql("ALTER TABLE user DROP COLUMN email")

    with pytest.raises(LegacySchemaError, match=r"user\.email"):
        LegacyAnalyzer(engine).analyze()

    engine.dispose()


def test_cli_requires_source_url(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.delenv("CONJUG_LEGACY_DATABASE_URL", raising=False)

    exit_code = main([])
    output = json.loads(capsys.readouterr().out)

    assert exit_code == 2
    assert output["issues"] == [{"code": "missing_source_url", "legacy_user_ids": []}]


def test_cli_emits_deterministic_json_report(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    database_path = tmp_path / "legacy.db"
    database_url = f"sqlite+pysqlite:///{database_path}"
    engine = create_engine(database_url)
    tables = create_legacy_schema(engine)
    with engine.begin() as connection:
        connection.execute(tables["user"].insert(), account_values(1))
        connection.execute(tables["leaderboard"].insert(), leaderboard_values(1, 1))
    engine.dispose()
    monkeypatch.setenv("CONJUG_LEGACY_DATABASE_URL", database_url)

    exit_code = main([])
    output = capsys.readouterr().out

    assert exit_code == 0
    assert output == (
        '{"counts":{"accounts":1,"leaderboards":1,"verifications":0},'
        '"issues":[],"ready":true,"schema_version":1}\n'
    )


def test_cli_suppresses_schema_error_details(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    database_url = f"sqlite+pysqlite:///{tmp_path / 'invalid.db'}"
    monkeypatch.setenv("CONJUG_LEGACY_DATABASE_URL", database_url)

    exit_code = main([])
    output = json.loads(capsys.readouterr().out)

    assert exit_code == 2
    assert output["issues"] == [{"code": "invalid_source_schema", "legacy_user_ids": []}]


def test_cli_suppresses_connection_error_details(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setenv("CONJUG_LEGACY_DATABASE_URL", "invalid-database-url")

    exit_code = main([])
    output = json.loads(capsys.readouterr().out)

    assert exit_code == 2
    assert output["issues"] == [{"code": "source_unavailable", "legacy_user_ids": []}]


def test_cli_write_is_idempotent(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    source_url = f"sqlite+pysqlite:///{tmp_path / 'source.db'}"
    target_url = f"sqlite+pysqlite:///{tmp_path / 'target.db'}"
    source_engine = create_engine(source_url)
    tables = create_legacy_schema(source_engine)
    with source_engine.begin() as connection:
        connection.execute(tables["user"].insert(), account_values(42))
        connection.execute(
            tables["leaderboard"].insert(),
            leaderboard_values(1, 42, lifetime_xp=1234),
        )
    source_engine.dispose()
    target_engine = create_engine(target_url)
    target_metadata.create_all(target_engine)
    target_engine.dispose()
    monkeypatch.setenv("CONJUG_LEGACY_DATABASE_URL", source_url)
    monkeypatch.setenv("CONJUG_DATABASE_URL", target_url)

    first_exit_code = main(["--write"])
    first_output = json.loads(capsys.readouterr().out)
    second_exit_code = main(["--write"])
    second_output = json.loads(capsys.readouterr().out)

    assert first_exit_code == 0
    assert first_output["write"] == {
        "created_accounts": 1,
        "existing_accounts": 0,
    }
    assert second_exit_code == 0
    assert second_output["write"] == {
        "created_accounts": 0,
        "existing_accounts": 1,
    }
    target_engine = create_engine(target_url)
    with Session(target_engine) as session:
        account = session.scalar(select(Account))
        assert account is not None
        assert account.id.version == 7
    target_engine.dispose()


def test_cli_suppresses_target_write_error_details(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    source_url = f"sqlite+pysqlite:///{tmp_path / 'source.db'}"
    target_url = f"sqlite+pysqlite:///{tmp_path / 'target.db'}"
    source_engine = create_engine(source_url)
    tables = create_legacy_schema(source_engine)
    with source_engine.begin() as connection:
        connection.execute(tables["user"].insert(), account_values(42))
        connection.execute(tables["leaderboard"].insert(), leaderboard_values(1, 42))
    source_engine.dispose()
    monkeypatch.setenv("CONJUG_LEGACY_DATABASE_URL", source_url)
    monkeypatch.setenv("CONJUG_DATABASE_URL", target_url)

    def fail_import(
        importer: LegacyImporter,
        snapshot: LegacySnapshot,
    ) -> Never:
        raise IntegrityError("private statement", {}, ValueError("private value"))

    monkeypatch.setattr(LegacyImporter, "import_snapshot", fail_import)

    exit_code = main(["--write"])
    output = json.loads(capsys.readouterr().out)

    assert exit_code == 2
    assert output["issues"] == [{"code": "target_write_failed", "legacy_user_ids": []}]
