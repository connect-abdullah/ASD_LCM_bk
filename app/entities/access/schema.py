from uuid import UUID

from pydantic import BaseModel, Field

from app.core.schema import TimestampedRead
from app.entities.enums import OrganizationRole, ProjectRole, ProjectStatus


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


class UserCreate(UserBase):
    # Already-hashed value; plaintext passwords must never reach the DB layer.
    # Omit when authentication is delegated to an identity provider.
    password_hash: str | None = None


class UserUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=255)
    email: str | None = Field(default=None, min_length=3, max_length=320, pattern=r"^[^@\s]+@[^@\s]+$")
    password_hash: str | None = None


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
