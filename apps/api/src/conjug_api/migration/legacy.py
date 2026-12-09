from collections import defaultdict
from dataclasses import asdict, dataclass
from re import fullmatch
from typing import cast

from sqlalchemy import Engine, MetaData, Table, inspect, select
from sqlalchemy.engine import RowMapping

from conjug_api.modules.identity.normalization import normalize_email, normalize_pseudonym

REQUIRED_COLUMNS = {
    "user": {
        "id",
        "email",
        "first_name",
        "last_name",
        "username",
        "institution",
        "date_creation",
        "logo",
        "password",
        "day_streak",
    },
    "leaderboard": {
        "id",
        "user_id",
        "level",
        "xp",
        "xp_week",
        "xp_month",
        "rank",
    },
    "auth_v": {
        "id",
        "user_id",
        "verif",
        "token",
        "token_created_at",
    },
}


@dataclass(frozen=True, slots=True)
class MigrationIssue:
    code: str
    legacy_user_ids: tuple[int, ...] = ()


@dataclass(frozen=True, slots=True)
class AnalysisCounts:
    accounts: int
    leaderboards: int
    verifications: int


@dataclass(frozen=True, slots=True)
class AnalysisReport:
    counts: AnalysisCounts
    issues: tuple[MigrationIssue, ...]
    schema_version: int = 1

    @property
    def ready(self) -> bool:
        return not self.issues

    def as_dict(self) -> dict[str, object]:
        return {
            "schema_version": self.schema_version,
            "ready": self.ready,
            "counts": asdict(self.counts),
            "issues": [asdict(issue) for issue in self.issues],
        }


@dataclass(frozen=True, repr=False, slots=True)
class LegacyAccountRecord:
    legacy_user_id: int
    email: str
    email_key: str
    pseudonym: str
    pseudonym_key: str
    email_verified: bool
    password_hash: str
    first_name: str
    last_name: str
    institution: str | None
    creation_date_raw: str
    avatar_reference: str
    day_streak: int
    lifetime_xp: int


@dataclass(frozen=True, slots=True)
class LegacySnapshot:
    report: AnalysisReport
    accounts: tuple[LegacyAccountRecord, ...]


class LegacySchemaError(RuntimeError):
    pass


class LegacyAnalyzer:
    def __init__(self, engine: Engine) -> None:
        self._engine = engine

    def analyze(self) -> AnalysisReport:
        return self.snapshot().report

    def snapshot(self) -> LegacySnapshot:
        tables = _reflect_tables(self._engine)
        with self._engine.connect() as connection:
            users = list(connection.execute(select(tables["user"])).mappings())
            leaderboards = list(
                connection.execute(
                    select(
                        tables["leaderboard"].c.user_id,
                        tables["leaderboard"].c.xp,
                    )
                ).mappings()
            )
            verifications = list(
                connection.execute(
                    select(
                        tables["auth_v"].c.user_id,
                        tables["auth_v"].c.verif,
                    )
                ).mappings()
            )

        issues = _analyze_rows(users, leaderboards, verifications)
        report = AnalysisReport(
            counts=AnalysisCounts(
                accounts=len(users),
                leaderboards=len(leaderboards),
                verifications=len(verifications),
            ),
            issues=tuple(sorted(issues, key=_issue_sort_key)),
        )
        accounts: tuple[LegacyAccountRecord, ...] = ()
        if report.ready:
            accounts = _build_records(users, leaderboards, verifications)
        return LegacySnapshot(report=report, accounts=accounts)


def _reflect_tables(engine: Engine) -> dict[str, Table]:
    inspector = inspect(engine)
    available_tables = set(inspector.get_table_names())
    missing_tables = sorted(REQUIRED_COLUMNS.keys() - available_tables)
    if missing_tables:
        raise LegacySchemaError(f"Missing legacy tables: {', '.join(missing_tables)}")

    missing_columns: list[str] = []
    for table_name, required_columns in REQUIRED_COLUMNS.items():
        available_columns = {column["name"] for column in inspector.get_columns(table_name)}
        for column_name in sorted(required_columns - available_columns):
            missing_columns.append(f"{table_name}.{column_name}")
    if missing_columns:
        raise LegacySchemaError(f"Missing legacy columns: {', '.join(missing_columns)}")

    metadata = MetaData()
    return {
        table_name: Table(table_name, metadata, autoload_with=engine)
        for table_name in REQUIRED_COLUMNS
    }


