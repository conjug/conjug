"""create lifetime xp scores"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0004_lifetime_xp"
down_revision: str | None = "0003_password_credentials"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "gamification_scores",
        sa.Column("account_id", sa.Uuid(), nullable=False),
        sa.Column(
            "lifetime_xp",
            sa.BigInteger(),
            server_default="0",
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
        sa.CheckConstraint(
            "lifetime_xp >= 0",
            name=op.f("ck_gamification_scores_lifetime_xp_nonnegative"),
        ),
        sa.ForeignKeyConstraint(
            ["account_id"],
            ["identity_accounts.id"],
            name=op.f("fk_gamification_scores_account_id_identity_accounts"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint(
            "account_id",
            name=op.f("pk_gamification_scores"),
        ),
    )


def downgrade() -> None:
    op.drop_table("gamification_scores")
