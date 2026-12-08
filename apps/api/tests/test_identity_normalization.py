import pytest
from email_validator import EmailNotValidError

from conjug_api.modules.identity.normalization import normalize_email, normalize_pseudonym


def test_email_normalization_produces_display_value_and_lookup_key() -> None:
    identity = normalize_email("User@xn--bdk.life")

    assert identity.value == "User@ツ.life"
    assert identity.key == "user@ツ.life"


def test_invalid_email_is_rejected_without_dns_lookup() -> None:
    with pytest.raises(EmailNotValidError):
        normalize_email("not-an-email")


def test_pseudonym_normalization_uses_unicode_compatibility_and_casefolding() -> None:
    identity = normalize_pseudonym("  o\ufb00ice-É  ")

    assert identity.value == "office-É"
    assert identity.key == "office-é"


def test_empty_pseudonym_is_rejected() -> None:
    with pytest.raises(ValueError, match="cannot be empty"):
        normalize_pseudonym("   ")
