from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field

from app.core.schema import TimestampedRead
from app.entities.enums import (
    InvitationStatus,
    OrganizationRole,
    PlatformRole,
    ProjectRole,
    ProjectStatus,
)


# --------------------------------------------------------------------------- #
# organizations
# --------------------------------------------------------------------------- #
class OrganizationBase(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    slug: str = Field(min_length=1, max_length=120)


class OrganizationCreate(OrganizationBase):
    pass


class OrganizationUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=255)
    slug: str | None = Field(default=None, min_length=1, max_length=120)


class OrganizationRead(OrganizationBase, TimestampedRead):
    pass


# --------------------------------------------------------------------------- #
# users
# --------------------------------------------------------------------------- #
class UserBase(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    email: str = Field(min_length=3, max_length=320, pattern=r"^[^@\s]+@[^@\s]+$")
    platform_role: PlatformRole = PlatformRole.USER


class UserCreate(UserBase):
    # Already-hashed value; plaintext passwords must never reach the DB layer.
    # Omit when authentication is delegated to an identity provider.
    password_hash: str | None = None


class UserUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=255)
    email: str | None = Field(default=None, min_length=3, max_length=320, pattern=r"^[^@\s]+@[^@\s]+$")
    password_hash: str | None = None
    platform_role: PlatformRole | None = None


class UserRead(UserBase, TimestampedRead):
    """`password_hash` is deliberately not exposed."""


# --------------------------------------------------------------------------- #
# organization_members
# --------------------------------------------------------------------------- #
class OrganizationMemberBase(BaseModel):
    user_id: UUID
    role: OrganizationRole


class OrganizationMemberCreate(OrganizationMemberBase):
    organization_id: UUID


class OrganizationMemberUpdate(BaseModel):
    role: OrganizationRole | None = None


class OrganizationMemberRead(OrganizationMemberBase, TimestampedRead):
    organization_id: UUID


# --------------------------------------------------------------------------- #
# projects
# --------------------------------------------------------------------------- #
class ProjectBase(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    description: str | None = None
    status: ProjectStatus


class ProjectCreate(ProjectBase):
    organization_id: UUID


class ProjectUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=255)
    description: str | None = None
    status: ProjectStatus | None = None


class ProjectRead(ProjectBase, TimestampedRead):
    organization_id: UUID
    created_by: UUID  # set by the service from the authenticated user


# --------------------------------------------------------------------------- #
# project_members
# --------------------------------------------------------------------------- #
class ProjectMemberBase(BaseModel):
    user_id: UUID
    role: ProjectRole


class ProjectMemberCreate(ProjectMemberBase):
    project_id: UUID


class ProjectMemberUpdate(BaseModel):
    role: ProjectRole | None = None


class ProjectMemberRead(ProjectMemberBase, TimestampedRead):
    project_id: UUID


# --------------------------------------------------------------------------- #
# invitations
# --------------------------------------------------------------------------- #
# `role` is a plain string: allowed values depend on whether project_id is set.
# The database CHECK constraint is the authority.
class InvitationBase(BaseModel):
    organization_id: UUID
    project_id: UUID | None = None
    email: str = Field(min_length=3, max_length=320, pattern=r"^[^@\s]+@[^@\s]+$")
    role: str = Field(min_length=1, max_length=32)


class InvitationCreate(InvitationBase):
    invited_by: UUID
    token_hash: str = Field(min_length=1, max_length=128)
    expires_at: datetime
    status: InvitationStatus = InvitationStatus.PENDING


class InvitationUpdate(BaseModel):
    status: InvitationStatus | None = None
    accepted_at: datetime | None = None
    expires_at: datetime | None = None
    role: str | None = Field(default=None, min_length=1, max_length=32)


class InvitationRead(InvitationBase, TimestampedRead):
    invited_by: UUID
    status: InvitationStatus
    expires_at: datetime
    accepted_at: datetime | None = None
    # token_hash deliberately not exposed
