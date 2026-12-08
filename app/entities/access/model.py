from sqlalchemy import Column, Index, String, Text, UniqueConstraint

from app.db.base import Base, BaseModel
from app.db.columns import enum_check, uuid_fk
from app.entities.enums import OrganizationRole, ProjectRole, ProjectStatus


class Organization(Base, BaseModel):
    """Tenant/company account that owns projects."""

    __tablename__ = "organizations"

    name = Column(String(255), nullable=False)
    slug = Column(String(120), nullable=False, unique=True)


class User(Base, BaseModel):
    """User identity. `password_hash` is NULL when auth is delegated to an IdP."""

    __tablename__ = "users"

    name = Column(String(255), nullable=False)
    email = Column(String(320), nullable=False, unique=True)
    password_hash = Column(Text, nullable=True)


class OrganizationMember(Base, BaseModel):
    __tablename__ = "organization_members"

    organization_id = uuid_fk("organizations.id")
    user_id = uuid_fk("users.id")
    role = Column(String(32), nullable=False)

    __table_args__ = (
        UniqueConstraint("organization_id", "user_id"),
        enum_check("role", OrganizationRole),
        Index("ix_organization_members_user_id", "user_id"),
    )


class Project(Base, BaseModel):
    __tablename__ = "projects"

    organization_id = uuid_fk("organizations.id")
    name = Column(String(255), nullable=False)
    description = Column(Text, nullable=True)
    status = Column(String(32), nullable=False)
    created_by = uuid_fk("users.id")

    __table_args__ = (
        enum_check("status", ProjectStatus),
        Index("ix_projects_organization_id", "organization_id"),
        Index("ix_projects_created_by", "created_by"),
    )


class ProjectMember(Base, BaseModel):
    __tablename__ = "project_members"

    project_id = uuid_fk("projects.id")
    user_id = uuid_fk("users.id")
    role = Column(String(32), nullable=False)

    __table_args__ = (
        UniqueConstraint("project_id", "user_id"),
        enum_check("role", ProjectRole),
        Index("ix_project_members_user_id", "user_id"),
    )
