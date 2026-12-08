"""Small column/constraint helpers shared by all entity models."""

from enum import Enum
from typing import Type

from sqlalchemy import CheckConstraint, Column, ForeignKey, text
from sqlalchemy.dialects.postgresql import JSONB, UUID


def uuid_fk(
    target: str,
    *,
    nullable: bool = False,
    ondelete: str = "RESTRICT",
    name: str | None = None,
) -> Column:
    """UUID foreign key. Default is RESTRICT so history is never silently deleted.

    `name` is only needed when the convention-generated name would exceed
    PostgreSQL's 63-character identifier limit.
    """
    return Column(
        UUID(as_uuid=True),
        ForeignKey(target, ondelete=ondelete, name=name),
        nullable=nullable,
    )


def jsonb_object(name: str | None = None) -> Column:
    """NOT NULL JSONB column defaulting to an empty object."""
    args = (name,) if name else ()
    return Column(
        *args,
        JSONB,
        nullable=False,
        default=dict,
        server_default=text("'{}'::jsonb"),
    )


def enum_check(column: str, enum_cls: Type[Enum]) -> CheckConstraint:
    """CHECK constraint restricting a VARCHAR column to an enum's values.

    The project uses constrained strings (not PostgreSQL native enums) so that
    adding a lifecycle value is a cheap constraint change rather than an
    ALTER TYPE.
    """
    values = ", ".join(f"'{member.value}'" for member in enum_cls)
    return CheckConstraint(f"{column} IN ({values})", name=f"{column}_valid")
