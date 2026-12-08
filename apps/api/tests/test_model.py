from datetime import datetime
from typing import cast
from uuid import UUID, uuid7

from sqlalchemy import DateTime, String, Table, Uuid
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.schema import DefaultClause

from conjug_api.infrastructure.model import Base, TimestampedMixin, UuidPrimaryKeyMixin, utc_now


class Record(UuidPrimaryKeyMixin, TimestampedMixin, Base):
    __tablename__ = "records"

    value: Mapped[str] = mapped_column(String(100))


def test_model_conventions_use_uuid_and_aware_timestamps() -> None:
    table = cast(Table, Record.__table__)
    identifier = table.c.id
    created_at = table.c.created_at
    updated_at = table.c.updated_at

    assert isinstance(identifier.type, Uuid)
    assert isinstance(identifier.server_default, DefaultClause)
    assert str(identifier.server_default.arg) == "uuidv7()"
    assert isinstance(created_at.type, DateTime)
    assert created_at.type.timezone is True
    assert isinstance(updated_at.type, DateTime)
    assert updated_at.type.timezone is True
    assert table.primary_key.name == "pk_records"


def test_uuid_and_timestamp_factories_return_expected_types() -> None:
    identifier: UUID = uuid7()
    timestamp: datetime = utc_now()

    assert identifier.version == 7
    assert timestamp.tzinfo is not None
    assert timestamp.utcoffset() is not None