def _analyze_rows(
    users: list[RowMapping],
    leaderboards: list[RowMapping],
    verifications: list[RowMapping],
) -> list[MigrationIssue]:
    issues: list[MigrationIssue] = []
    if not users:
        issues.append(MigrationIssue("empty_source"))

    users_by_id = _group_by_user_id(users, "id")
    leaderboards_by_user_id = _group_by_user_id(leaderboards, "user_id")
    verifications_by_user_id = _group_by_user_id(verifications, "user_id")
    user_ids = set(users_by_id)

    for legacy_user_id, rows in users_by_id.items():
        if len(rows) > 1:
            issues.append(MigrationIssue("duplicate_account", (legacy_user_id,)))

    issues.extend(
        _relationship_issues(
            user_ids,
            leaderboards_by_user_id,
            missing_code="missing_leaderboard",
            duplicate_code="duplicate_leaderboard",
            orphan_code="orphan_leaderboard",
        )
    )
    issues.extend(
        _relationship_issues(
            user_ids,
            verifications_by_user_id,
            missing_code=None,
            duplicate_code="duplicate_verification",
            orphan_code="orphan_verification",
        )
    )

    email_keys: defaultdict[str, list[int]] = defaultdict(list)
    pseudonym_keys: defaultdict[str, list[int]] = defaultdict(list)
    for legacy_user_id, rows in users_by_id.items():
        if len(rows) != 1:
            continue
        row = rows[0]
        _analyze_account_row(
            row,
            legacy_user_id,
            email_keys,
            pseudonym_keys,
            issues,
        )

        leaderboard_rows = leaderboards_by_user_id.get(legacy_user_id, [])
        if len(leaderboard_rows) == 1:
            lifetime_xp = _integer_value(leaderboard_rows[0].get("xp"))
            if lifetime_xp is None:
                issues.append(MigrationIssue("invalid_lifetime_xp", (legacy_user_id,)))
            elif lifetime_xp < 0:
                issues.append(MigrationIssue("negative_lifetime_xp", (legacy_user_id,)))

        verification_rows = verifications_by_user_id.get(legacy_user_id, [])
        if len(verification_rows) == 1:
            verification = verification_rows[0].get("verif")
            if not isinstance(verification, (bool, int)) or verification not in (0, 1):
                issues.append(MigrationIssue("invalid_email_verification", (legacy_user_id,)))

    issues.extend(_collision_issues(email_keys, "duplicate_email_key"))
    issues.extend(_collision_issues(pseudonym_keys, "duplicate_pseudonym_key"))
    return issues


def _analyze_account_row(
    row: RowMapping,
    legacy_user_id: int,
    email_keys: defaultdict[str, list[int]],
    pseudonym_keys: defaultdict[str, list[int]],
    issues: list[MigrationIssue],
) -> None:
    email = row.get("email")
    if not isinstance(email, str):
        issues.append(MigrationIssue("invalid_email", (legacy_user_id,)))
    else:
        try:
            normalized_email = normalize_email(email)
        except ValueError:
            issues.append(MigrationIssue("invalid_email", (legacy_user_id,)))
        else:
            if len(normalized_email.key) > 254:
                issues.append(MigrationIssue("email_key_too_long", (legacy_user_id,)))
            else:
                email_keys[normalized_email.key].append(legacy_user_id)

    pseudonym = row.get("username")
    if not isinstance(pseudonym, str):
        issues.append(MigrationIssue("invalid_pseudonym", (legacy_user_id,)))
    else:
        try:
            normalized_pseudonym = normalize_pseudonym(pseudonym)
        except ValueError:
            issues.append(MigrationIssue("invalid_pseudonym", (legacy_user_id,)))
        else:
            if len(normalized_pseudonym.value) > 150:
                issues.append(MigrationIssue("pseudonym_too_long", (legacy_user_id,)))
            elif len(normalized_pseudonym.key) > 300:
                issues.append(MigrationIssue("pseudonym_key_too_long", (legacy_user_id,)))
            else:
                pseudonym_keys[normalized_pseudonym.key].append(legacy_user_id)

    password_hash = row.get("password")
    if not isinstance(password_hash, str) or fullmatch(r"[0-9a-f]{64}", password_hash) is None:
        issues.append(MigrationIssue("invalid_password_hash", (legacy_user_id,)))

    day_streak = _integer_value(row.get("day_streak"))
    if day_streak is None:
        issues.append(MigrationIssue("invalid_day_streak", (legacy_user_id,)))
    elif day_streak < 0:
        issues.append(MigrationIssue("negative_day_streak", (legacy_user_id,)))

    for field in ("first_name", "last_name", "date_creation", "logo"):
        if not isinstance(row.get(field), str):
            issues.append(MigrationIssue(f"invalid_{field}", (legacy_user_id,)))
    institution = row.get("institution")
    if institution is not None and not isinstance(institution, str):
        issues.append(MigrationIssue("invalid_institution", (legacy_user_id,)))


