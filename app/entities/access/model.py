from sqlalchemy import (
    CheckConstraint,
    Column,
    DateTime,
    ForeignKeyConstraint,
    Index,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import UUID

from app.db.base import Base, BaseModel
from app.db.columns import enum_check, uuid_fk
from app.entities.enums import (
    InvitationStatus,
    OrganizationRole,
    PlatformRole,
    ProjectRole,
    ProjectStatus,
)

_ORG_INVITE_ROLES = ", ".join(f"'{r.value}'" for r in OrganizationRole)
_PROJECT_INVITE_ROLES = ", ".join(f"'{r.value}'" for r in ProjectRole)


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
    platform_role = Column(
        String(32),
        nullable=False,
        default=PlatformRole.USER.value,
        server_default=text(f"'{PlatformRole.USER.value}'"),
    )

    __table_args__ = (enum_check("platform_role", PlatformRole),)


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
        UniqueConstraint("id", "organization_id"),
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


class Invitation(Base, BaseModel):
    """Unified organization- and project-level invitation.

    `project_id IS NULL` means an organization invitation; otherwise the project
    must belong to `organization_id` (enforced by the composite FK).
    """

    __tablename__ = "invitations"

    organization_id = uuid_fk("organizations.id")
    # No single-column FK: composite FK below ties project to organization.
    project_id = Column(UUID(as_uuid=True), nullable=True)
    email = Column(String(320), nullable=False)
    role = Column(String(32), nullable=False)
    invited_by = uuid_fk("users.id")
    token_hash = Column(String(128), nullable=False, unique=True)
    status = Column(
        String(32),
        nullable=False,
        default=InvitationStatus.PENDING.value,
        server_default=text(f"'{InvitationStatus.PENDING.value}'"),
    )
    expires_at = Column(DateTime(timezone=True), nullable=False)
    accepted_at = Column(DateTime(timezone=True), nullable=True)

    __table_args__ = (
        enum_check("status", InvitationStatus),
        CheckConstraint(
            f"(project_id IS NULL AND role IN ({_ORG_INVITE_ROLES})) "
            f"OR (project_id IS NOT NULL AND role IN ({_PROJECT_INVITE_ROLES}))",
            name="role_matches_scope",
        ),
        CheckConstraint(
            "(status = 'accepted' AND accepted_at IS NOT NULL) "
            "OR (status <> 'accepted' AND accepted_at IS NULL)",
            name="accepted_at_matches_status",
        ),
        ForeignKeyConstraint(
            ["project_id", "organization_id"],
            ["projects.id", "projects.organization_id"],
            name="fk_invitations_project_organization",
            ondelete="RESTRICT",
        ),
        Index("ix_invitations_organization_id", "organization_id"),
        Index("ix_invitations_project_id", "project_id"),
        Index("ix_invitations_invited_by", "invited_by"),
        Index("ix_invitations_email", "email"),
        Index(
            "uq_invitations_pending_org_email",
            "organization_id",
            "email",
            unique=True,
            postgresql_where=text("project_id IS NULL AND status = 'pending'"),
        ),
        Index(
            "uq_invitations_pending_project_email",
            "project_id",
            "email",
            unique=True,
            postgresql_where=text("project_id IS NOT NULL AND status = 'pending'"),
        ),
    )
