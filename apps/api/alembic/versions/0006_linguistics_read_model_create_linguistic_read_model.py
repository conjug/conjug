"""create linguistic read model"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0006_linguistics_read_model"
down_revision: str | None = "0005_linguistics_storage"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "linguistics_lexemes",
        sa.Column("pack_version_id", sa.Uuid(), nullable=False),
        sa.Column("identifier", sa.String(length=100), nullable=False),
        sa.Column("lemma", sa.String(length=500), nullable=False),
        sa.Column("lemma_key", sa.String(length=1000), nullable=False),
        sa.Column("group_identifier", sa.String(length=100), nullable=True),
        sa.Column(
            "group_labels",
            sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql"),
            nullable=True,
        ),
        sa.Column(
            "source_ids",
            sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql"),
            nullable=False,
        ),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("id", sa.Uuid(), server_default=sa.text("uuidv7()"), nullable=False),
        sa.CheckConstraint(
            "position >= 0", name=op.f("ck_linguistics_lexemes_position_nonnegative")
        ),
        sa.ForeignKeyConstraint(
            ["pack_version_id"],
            ["linguistics_pack_versions.id"],
            name=op.f("fk_linguistics_lexemes_pack_version_id_linguistics_pack_versions"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_linguistics_lexemes")),
        sa.UniqueConstraint("pack_version_id", "id", name="uq_linguistics_lexemes_pack_id"),
        sa.UniqueConstraint(
            "pack_version_id", "identifier", name="uq_linguistics_lexemes_pack_identifier"
        ),
    )
    op.create_index(
        "ix_linguistics_lexemes_pack_lemma_key",
        "linguistics_lexemes",
        ["pack_version_id", "lemma_key"],
        unique=False,
        postgresql_ops={"lemma_key": "text_pattern_ops"},
    )
    op.create_table(
        "linguistics_slots",
        sa.Column("pack_version_id", sa.Uuid(), nullable=False),
        sa.Column("identifier", sa.String(length=100), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column(
            "labels",
            sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql"),
            nullable=False,
        ),
        sa.Column(
            "features",
            sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql"),
            nullable=False,
        ),
        sa.Column("id", sa.Uuid(), server_default=sa.text("uuidv7()"), nullable=False),
        sa.CheckConstraint("position >= 0", name=op.f("ck_linguistics_slots_position_nonnegative")),
        sa.ForeignKeyConstraint(
            ["pack_version_id"],
            ["linguistics_pack_versions.id"],
            name=op.f("fk_linguistics_slots_pack_version_id_linguistics_pack_versions"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_linguistics_slots")),
        sa.UniqueConstraint("pack_version_id", "id", name="uq_linguistics_slots_pack_id"),
        sa.UniqueConstraint(
            "pack_version_id", "identifier", name="uq_linguistics_slots_pack_identifier"
        ),
    )
    op.create_table(
        "linguistics_forms",
        sa.Column("pack_version_id", sa.Uuid(), nullable=False),
        sa.Column("lexeme_id", sa.Uuid(), nullable=False),
        sa.Column("slot_id", sa.Uuid(), nullable=False),
        sa.Column("value", sa.String(length=500), nullable=False),
        sa.Column("search_key", sa.String(length=1000), nullable=False),
        sa.Column(
            "variant_ids",
            sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql"),
            nullable=False,
        ),
        sa.Column(
            "variant_labels",
            sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql"),
            nullable=False,
        ),
        sa.Column(
            "source_ids",
            sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql"),
            nullable=False,
        ),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("id", sa.Uuid(), server_default=sa.text("uuidv7()"), nullable=False),
        sa.CheckConstraint("position >= 0", name=op.f("ck_linguistics_forms_position_nonnegative")),
        sa.ForeignKeyConstraint(
            ["pack_version_id", "lexeme_id"],
            ["linguistics_lexemes.pack_version_id", "linguistics_lexemes.id"],
            name=op.f("fk_linguistics_forms_pack_version_id_linguistics_lexemes"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["pack_version_id", "slot_id"],
            ["linguistics_slots.pack_version_id", "linguistics_slots.id"],
            name=op.f("fk_linguistics_forms_pack_version_id_linguistics_slots"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_linguistics_forms")),
        sa.UniqueConstraint(
            "pack_version_id",
            "lexeme_id",
            "slot_id",
            "value",
            name="uq_linguistics_forms_pack_lexeme_slot_value",
        ),
    )
    op.create_table(
        "linguistics_translations",
        sa.Column("pack_version_id", sa.Uuid(), nullable=False),
        sa.Column("lexeme_id", sa.Uuid(), nullable=False),
        sa.Column("locale", sa.String(length=35), nullable=False),
        sa.Column("value", sa.String(length=500), nullable=False),
        sa.Column("search_key", sa.String(length=1000), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("id", sa.Uuid(), server_default=sa.text("uuidv7()"), nullable=False),
        sa.CheckConstraint(
            "position >= 0", name=op.f("ck_linguistics_translations_position_nonnegative")
        ),
        sa.ForeignKeyConstraint(
            ["pack_version_id", "lexeme_id"],
            ["linguistics_lexemes.pack_version_id", "linguistics_lexemes.id"],
            name=op.f("fk_linguistics_translations_pack_version_id_linguistics_lexemes"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_linguistics_translations")),
    )
    op.create_index(
        "ix_linguistics_translations_pack_locale_search_key",
        "linguistics_translations",
        ["pack_version_id", "locale", "search_key"],
        unique=False,
        postgresql_ops={"search_key": "text_pattern_ops"},
    )


def downgrade() -> None:
    op.drop_index(
        "ix_linguistics_translations_pack_locale_search_key",
        table_name="linguistics_translations",
        postgresql_ops={"search_key": "text_pattern_ops"},
    )
    op.drop_table("linguistics_translations")
    op.drop_table("linguistics_forms")
    op.drop_table("linguistics_slots")
    op.drop_index(
        "ix_linguistics_lexemes_pack_lemma_key",
        table_name="linguistics_lexemes",
        postgresql_ops={"lemma_key": "text_pattern_ops"},
    )
    op.drop_table("linguistics_lexemes")
