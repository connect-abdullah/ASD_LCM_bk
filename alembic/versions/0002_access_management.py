"""Access management: platform roles, expanded membership roles, invitations.

- Adds users.platform_role (user | admin | super_admin), default user.
- Expands organization_members.role to owner | admin | viewer.
- Expands project_members.role to admin | developer | project_manager | qa | viewer.
- Adds UniqueConstraint(projects.id, projects.organization_id) for composite FKs.
- Creates unified invitations table for organization- and project-level invites.

Revision ID: 0002_access_management
Revises: 0001_initial_mvp_schema
Create Date: 2026-12-08
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "0002_access_management"
down_revision: Union[str, Sequence[str], None] = "0001_initial_mvp_schema"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _uuid(name: str, nullable: bool = False) -> sa.Column:
    return sa.Column(name, postgresql.UUID(as_uuid=True), nullable=nullable)


def _fk(table: str, column: str, ref_table: str, name: str | None = None) -> sa.ForeignKeyConstraint:
    return sa.ForeignKeyConstraint(
        [column],
        [f"{ref_table}.id"],
        name=op.f(name or f"fk_{table}_{column}_{ref_table}"),
        ondelete="RESTRICT",
    )


def _uq(table: str, *columns: str, name: str | None = None) -> sa.UniqueConstraint:
    return sa.UniqueConstraint(*columns, name=op.f(name or f"uq_{table}_{'_'.join(columns)}"))


def _ck(table: str, name: str, expression: str) -> sa.CheckConstraint:
    return sa.CheckConstraint(expression, name=op.f(f"ck_{table}_{name}"))


def _in(table: str, column: str, values: Sequence[str], nullable: bool = False) -> sa.CheckConstraint:
    quoted = ", ".join(f"'{v}'" for v in values)
    expression = f"{column} IN ({quoted})"
    if nullable:
        expression = f"{column} IS NULL OR {expression}"
    return _ck(table, f"{column}_valid", expression)


def _create(table: str, *elements: sa.schema.SchemaItem) -> None:
    """Create a table with the shared base columns and the updated_at trigger."""
    op.create_table(
        table,
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        *elements,
        sa.PrimaryKeyConstraint("id", name=op.f(f"pk_{table}")),
    )
    op.execute(
        f"CREATE TRIGGER trg_{table}_set_updated_at BEFORE UPDATE ON {table} "
        "FOR EACH ROW EXECUTE FUNCTION set_updated_at()"
    )


def _index(name: str, table: str, *columns: str) -> None:
    op.create_index(op.f(name), table, list(columns), unique=False)


INVITATION_STATUSES = ("pending", "accepted", "expired", "revoked")


def upgrade() -> None:
    # ------------------------------------------------------------------ #
    # users.platform_role
    # ------------------------------------------------------------------ #
    op.add_column(
        "users",
        sa.Column(
            "platform_role",
            sa.String(32),
            nullable=False,
            server_default=sa.text("'user'"),
        ),
    )
    op.create_check_constraint(
        op.f("ck_users_platform_role_valid"),
        "users",
        "platform_role IN ('user', 'admin', 'super_admin')",
    )

    # ------------------------------------------------------------------ #
    # Expand membership role CHECKs (existing values remain valid)
    # ------------------------------------------------------------------ #
    op.drop_constraint(op.f("ck_organization_members_role_valid"), "organization_members", type_="check")
    op.create_check_constraint(
        op.f("ck_organization_members_role_valid"),
        "organization_members",
        "role IN ('owner', 'admin', 'viewer')",
    )

    op.drop_constraint(op.f("ck_project_members_role_valid"), "project_members", type_="check")
    op.create_check_constraint(
        op.f("ck_project_members_role_valid"),
        "project_members",
        "role IN ('admin', 'developer', 'project_manager', 'qa', 'viewer')",
    )

    # ------------------------------------------------------------------ #
    # projects (id, organization_id) unique — enables composite invitation FK
    # ------------------------------------------------------------------ #
    op.create_unique_constraint(
        op.f("uq_projects_id_organization_id"),
        "projects",
        ["id", "organization_id"],
    )

    # ------------------------------------------------------------------ #
    # invitations
    # ------------------------------------------------------------------ #
    t = "invitations"
    _create(
        t,
        _uuid("organization_id"),
        _uuid("project_id", nullable=True),
        sa.Column("email", sa.String(320), nullable=False),
        sa.Column("role", sa.String(32), nullable=False),
        _uuid("invited_by"),
        sa.Column("token_hash", sa.String(128), nullable=False),
        sa.Column(
            "status",
            sa.String(32),
            nullable=False,
            server_default=sa.text("'pending'"),
        ),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("accepted_at", sa.DateTime(timezone=True), nullable=True),
        _fk(t, "organization_id", "organizations"),
        _fk(t, "invited_by", "users"),
        sa.ForeignKeyConstraint(
            ["project_id", "organization_id"],
            ["projects.id", "projects.organization_id"],
            name=op.f("fk_invitations_project_organization"),
            ondelete="RESTRICT",
        ),
        _uq(t, "token_hash"),
        _in(t, "status", INVITATION_STATUSES),
        _ck(
            t,
            "role_matches_scope",
            "(project_id IS NULL AND role IN ('owner', 'admin', 'viewer')) "
            "OR (project_id IS NOT NULL AND role IN "
            "('admin', 'developer', 'project_manager', 'qa', 'viewer'))",
        ),
        _ck(
            t,
            "accepted_at_matches_status",
            "(status = 'accepted' AND accepted_at IS NOT NULL) "
            "OR (status <> 'accepted' AND accepted_at IS NULL)",
        ),
    )
    _index("ix_invitations_organization_id", t, "organization_id")
    _index("ix_invitations_project_id", t, "project_id")
    _index("ix_invitations_invited_by", t, "invited_by")
    _index("ix_invitations_email", t, "email")
    op.create_index(
        "uq_invitations_pending_org_email",
        t,
        ["organization_id", "email"],
        unique=True,
        postgresql_where=sa.text("project_id IS NULL AND status = 'pending'"),
    )
    op.create_index(
        "uq_invitations_pending_project_email",
        t,
        ["project_id", "email"],
        unique=True,
        postgresql_where=sa.text("project_id IS NOT NULL AND status = 'pending'"),
    )


def downgrade() -> None:
    op.drop_table("invitations")

    op.drop_constraint(op.f("uq_projects_id_organization_id"), "projects", type_="unique")

    op.drop_constraint(op.f("ck_project_members_role_valid"), "project_members", type_="check")
    op.create_check_constraint(
        op.f("ck_project_members_role_valid"),
        "project_members",
        "role IN ('project_manager', 'qa', 'developer')",
    )

    op.drop_constraint(op.f("ck_organization_members_role_valid"), "organization_members", type_="check")
    op.create_check_constraint(
        op.f("ck_organization_members_role_valid"),
        "organization_members",
        "role IN ('admin')",
    )

    op.drop_constraint(op.f("ck_users_platform_role_valid"), "users", type_="check")
    op.drop_column("users", "platform_role")
