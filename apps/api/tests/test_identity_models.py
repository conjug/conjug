from typing import cast

from sqlalchemy import CheckConstraint, Table, UniqueConstraint

from conjug_api.modules.identity.models import Account, LegacyAccount, PasswordCredential


def test_identity_models_use_expected_tables_and_constraints() -> None:
    account_table = cast(Table, Account.__table__)
    legacy_table = cast(Table, LegacyAccount.__table__)

    account_unique_columns = {
        tuple(constraint.columns.keys())
        for constraint in account_table.constraints
        if isinstance(constraint, UniqueConstraint)
    }
    legacy_checks = {
        constraint.name
        for constraint in legacy_table.constraints
        if isinstance(constraint, CheckConstraint)
    }

    assert account_table.name == "identity_accounts"
    assert legacy_table.name == "identity_legacy_accounts"
    assert account_unique_columns == {("email_key",), ("pseudonym_key",)}
    assert legacy_checks == {"ck_identity_legacy_accounts_day_streak_nonnegative"}
    account_foreign_key = next(iter(legacy_table.c.account_id.foreign_keys))
    assert account_foreign_key.ondelete == "CASCADE"

    credential_table = cast(Table, PasswordCredential.__table__)
    credential_foreign_key = next(iter(credential_table.c.account_id.foreign_keys))
    assert credential_table.name == "identity_password_credentials"
    assert credential_foreign_key.ondelete == "CASCADE"


def test_legacy_password_hash_can_be_removed_after_upgrade() -> None:
    assert LegacyAccount.__table__.c.legacy_password_hash.nullable is True
