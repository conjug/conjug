from typing import Literal

from pydantic import PositiveInt
from pydantic_settings import BaseSettings, SettingsConfigDict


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
