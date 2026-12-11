from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import (
    JSON,
    CheckConstraint,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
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


class ConjugationSlot(UuidPrimaryKeyMixin, Base):
    __tablename__ = "linguistics_slots"
    __table_args__ = (
        CheckConstraint("position >= 0", name="position_nonnegative"),
        UniqueConstraint(
            "pack_version_id",
            "identifier",
            name="uq_linguistics_slots_pack_identifier",
        ),
        UniqueConstraint(
            "pack_version_id",
            "id",
            name="uq_linguistics_slots_pack_id",
        ),
    )

    pack_version_id: Mapped[UUID] = mapped_column(
        ForeignKey("linguistics_pack_versions.id", ondelete="CASCADE"),
    )
    identifier: Mapped[str] = mapped_column(String(100))
    position: Mapped[int] = mapped_column(Integer)
    labels: Mapped[dict[str, Any]] = mapped_column(JSON_DOCUMENT)
    features: Mapped[dict[str, Any]] = mapped_column(JSON_DOCUMENT)


class Lexeme(UuidPrimaryKeyMixin, Base):
    __tablename__ = "linguistics_lexemes"
    __table_args__ = (
        CheckConstraint("position >= 0", name="position_nonnegative"),
        UniqueConstraint(
            "pack_version_id",
            "identifier",
            name="uq_linguistics_lexemes_pack_identifier",
        ),
        UniqueConstraint(
            "pack_version_id",
            "id",
            name="uq_linguistics_lexemes_pack_id",
        ),
        Index(
            "ix_linguistics_lexemes_pack_lemma_key",
            "pack_version_id",
            "lemma_key",
            postgresql_ops={"lemma_key": "text_pattern_ops"},
        ),
    )

    pack_version_id: Mapped[UUID] = mapped_column(
        ForeignKey("linguistics_pack_versions.id", ondelete="CASCADE"),
    )
    identifier: Mapped[str] = mapped_column(String(100))
    lemma: Mapped[str] = mapped_column(String(500))
    lemma_key: Mapped[str] = mapped_column(String(1000))
    group_identifier: Mapped[str | None] = mapped_column(String(100))
    group_labels: Mapped[dict[str, Any] | None] = mapped_column(JSON_DOCUMENT)
    source_ids: Mapped[list[str]] = mapped_column(JSON_DOCUMENT)
    position: Mapped[int] = mapped_column(Integer)


class Translation(UuidPrimaryKeyMixin, Base):
    __tablename__ = "linguistics_translations"
    __table_args__ = (
        CheckConstraint("position >= 0", name="position_nonnegative"),
        ForeignKeyConstraint(
            ("pack_version_id", "lexeme_id"),
            ("linguistics_lexemes.pack_version_id", "linguistics_lexemes.id"),
            ondelete="CASCADE",
        ),
        Index(
            "ix_linguistics_translations_pack_locale_search_key",
            "pack_version_id",
            "locale",
            "search_key",
            postgresql_ops={"search_key": "text_pattern_ops"},
        ),
    )

    pack_version_id: Mapped[UUID]
    lexeme_id: Mapped[UUID]
    locale: Mapped[str] = mapped_column(String(35))
    value: Mapped[str] = mapped_column(String(500))
    search_key: Mapped[str] = mapped_column(String(1000))
    position: Mapped[int] = mapped_column(Integer)


class InflectedForm(UuidPrimaryKeyMixin, Base):
    __tablename__ = "linguistics_forms"
    __table_args__ = (
        CheckConstraint("position >= 0", name="position_nonnegative"),
        ForeignKeyConstraint(
            ("pack_version_id", "lexeme_id"),
            ("linguistics_lexemes.pack_version_id", "linguistics_lexemes.id"),
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ("pack_version_id", "slot_id"),
            ("linguistics_slots.pack_version_id", "linguistics_slots.id"),
            ondelete="CASCADE",
        ),
        UniqueConstraint(
            "pack_version_id",
            "lexeme_id",
            "slot_id",
            "value",
            name="uq_linguistics_forms_pack_lexeme_slot_value",
        ),
    )

    pack_version_id: Mapped[UUID]
    lexeme_id: Mapped[UUID]
    slot_id: Mapped[UUID]
    value: Mapped[str] = mapped_column(String(500))
    search_key: Mapped[str] = mapped_column(String(1000))
    variant_ids: Mapped[list[str]] = mapped_column(JSON_DOCUMENT)
    variant_labels: Mapped[dict[str, Any]] = mapped_column(JSON_DOCUMENT)
    source_ids: Mapped[list[str]] = mapped_column(JSON_DOCUMENT)
    position: Mapped[int] = mapped_column(Integer)
