from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import (
    JSON,
    CheckConstraint,
    ForeignKey,
    ForeignKeyConstraint,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from conjug_api.infrastructure.model import Base, UuidPrimaryKeyMixin, utc_now

JSON_DOCUMENT = JSON().with_variant(JSONB(), "postgresql")


class Language(UuidPrimaryKeyMixin, Base):
    __tablename__ = "linguistics_languages"
    __table_args__ = (UniqueConstraint("tag"),)

    tag: Mapped[str] = mapped_column(String(35))
    created_at: Mapped[datetime] = mapped_column(
        default=utc_now,
        server_default=func.now(),
    )


class LanguagePackVersion(UuidPrimaryKeyMixin, Base):
    __tablename__ = "linguistics_pack_versions"
    __table_args__ = (
        CheckConstraint("schema_version > 0", name="schema_version_positive"),
        UniqueConstraint(
            "language_id",
            "version",
            name="uq_linguistics_pack_versions_language_version",
        ),
        UniqueConstraint(
            "language_id",
            "id",
            name="uq_linguistics_pack_versions_language_id_id",
        ),
    )

    language_id: Mapped[UUID] = mapped_column(
        ForeignKey("linguistics_languages.id", ondelete="CASCADE"),
    )
    version: Mapped[str] = mapped_column(String(100))
    schema_version: Mapped[int] = mapped_column(SmallInteger)
    content_digest: Mapped[str] = mapped_column(String(64))
    manifest_document: Mapped[dict[str, Any]] = mapped_column(JSON_DOCUMENT)
    feature_document: Mapped[dict[str, Any]] = mapped_column(JSON_DOCUMENT)
    lexeme_document: Mapped[dict[str, Any]] = mapped_column(JSON_DOCUMENT)
    form_document: Mapped[dict[str, Any]] = mapped_column(JSON_DOCUMENT)
    attribution: Mapped[str] = mapped_column(Text)
    imported_at: Mapped[datetime] = mapped_column(
        default=utc_now,
        server_default=func.now(),
    )


class ActiveLanguagePack(Base):
    __tablename__ = "linguistics_active_packs"
    __table_args__ = (
        ForeignKeyConstraint(
            ("language_id", "pack_version_id"),
            (
                "linguistics_pack_versions.language_id",
                "linguistics_pack_versions.id",
            ),
            ondelete="CASCADE",
        ),
    )

    language_id: Mapped[UUID] = mapped_column(
        ForeignKey("linguistics_languages.id", ondelete="CASCADE"),
        primary_key=True,
    )
    pack_version_id: Mapped[UUID]
    activated_at: Mapped[datetime] = mapped_column(
        default=utc_now,
        server_default=func.now(),
        onupdate=utc_now,
    )
