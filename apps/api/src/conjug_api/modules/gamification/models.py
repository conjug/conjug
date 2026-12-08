from uuid import UUID

from sqlalchemy import BigInteger, CheckConstraint, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column

from conjug_api.infrastructure.model import Base, TimestampedMixin


class PlayerScore(TimestampedMixin, Base):
    __tablename__ = "gamification_scores"
    __table_args__ = (CheckConstraint("lifetime_xp >= 0", name="lifetime_xp_nonnegative"),)

    account_id: Mapped[UUID] = mapped_column(
        ForeignKey("identity_accounts.id", ondelete="CASCADE"),
        primary_key=True,
    )
    lifetime_xp: Mapped[int] = mapped_column(
        BigInteger,
        default=0,
        server_default="0",
    )
