from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class LoginRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: str = Field(min_length=1, max_length=254)
    password: str = Field(min_length=1, max_length=1024)


class CsrfHeaders(BaseModel):
    model_config = ConfigDict(extra="ignore")

    x_csrf_token: str | None = Field(default=None, min_length=1, max_length=128)


class AccountResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: UUID
    email: str
    pseudonym: str
    email_verified: bool


class SessionResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    account: AccountResponse
