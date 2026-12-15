from __future__ import annotations

import enum
import uuid
from datetime import datetime, timezone

from sqlalchemy import DateTime, Enum as SAEnum, MetaData, func
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

NAMING = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_N_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    metadata = MetaData(naming_convention=NAMING)


class UUIDPk:
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)


class Timestamps:
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), default=utcnow, onupdate=utcnow
    )


def str_enum(enum_cls: type[enum.Enum], name: str) -> SAEnum:
    """Store enums as VARCHAR + CHECK constraint (portable, migration friendly)."""
    return SAEnum(
        enum_cls,
        name=name,
        native_enum=False,
        create_constraint=True,
        length=40,
        values_callable=lambda e: [m.value for m in e],
        validate_strings=True,
    )


# Coerce plain strings assigned to enum-typed attributes into their Enum members, so in-memory objects always
# expose `.value` consistently (before and after flush/commit).
from sqlalchemy import event as _event  # noqa: E402
from sqlalchemy.orm import Mapper as _Mapper  # noqa: E402


@_event.listens_for(_Mapper, "mapper_configured")
def _enum_coercion(mapper, cls):
    for prop in mapper.column_attrs:
        col = prop.columns[0]
        enum_cls = getattr(col.type, "enum_class", None)
        if enum_cls is None:
            continue

        def _coerce(target, value, oldvalue, initiator, _e=enum_cls):
            if isinstance(value, str) and not isinstance(value, _e):
                return _e(value)
            return value

        _event.listen(getattr(cls, prop.key), "set", _coerce, retval=True)
