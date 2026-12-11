"""create language pack storage"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0005_linguistics_storage"
down_revision: str | None = "0004_lifetime_xp"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "linguistics_languages",
        sa.Column("tag", sa.String(length=35), nullable=False),
        sa.Column(
            "id",
            sa.Uuid(),
            server_default=sa.text("uuidv7()"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_linguistics_languages")),
        sa.UniqueConstraint("tag", name=op.f("uq_linguistics_languages_tag")),
    )
    op.create_table(
        "linguistics_pack_versions",
        sa.Column("language_id", sa.Uuid(), nullable=False),
        sa.Column("version", sa.String(length=100), nullable=False),
        sa.Column("schema_version", sa.SmallInteger(), nullable=False),
        sa.Column("content_digest", sa.String(length=64), nullable=False),
        sa.Column(
            "manifest_document",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
        ),
        sa.Column(
            "feature_document",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
        ),
        sa.Column(
            "lexeme_document",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
        ),
        sa.Column(
            "form_document",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
        ),
        sa.Column("attribution", sa.Text(), nullable=False),
        sa.Column(
            "imported_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "id",
            sa.Uuid(),
            server_default=sa.text("uuidv7()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "schema_version > 0",
            name=op.f("ck_linguistics_pack_versions_schema_version_positive"),
        ),
        sa.ForeignKeyConstraint(
            ["language_id"],
            ["linguistics_languages.id"],
            name=op.f("fk_linguistics_pack_versions_language_id_linguistics_languages"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_linguistics_pack_versions")),
        sa.UniqueConstraint(
            "language_id",
            "id",
            name="uq_linguistics_pack_versions_language_id_id",
        ),
        sa.UniqueConstraint(
            "language_id",
            "version",
            name="uq_linguistics_pack_versions_language_version",
        ),
    )
    op.create_table(
        "linguistics_active_packs",
        sa.Column("language_id", sa.Uuid(), nullable=False),
        sa.Column("pack_version_id", sa.Uuid(), nullable=False),
        sa.Column(
            "activated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["language_id"],
            ["linguistics_languages.id"],
            name=op.f("fk_linguistics_active_packs_language_id_linguistics_languages"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["language_id", "pack_version_id"],
            [
                "linguistics_pack_versions.language_id",
                "linguistics_pack_versions.id",
            ],
            name=op.f("fk_linguistics_active_packs_language_id_linguistics_pack_versions"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint(
            "language_id",
            name=op.f("pk_linguistics_active_packs"),
        ),
    )


def downgrade() -> None:
    op.drop_table("linguistics_active_packs")
    op.drop_table("linguistics_pack_versions")
    op.drop_table("linguistics_languages")
