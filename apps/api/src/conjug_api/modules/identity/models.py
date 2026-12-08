from __future__ import annotations

from datetime import datetime
from uuid import UUID

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    ForeignKey,
    Integer,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.sql import false, true

from conjug_api.infrastructure.model import Base, TimestampedMixin, UuidPrimaryKeyMixin, utc_now


class Account(UuidPrimaryKeyMixin, TimestampedMixin, Base):
    __tablename__ = "identity_accounts"
    __table_args__ = (
        UniqueConstraint("email_key"),
        UniqueConstraint("pseudonym_key"),
    )

    email: Mapped[str] = mapped_column(String(254))
    email_key: Mapped[str] = mapped_column(String(254))
    pseudonym: Mapped[str] = mapped_column(String(150))
    pseudonym_key: Mapped[str] = mapped_column(String(300))
    email_verified: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        server_default=false(),
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        server_default=true(),
    )

    legacy: Mapped[LegacyAccount | None] = relationship(
        back_populates="account",
        cascade="all, delete-orphan",
        uselist=False,
    )
    password_credential: Mapped[PasswordCredential | None] = relationship(
        back_populates="account",
        cascade="all, delete-orphan",
        uselist=False,
    )


class LegacyAccount(Base):
    __tablename__ = "identity_legacy_accounts"
    __table_args__ = (
        CheckConstraint("day_streak >= 0", name="day_streak_nonnegative"),
        UniqueConstraint("legacy_user_id"),
    )

    account_id: Mapped[UUID] = mapped_column(
        ForeignKey("identity_accounts.id", ondelete="CASCADE"),
        primary_key=True,
    )
    legacy_user_id: Mapped[int] = mapped_column(Integer)
    legacy_password_hash: Mapped[str | None] = mapped_column(String(255))
    first_name: Mapped[str] = mapped_column(String(100))
    last_name: Mapped[str] = mapped_column(String(100))
    institution: Mapped[str | None] = mapped_column(String(100))
    creation_date_raw: Mapped[str] = mapped_column(String(100))
    avatar_reference: Mapped[str] = mapped_column(String(255))
    day_streak: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    migrated_at: Mapped[datetime] = mapped_column(
        default=utc_now,
        server_default=func.now(),
    )

    account: Mapped[Account] = relationship(back_populates="legacy")


class PasswordCredential(TimestampedMixin, Base):
    __tablename__ = "identity_password_credentials"

    account_id: Mapped[UUID] = mapped_column(
        ForeignKey("identity_accounts.id", ondelete="CASCADE"),
        primary_key=True,
    )
    password_hash: Mapped[str] = mapped_column(String(255))

    account: Mapped[Account] = relationship(back_populates="password_credential")
