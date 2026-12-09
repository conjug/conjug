from typing import Literal

from pydantic import PositiveInt, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

DEVELOPMENT_LEGACY_PASSWORD_SECRET = "development-only"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_prefix="CONJUG_",
        extra="ignore",
    )

    environment: Literal["development", "test", "production"] = "development"
    database_url: str = "postgresql+psycopg://conjug:conjug@localhost:5432/conjug"
    valkey_url: str = "redis://localhost:6379/0"
    session_ttl_seconds: PositiveInt = 43_200
    login_attempt_limit: PositiveInt = 10
    login_attempt_window_seconds: PositiveInt = 900
    legacy_password_secret: SecretStr = SecretStr(DEVELOPMENT_LEGACY_PASSWORD_SECRET)

    @model_validator(mode="after")
    def reject_development_secret_in_production(self) -> Settings:
        if (
            self.environment == "production"
            and self.legacy_password_secret.get_secret_value() == DEVELOPMENT_LEGACY_PASSWORD_SECRET
        ):
            raise ValueError("Production requires an explicit legacy password secret.")
        return self
