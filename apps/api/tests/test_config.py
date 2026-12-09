import pytest
from pydantic import SecretStr, ValidationError

from conjug_api.config import Settings


def test_production_requires_an_explicit_legacy_password_secret() -> None:
    with pytest.raises(ValidationError, match="legacy password secret"):
        Settings(environment="production")


def test_production_accepts_an_explicit_legacy_password_secret() -> None:
    settings = Settings(
        environment="production",
        legacy_password_secret=SecretStr("production-secret"),
    )

    assert settings.legacy_password_secret.get_secret_value() == "production-secret"
