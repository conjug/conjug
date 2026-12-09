from dataclasses import asdict, dataclass
from uuid import uuid7

from sqlalchemy import Engine, select
from sqlalchemy.orm import Session, sessionmaker

from conjug_api.migration.legacy import (
    AnalysisReport,
    LegacyAccountRecord,
    LegacySnapshot,
    MigrationIssue,
)
from conjug_api.modules.gamification.models import PlayerScore
from conjug_api.modules.identity.models import Account, LegacyAccount


@dataclass(frozen=True, slots=True)
class ImportCounts:
    created_accounts: int
    existing_accounts: int


@dataclass(frozen=True, slots=True)
class ImportResult:
    counts: ImportCounts
    issues: tuple[MigrationIssue, ...] = ()

    @property
    def ready(self) -> bool:
        return not self.issues

    def as_dict(self, analysis: AnalysisReport) -> dict[str, object]:
        report = analysis.as_dict()
        report["ready"] = self.ready
        report["issues"] = [asdict(issue) for issue in self.issues]
        report["write"] = asdict(self.counts)
        return report


class LegacyImporter:
    def __init__(self, engine: Engine) -> None:
        self._sessions: sessionmaker[Session] = sessionmaker(
            bind=engine,
            expire_on_commit=False,
        )

    def import_snapshot(self, snapshot: LegacySnapshot) -> ImportResult:
        if not snapshot.report.ready:
            return ImportResult(
                counts=ImportCounts(created_accounts=0, existing_accounts=0),
                issues=snapshot.report.issues,
            )

        with self._sessions.begin() as session:
            accounts = list(session.scalars(select(Account).with_for_update()))
            legacy_accounts = list(session.scalars(select(LegacyAccount).with_for_update()))
            scores = list(session.scalars(select(PlayerScore).with_for_update()))
            issues = _target_issues(
                snapshot.accounts,
                accounts,
                legacy_accounts,
                scores,
            )
            existing_ids = {legacy.legacy_user_id for legacy in legacy_accounts}
            if issues:
                source_ids = {record.legacy_user_id for record in snapshot.accounts}
                return ImportResult(
                    counts=ImportCounts(
                        created_accounts=0,
                        existing_accounts=len(existing_ids & source_ids),
                    ),
                    issues=issues,
                )

            new_records = [
                record for record in snapshot.accounts if record.legacy_user_id not in existing_ids
            ]
            _add_accounts(session, new_records)

        return ImportResult(
            counts=ImportCounts(
                created_accounts=len(new_records),
                existing_accounts=len(snapshot.accounts) - len(new_records),
            )
        )


def _target_issues(
    records: tuple[LegacyAccountRecord, ...],
    accounts: list[Account],
    legacy_accounts: list[LegacyAccount],
    scores: list[PlayerScore],
) -> tuple[MigrationIssue, ...]:
    issues: list[MigrationIssue] = []
    accounts_by_id = {account.id: account for account in accounts}
    accounts_by_email = {account.email_key: account for account in accounts}
    accounts_by_pseudonym = {account.pseudonym_key: account for account in accounts}
    legacy_by_id = {legacy.legacy_user_id: legacy for legacy in legacy_accounts}
    scores_by_account_id = {score.account_id: score for score in scores}
    source_ids = {record.legacy_user_id for record in records}

    for legacy_user_id in sorted(legacy_by_id.keys() - source_ids):
        issues.append(MigrationIssue("target_orphan_mapping", (legacy_user_id,)))

    for record in records:
        legacy = legacy_by_id.get(record.legacy_user_id)
        if legacy is None:
            if record.email_key in accounts_by_email:
                issues.append(MigrationIssue("target_email_conflict", (record.legacy_user_id,)))
            if record.pseudonym_key in accounts_by_pseudonym:
                issues.append(
                    MigrationIssue(
                        "target_pseudonym_conflict",
                        (record.legacy_user_id,),
                    )
                )
            continue

        account = accounts_by_id.get(legacy.account_id)
        if account is None:
            issues.append(MigrationIssue("target_account_missing", (record.legacy_user_id,)))
            continue
        if not _account_matches(account, record):
            issues.append(MigrationIssue("target_account_mismatch", (record.legacy_user_id,)))
        if not _legacy_account_matches(legacy, record):
            issues.append(MigrationIssue("target_legacy_mismatch", (record.legacy_user_id,)))

        score = scores_by_account_id.get(account.id)
        if score is None:
            issues.append(MigrationIssue("target_score_missing", (record.legacy_user_id,)))
        elif score.lifetime_xp != record.lifetime_xp:
            issues.append(MigrationIssue("target_score_mismatch", (record.legacy_user_id,)))

    return tuple(sorted(issues, key=lambda issue: (issue.code, issue.legacy_user_ids)))


def _account_matches(account: Account, record: LegacyAccountRecord) -> bool:
    return (
        account.email == record.email
        and account.email_key == record.email_key
        and account.pseudonym == record.pseudonym
        and account.pseudonym_key == record.pseudonym_key
        and account.email_verified == record.email_verified
    )


def _legacy_account_matches(
    legacy: LegacyAccount,
    record: LegacyAccountRecord,
) -> bool:
    return (
        legacy.legacy_password_hash in (None, record.password_hash)
        and legacy.first_name == record.first_name
        and legacy.last_name == record.last_name
        and legacy.institution == record.institution
        and legacy.creation_date_raw == record.creation_date_raw
        and legacy.avatar_reference == record.avatar_reference
        and legacy.day_streak == record.day_streak
    )


def _add_accounts(session: Session, records: list[LegacyAccountRecord]) -> None:
    account_ids = [(record, uuid7()) for record in records]
    session.add_all(
        [
            Account(
                id=account_id,
                email=record.email,
                email_key=record.email_key,
                pseudonym=record.pseudonym,
                pseudonym_key=record.pseudonym_key,
                email_verified=record.email_verified,
            )
            for record, account_id in account_ids
        ]
    )
    session.flush()
    session.add_all(
        [
            LegacyAccount(
                account_id=account_id,
                legacy_user_id=record.legacy_user_id,
                legacy_password_hash=record.password_hash,
                first_name=record.first_name,
                last_name=record.last_name,
                institution=record.institution,
                creation_date_raw=record.creation_date_raw,
                avatar_reference=record.avatar_reference,
                day_streak=record.day_streak,
            )
            for record, account_id in account_ids
        ]
        + [
            PlayerScore(
                account_id=account_id,
                lifetime_xp=record.lifetime_xp,
            )
            for record, account_id in account_ids
        ]
    )
    session.flush()
