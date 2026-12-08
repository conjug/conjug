"""create identity accounts"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0002_identity_accounts"
down_revision: str | None = "0001_chaku_baseline"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "identity_accounts",
        sa.Column("email", sa.String(length=254), nullable=False),
        sa.Column("email_key", sa.String(length=254), nullable=False),
        sa.Column("pseudonym", sa.String(length=150), nullable=False),
        sa.Column("pseudonym_key", sa.String(length=300), nullable=False),
        sa.Column(
            "email_verified",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
        ),
        sa.Column(
            "is_active",
            sa.Boolean(),
            server_default=sa.text("true"),
            nullable=False,
        ),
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
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_identity_accounts")),
        sa.UniqueConstraint("email_key", name=op.f("uq_identity_accounts_email_key")),
        sa.UniqueConstraint("pseudonym_key", name=op.f("uq_identity_accounts_pseudonym_key")),
    )
    op.create_table(
        "identity_legacy_accounts",
        sa.Column("account_id", sa.Uuid(), nullable=False),
        sa.Column("legacy_user_id", sa.Integer(), nullable=False),
        sa.Column("legacy_password_hash", sa.String(length=255), nullable=True),
        sa.Column("first_name", sa.String(length=100), nullable=False),
        sa.Column("last_name", sa.String(length=100), nullable=False),
        sa.Column("institution", sa.String(length=100), nullable=True),
        sa.Column("creation_date_raw", sa.String(length=100), nullable=False),
        sa.Column("avatar_reference", sa.String(length=255), nullable=False),
        sa.Column("day_streak", sa.Integer(), server_default="0", nullable=False),
        sa.Column(
            "migrated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "day_streak >= 0",
            name=op.f("ck_identity_legacy_accounts_day_streak_nonnegative"),
        ),
        sa.ForeignKeyConstraint(
            ["account_id"],
            ["identity_accounts.id"],
            name=op.f("fk_identity_legacy_accounts_account_id_identity_accounts"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("account_id", name=op.f("pk_identity_legacy_accounts")),
        sa.UniqueConstraint(
            "legacy_user_id",
            name=op.f("uq_identity_legacy_accounts_legacy_user_id"),
        ),
    )


def downgrade() -> None:
    op.drop_table("identity_legacy_accounts")
    op.drop_table("identity_accounts")