def _group_by_user_id(
    rows: list[RowMapping],
    field: str,
) -> defaultdict[int, list[RowMapping]]:
    grouped: defaultdict[int, list[RowMapping]] = defaultdict(list)
    for row in rows:
        legacy_user_id = _integer_value(row.get(field))
        if legacy_user_id is not None:
            grouped[legacy_user_id].append(row)
    return grouped


def _relationship_issues(
    user_ids: set[int],
    relationships: defaultdict[int, list[RowMapping]],
    *,
    missing_code: str | None,
    duplicate_code: str,
    orphan_code: str,
) -> list[MigrationIssue]:
    issues: list[MigrationIssue] = []
    for legacy_user_id in sorted(user_ids):
        relationship_count = len(relationships.get(legacy_user_id, []))
        if missing_code is not None and relationship_count == 0:
            issues.append(MigrationIssue(missing_code, (legacy_user_id,)))
        elif relationship_count > 1:
            issues.append(MigrationIssue(duplicate_code, (legacy_user_id,)))

    for legacy_user_id in sorted(relationships.keys() - user_ids):
        issues.append(MigrationIssue(orphan_code, (legacy_user_id,)))
    return issues


def _collision_issues(
    keys: defaultdict[str, list[int]],
    code: str,
) -> list[MigrationIssue]:
    return [
        MigrationIssue(code, tuple(sorted(legacy_user_ids)))
        for legacy_user_ids in keys.values()
        if len(legacy_user_ids) > 1
    ]


def _integer_value(value: object) -> int | None:
    if isinstance(value, bool) or not isinstance(value, int):
        return None
    return value


def _issue_sort_key(issue: MigrationIssue) -> tuple[str, tuple[int, ...]]:
    return issue.code, issue.legacy_user_ids


def _build_records(
    users: list[RowMapping],
    leaderboards: list[RowMapping],
    verifications: list[RowMapping],
) -> tuple[LegacyAccountRecord, ...]:
    leaderboards_by_user_id = _group_by_user_id(leaderboards, "user_id")
    verifications_by_user_id = _group_by_user_id(verifications, "user_id")
    records: list[LegacyAccountRecord] = []
    for row in sorted(users, key=lambda item: cast(int, item["id"])):
        legacy_user_id = cast(int, row["id"])
        email = normalize_email(cast(str, row["email"]))
        pseudonym = normalize_pseudonym(cast(str, row["username"]))
        leaderboard = leaderboards_by_user_id[legacy_user_id][0]
        verification_rows = verifications_by_user_id.get(legacy_user_id, [])
        records.append(
            LegacyAccountRecord(
                legacy_user_id=legacy_user_id,
                email=email.value,
                email_key=email.key,
                pseudonym=pseudonym.value,
                pseudonym_key=pseudonym.key,
                email_verified=(
                    bool(verification_rows[0]["verif"]) if verification_rows else False
                ),
                password_hash=cast(str, row["password"]),
                first_name=cast(str, row["first_name"]),
                last_name=cast(str, row["last_name"]),
                institution=cast(str | None, row["institution"]),
                creation_date_raw=cast(str, row["date_creation"]),
                avatar_reference=cast(str, row["logo"]),
                day_streak=cast(int, row["day_streak"]),
                lifetime_xp=cast(int, leaderboard["xp"]),
            )
        )
    return tuple(records)
