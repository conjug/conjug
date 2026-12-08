from argon2 import PasswordHasher
from argon2.low_level import Type

from conjug_api.modules.identity.credentials import (
    ARGON2_MEMORY_COST,
    ARGON2_PARALLELISM,
    ARGON2_TIME_COST,
    CredentialService,
    PasswordManager,
    verify_legacy_password,
)
from conjug_api.modules.identity.models import Account, LegacyAccount, PasswordCredential


def make_account(legacy_password_hash: str | None = None) -> Account:
    return Account(
        email="learner@example.com",
        email_key="learner@example.com",
        pseudonym="Learner",
        pseudonym_key="learner",
        legacy=LegacyAccount(
            legacy_user_id=42,
            legacy_password_hash=legacy_password_hash,
            first_name="Ada",
            last_name="Lovelace",
            institution=None,
            creation_date_raw="01/01/2020",
            avatar_reference="default.png",
            day_streak=3,
        ),
    )


def test_password_manager_uses_explicit_argon2id_parameters() -> None:
    password_hash = PasswordManager().hash("correct horse")

    assert password_hash.startswith(
        f"$argon2id$v=19$m={ARGON2_MEMORY_COST},t={ARGON2_TIME_COST},p={ARGON2_PARALLELISM}$"
    )


def test_password_manager_rejects_wrong_and_malformed_hashes() -> None:
    passwords = PasswordManager()
    password_hash = passwords.hash("correct horse")

    assert passwords.verify(password_hash, "wrong").verified is False
    assert passwords.verify("not-an-argon2-hash", "correct horse").verified is False


def test_password_manager_accepts_current_hash_without_upgrade() -> None:
    passwords = PasswordManager()
    password_hash = passwords.hash("correct horse")

    result = passwords.verify(password_hash, "correct horse")

    assert result.verified is True
    assert result.upgraded is False


def test_password_manager_marks_outdated_parameters_for_upgrade() -> None:
    weak_hasher = PasswordHasher(
        time_cost=1,
        memory_cost=8,
        parallelism=1,
        hash_len=16,
        salt_len=8,
        type=Type.ID,
    )
    password_hash = weak_hasher.hash("correct horse")

    result = PasswordManager().verify(password_hash, "correct horse")

    assert result.verified is True
    assert result.upgraded is True


def test_legacy_verifier_accepts_production_secret_fixture() -> None:
    password_hash = "e1b6d6bbe12737a07e3c5229c536586d7def125ad2f147839929b90c731ae5d5"

    assert verify_legacy_password(
        password_hash,
        "correct horse",
        "production-secret",
    )


def test_legacy_verifier_accepts_literal_fallback_fixture() -> None:
    password_hash = "c9eea8f75684d30764debf04b37cc5a5ba42104003c5c9750a6846d6ad45d9a9"

    assert verify_legacy_password(
        password_hash,
        "legacy password",
        "different-production-secret",
    )


def test_legacy_verifier_preserves_utf8_behavior() -> None:
    password_hash = "b8ec2ac882e60df6b75d6fed24875b0ee8743fa101f57f204c72db7a0994bd8e"

    assert verify_legacy_password(
        password_hash,
        "mot de passe été",
        "production-secret",
    )


def test_legacy_password_is_replaced_after_successful_verification() -> None:
    account = make_account("e1b6d6bbe12737a07e3c5229c536586d7def125ad2f147839929b90c731ae5d5")

    result = CredentialService().verify_and_upgrade(
        account,
        "correct horse",
        "production-secret",
    )

    assert result.verified is True
    assert result.upgraded is True
    assert account.password_credential is not None
    assert account.password_credential.password_hash.startswith("$argon2id$")
    assert account.legacy is not None
    assert account.legacy.legacy_password_hash is None


def test_failed_legacy_verification_does_not_mutate_credentials() -> None:
    legacy_hash = "e1b6d6bbe12737a07e3c5229c536586d7def125ad2f147839929b90c731ae5d5"
    account = make_account(legacy_hash)

    result = CredentialService().verify_and_upgrade(
        account,
        "wrong",
        "production-secret",
    )

    assert result.verified is False
    assert account.password_credential is None
    assert account.legacy is not None
    assert account.legacy.legacy_password_hash == legacy_hash


def test_account_without_password_credential_is_rejected() -> None:
    account = make_account()

    result = CredentialService().verify_and_upgrade(
        account,
        "correct horse",
        "production-secret",
    )

    assert result.verified is False
    assert account.password_credential is None


def test_modern_credential_never_falls_back_to_legacy_hash() -> None:
    legacy_hash = "e1b6d6bbe12737a07e3c5229c536586d7def125ad2f147839929b90c731ae5d5"
    account = make_account(legacy_hash)
    account.password_credential = PasswordCredential(
        password_hash=PasswordManager().hash("modern password")
    )

    result = CredentialService().verify_and_upgrade(
        account,
        "correct horse",
        "production-secret",
    )

    assert result.verified is False
    assert account.legacy is not None
    assert account.legacy.legacy_password_hash == legacy_hash


def test_modern_credential_is_rehashed_when_parameters_change() -> None:
    weak_hasher = PasswordHasher(
        time_cost=1,
        memory_cost=8,
        parallelism=1,
        hash_len=16,
        salt_len=8,
        type=Type.ID,
    )
    old_hash = weak_hasher.hash("correct horse")
    account = make_account()
    account.password_credential = PasswordCredential(password_hash=old_hash)

    result = CredentialService().verify_and_upgrade(
        account,
        "correct horse",
        "production-secret",
    )

    assert result.verified is True
    assert result.upgraded is True
    assert account.password_credential.password_hash != old_hash
    assert account.password_credential.password_hash.startswith("$argon2id$")
