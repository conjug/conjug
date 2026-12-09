from sqlalchemy import Engine, create_engine, func, select
from sqlalchemy.orm import Session

from conjug_api.migration.importer import LegacyImporter
from conjug_api.migration.legacy import (
    AnalysisCounts,
    AnalysisReport,
    LegacyAccountRecord,
    LegacySnapshot,
    MigrationIssue,
)
from conjug_api.models import metadata
from conjug_api.modules.gamification.models import PlayerScore
from conjug_api.modules.identity.models import Account, LegacyAccount

PASSWORD_HASH = "e1b6d6bbe12737a07e3c5229c536586d7def125ad2f147839929b90c731ae5d5"


def account_record(
    legacy_user_id: int,
    *,
    email_key: str | None = None,
    pseudonym_key: str | None = None,
) -> LegacyAccountRecord:
    resolved_email_key = email_key or f"learner-{legacy_user_id}@example.com"
    resolved_pseudonym_key = pseudonym_key or f"learner-{legacy_user_id}"
    return LegacyAccountRecord(
        legacy_user_id=legacy_user_id,
        email=resolved_email_key,
        email_key=resolved_email_key,
        pseudonym=resolved_pseudonym_key,
        pseudonym_key=resolved_pseudonym_key,
        email_verified=True,
        password_hash=PASSWORD_HASH,
        first_name="Ada",
        last_name="Lovelace",
        institution=None,
        creation_date_raw="01/01/2020",
        avatar_reference="default.png",
        day_streak=3,
        lifetime_xp=1234,
    )


def snapshot(*records: LegacyAccountRecord) -> LegacySnapshot:
    return LegacySnapshot(
        report=AnalysisReport(
            counts=AnalysisCounts(
                accounts=len(records),
                leaderboards=len(records),
                verifications=len(records),
            ),
            issues=(),
        ),
        accounts=records,
    )


def target_engine() -> Engine:
    engine = create_engine("sqlite+pysqlite:///:memory:")
    with engine.connect() as connection:
        connection.exec_driver_sql("PRAGMA foreign_keys = ON")
    metadata.create_all(engine)
    return engine


def test_import_creates_complete_account_and_is_idempotent() -> None:
    engine = target_engine()
    migration = snapshot(account_record(42))
    importer = LegacyImporter(engine)

    first_result = importer.import_snapshot(migration)

    assert first_result.ready is True
    assert first_result.as_dict(migration.report)["write"] == {
        "created_accounts": 1,
        "existing_accounts": 0,
    }
    with Session(engine) as session:
        account = session.scalar(select(Account))
        legacy = session.scalar(select(LegacyAccount))
        score = session.scalar(select(PlayerScore))
        assert account is not None
        assert legacy is not None
        assert score is not None
        assert account.id.version == 7
        assert account.email_verified is True
        assert legacy.account_id == account.id
        assert legacy.legacy_user_id == 42
        assert legacy.legacy_password_hash == PASSWORD_HASH
        assert score.account_id == account.id
        assert score.lifetime_xp == 1234

    second_result = importer.import_snapshot(migration)

    assert second_result.ready is True
    assert second_result.counts.created_accounts == 0
    assert second_result.counts.existing_accounts == 1
    with Session(engine) as session:
        assert session.scalar(select(func.count()).select_from(Account)) == 1
    engine.dispose()


def test_import_accepts_a_legacy_hash_cleared_after_credential_upgrade() -> None:
    engine = target_engine()
    migration = snapshot(account_record(42))
    importer = LegacyImporter(engine)
    importer.import_snapshot(migration)
    with Session(engine) as session, session.begin():
        legacy = session.scalar(select(LegacyAccount))
        assert legacy is not None
        legacy.legacy_password_hash = None

    result = importer.import_snapshot(migration)

    assert result.ready is True
    assert result.counts.existing_accounts == 1
    engine.dispose()


def test_target_key_conflicts_prevent_every_insert() -> None:
    engine = target_engine()
    conflict = account_record(1)
    with Session(engine) as session, session.begin():
        session.add(
            Account(
                email=conflict.email,
                email_key=conflict.email_key,
                pseudonym=conflict.pseudonym,
                pseudonym_key=conflict.pseudonym_key,
            )
        )

    result = LegacyImporter(engine).import_snapshot(snapshot(conflict, account_record(2)))

    assert result.ready is False
    assert {issue.code for issue in result.issues} == {
        "target_email_conflict",
        "target_pseudonym_conflict",
    }
    with Session(engine) as session:
        assert session.scalar(select(func.count()).select_from(Account)) == 1
        assert session.scalar(select(func.count()).select_from(LegacyAccount)) == 0
    engine.dispose()


def test_target_divergence_is_reported_without_overwriting_data() -> None:
    engine = target_engine()
    migration = snapshot(account_record(42))
    importer = LegacyImporter(engine)
    importer.import_snapshot(migration)
    with Session(engine) as session, session.begin():
        account = session.scalar(select(Account))
        legacy = session.scalar(select(LegacyAccount))
        score = session.scalar(select(PlayerScore))
        assert account is not None
        assert legacy is not None
        assert score is not None
        account.email = "changed@example.com"
        legacy.first_name = "Changed"
        score.lifetime_xp = 9999

    result = importer.import_snapshot(migration)

    assert {issue.code for issue in result.issues} == {
        "target_account_mismatch",
        "target_legacy_mismatch",
        "target_score_mismatch",
    }
    with Session(engine) as session:
        assert session.scalar(select(Account.email)) == "changed@example.com"
        assert session.scalar(select(PlayerScore.lifetime_xp)) == 9999
    engine.dispose()


def test_missing_score_and_orphan_mapping_are_blocking() -> None:
    engine = target_engine()
    importer = LegacyImporter(engine)
    importer.import_snapshot(snapshot(account_record(1), account_record(2)))
    with Session(engine) as session, session.begin():
        score = session.scalar(
            select(PlayerScore)
            .join(
                LegacyAccount,
                LegacyAccount.account_id == PlayerScore.account_id,
            )
            .where(LegacyAccount.legacy_user_id == 1)
        )
        assert score is not None
        session.delete(score)

    result = importer.import_snapshot(snapshot(account_record(1)))

    assert {issue.code for issue in result.issues} == {
        "target_orphan_mapping",
        "target_score_missing",
    }
    assert result.counts.existing_accounts == 1
    engine.dispose()


def test_source_issues_prevent_target_access() -> None:
    engine = target_engine()
    migration = LegacySnapshot(
        report=AnalysisReport(
            counts=AnalysisCounts(accounts=0, leaderboards=0, verifications=0),
            issues=(MigrationIssue("empty_source"),),
        ),
        accounts=(),
    )

    result = LegacyImporter(engine).import_snapshot(migration)

    assert result.ready is False
    assert result.issues == migration.report.issues
    engine.dispose()
