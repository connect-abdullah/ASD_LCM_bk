"""Initial MVP schema (organizations, projects, repositories, analysis, PRD, reports, audit).

Creates the 22 confirmed MVP core tables. The conditional DI-dependent tables
(code_symbols, code_relationships, requirement_embeddings) and the Future V1
tables are intentionally NOT created. See docs/database/README.md.

Conventions
- Every table has id (UUID PK, gen_random_uuid()), created_at, updated_at (timestamptz).
- updated_at is maintained by a BEFORE UPDATE trigger (set_updated_at()).
- Enumerations are VARCHAR + CHECK constraints (not PostgreSQL native enums).
- Every FK is ON DELETE RESTRICT: nothing is cascade-deleted, so analysis,
  finding, assessment and audit history is preserved until a retention policy
  is defined.
- All constraint names are explicit and match app/db/base.py NAMING_CONVENTION.

Revision ID: 0001_initial_mvp_schema
Revises:
Create Date: 2026-12-03
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "0001_initial_mvp_schema"
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


# --------------------------------------------------------------------------- #
# Helpers (local on purpose: a migration must not depend on app code that may
# change later).
# --------------------------------------------------------------------------- #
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


def _confidence_ck(table: str) -> sa.CheckConstraint:
    return _ck(table, "confidence_range", "confidence IS NULL OR (confidence >= 0 AND confidence <= 1)")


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


# Allowed values (snapshot of app/entities/enums.py at the time of this migration).
EXECUTION_STATUS = ("pending", "running", "completed", "failed", "cancelled")
SEVERITY = ("info", "low", "medium", "high", "critical")


def upgrade() -> None:
    op.execute(
        """
        CREATE OR REPLACE FUNCTION set_updated_at() RETURNS trigger AS $$
        BEGIN
            NEW.updated_at = now();
            RETURN NEW;
        END;
        $$ LANGUAGE plpgsql
        """
    )

    # ------------------------------------------------------------------ #
    # A. Organization and access management
    # ------------------------------------------------------------------ #
    t = "organizations"
    _create(
        t,
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("slug", sa.String(120), nullable=False),
        _uq(t, "slug"),
    )

    t = "users"
    _create(
        t,
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("email", sa.String(320), nullable=False),
        sa.Column("password_hash", sa.Text(), nullable=True),
        _uq(t, "email"),
    )

    t = "organization_members"
    _create(
        t,
        _uuid("organization_id"),
        _uuid("user_id"),
        sa.Column("role", sa.String(32), nullable=False),
        _fk(t, "organization_id", "organizations"),
        _fk(t, "user_id", "users"),
        _uq(t, "organization_id", "user_id"),
        _in(t, "role", ("admin",)),
    )
    _index("ix_organization_members_user_id", t, "user_id")

    t = "projects"
    _create(
        t,
        _uuid("organization_id"),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("status", sa.String(32), nullable=False),
        _uuid("created_by"),
        _fk(t, "organization_id", "organizations"),
        _fk(t, "created_by", "users"),
        _in(t, "status", ("active", "archived")),
    )
    _index("ix_projects_organization_id", t, "organization_id")
    _index("ix_projects_created_by", t, "created_by")

    t = "project_members"
    _create(
        t,
        _uuid("project_id"),
        _uuid("user_id"),
        sa.Column("role", sa.String(32), nullable=False),
        _fk(t, "project_id", "projects"),
        _fk(t, "user_id", "users"),
        _uq(t, "project_id", "user_id"),
        _in(t, "role", ("project_manager", "qa", "developer")),
    )
    _index("ix_project_members_user_id", t, "user_id")

    # ------------------------------------------------------------------ #
    # B. Repository management
    # ------------------------------------------------------------------ #
    t = "repository_connections"
    _create(
        t,
        _uuid("organization_id"),
        sa.Column("provider", sa.String(32), nullable=False),
        sa.Column("external_account_id", sa.String(255), nullable=False),
        sa.Column(
            "credentials_reference",
            sa.Text(),
            nullable=False,
            comment="Reference to a secret manager/vault entry. Never plaintext credentials.",
        ),
        sa.Column("status", sa.String(32), nullable=False),
        _fk(t, "organization_id", "organizations"),
        _uq(
            t,
            "organization_id",
            "provider",
            "external_account_id",
            name="uq_repository_connections_org_provider_account",
        ),
        _in(t, "provider", ("azure_devops", "github")),
        _in(t, "status", ("active", "revoked", "error")),
    )

    t = "repositories"
    _create(
        t,
        _uuid("project_id"),
        _uuid("connection_id"),
        sa.Column("external_repository_id", sa.String(255), nullable=False),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("remote_url", sa.Text(), nullable=False),
        sa.Column("default_branch", sa.String(255), nullable=True),
        _fk(t, "project_id", "projects"),
        _fk(t, "connection_id", "repository_connections"),
        _uq(t, "connection_id", "external_repository_id"),
    )
    _index("ix_repositories_project_id", t, "project_id")

    # ------------------------------------------------------------------ #
    # C. Analysis lifecycle
    # ------------------------------------------------------------------ #
    t = "analysis_runs"
    _create(
        t,
        _uuid("project_id"),
        _uuid("triggered_by"),
        sa.Column("status", sa.String(32), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        _fk(t, "project_id", "projects"),
        _fk(t, "triggered_by", "users"),
        _in(t, "status", EXECUTION_STATUS),
    )
    _index("ix_analysis_runs_project_id_created_at", t, "project_id", "created_at")
    _index("ix_analysis_runs_status", t, "status")
    _index("ix_analysis_runs_triggered_by", t, "triggered_by")

    t = "analysis_run_repositories"
    _create(
        t,
        _uuid("analysis_run_id"),
        _uuid("repository_id"),
        sa.Column("commit_hash", sa.String(255), nullable=False),
        sa.Column("branch", sa.String(255), nullable=True),
        sa.Column("status", sa.String(32), nullable=False),
        _fk(t, "analysis_run_id", "analysis_runs"),
        _fk(t, "repository_id", "repositories"),
        _uq(t, "analysis_run_id", "repository_id"),
        _in(t, "status", EXECUTION_STATUS),
    )
    _index("ix_analysis_run_repositories_repository_id", t, "repository_id")

    t = "analysis_attempts"
    _create(
        t,
        _uuid("analysis_run_id"),
        sa.Column("attempt_number", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(32), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        _fk(t, "analysis_run_id", "analysis_runs"),
        _uq(t, "analysis_run_id", "attempt_number"),
        _ck(t, "attempt_number_positive", "attempt_number > 0"),
        _in(t, "status", EXECUTION_STATUS),
    )

    t = "analysis_stages"
    _create(
        t,
        _uuid("attempt_id"),
        sa.Column("stage_name", sa.String(100), nullable=False),
        sa.Column("status", sa.String(32), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        _fk(t, "attempt_id", "analysis_attempts"),
        _uq(t, "attempt_id", "stage_name"),
        _in(t, "status", EXECUTION_STATUS),
    )

    # ------------------------------------------------------------------ #
    # D. Code analysis results
    # ------------------------------------------------------------------ #
    t = "analysis_files"
    _create(
        t,
        _uuid("analysis_run_repository_id"),
        sa.Column("file_path", sa.Text(), nullable=False),
        sa.Column("language", sa.String(80), nullable=True),
        sa.Column("file_hash", sa.String(128), nullable=True),
        sa.Column("status", sa.String(32), nullable=False),
        sa.Column("skip_reason", sa.Text(), nullable=True),
        _fk(t, "analysis_run_repository_id", "analysis_run_repositories", name="fk_analysis_files_run_repository_id"),
        _uq(t, "analysis_run_repository_id", "file_path"),
        _in(t, "status", ("analyzed", "skipped", "failed")),
    )

    t = "findings"
    _create(
        t,
        _uuid("analysis_run_id"),
        _uuid("analysis_file_id", nullable=True),
        sa.Column("category", sa.String(32), nullable=False),
        sa.Column("title", sa.String(500), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("severity", sa.String(32), nullable=False),
        sa.Column("confidence", sa.Numeric(5, 4), nullable=True),
        sa.Column("status", sa.String(32), nullable=False),
        sa.Column("fingerprint", sa.String(255), nullable=False),
        _fk(t, "analysis_run_id", "analysis_runs"),
        _fk(t, "analysis_file_id", "analysis_files"),
        _uq(t, "analysis_run_id", "fingerprint"),
        _confidence_ck(t),
        _in(t, "category", ("code_quality", "security", "dependency")),
        _in(t, "severity", SEVERITY),
        _in(t, "status", ("open", "confirmed", "false_positive", "resolved")),
    )
    _index("ix_findings_analysis_run_id_severity", t, "analysis_run_id", "severity")
    _index("ix_findings_analysis_file_id", t, "analysis_file_id")

    t = "evidence"
    _create(
        t,
        _uuid("analysis_run_repository_id"),
        _uuid("analysis_file_id", nullable=True),
        sa.Column("evidence_type", sa.String(32), nullable=False),
        sa.Column("line_start", sa.Integer(), nullable=True),
        sa.Column("line_end", sa.Integer(), nullable=True),
        sa.Column("excerpt", sa.Text(), nullable=True, comment="Secrets must be redacted before persistence."),
        sa.Column(
            "reference_metadata",
            postgresql.JSONB(),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        _fk(t, "analysis_run_repository_id", "analysis_run_repositories", name="fk_evidence_run_repository_id"),
        _fk(t, "analysis_file_id", "analysis_files"),
        _ck(t, "line_start_positive", "line_start IS NULL OR line_start > 0"),
        _ck(t, "line_end_after_start", "line_end IS NULL OR line_start IS NULL OR line_end >= line_start"),
        _in(t, "evidence_type", ("code_snippet", "file_reference", "dependency_manifest", "test_output")),
    )
    _index("ix_evidence_analysis_run_repository_id", t, "analysis_run_repository_id")
    _index("ix_evidence_analysis_file_id", t, "analysis_file_id")

    t = "finding_evidence"
    _create(
        t,
        _uuid("finding_id"),
        _uuid("evidence_id"),
        _fk(t, "finding_id", "findings"),
        _fk(t, "evidence_id", "evidence"),
        _uq(t, "finding_id", "evidence_id"),
    )
    _index("ix_finding_evidence_evidence_id", t, "evidence_id")

    # ------------------------------------------------------------------ #
    # E. PRD and requirement tracking
    # ------------------------------------------------------------------ #
    t = "prd_documents"
    _create(
        t,
        _uuid("project_id"),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("file_url", sa.Text(), nullable=False),
        sa.Column("content_hash", sa.String(128), nullable=False),
        _uuid("uploaded_by"),
        sa.Column("status", sa.String(32), nullable=False),
        _fk(t, "project_id", "projects"),
        _fk(t, "uploaded_by", "users"),
        _uq(t, "project_id", "version"),
        _ck(t, "version_positive", "version > 0"),
        _in(t, "status", ("uploaded", "extracting", "extracted", "failed")),
    )
    _index("ix_prd_documents_uploaded_by", t, "uploaded_by")

    t = "requirements"
    _create(
        t,
        _uuid("prd_document_id"),
        sa.Column("requirement_key", sa.String(100), nullable=False),
        sa.Column("title", sa.String(500), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("requirement_type", sa.String(32), nullable=False),
        sa.Column("priority", sa.String(32), nullable=True),
        _fk(t, "prd_document_id", "prd_documents"),
        _uq(t, "prd_document_id", "requirement_key"),
        _in(t, "requirement_type", ("functional", "non_functional", "constraint")),
        _in(t, "priority", ("low", "medium", "high", "critical"), nullable=True),
    )

    t = "requirement_assessments"
    _create(
        t,
        _uuid("requirement_id"),
        _uuid("analysis_run_id"),
        sa.Column("status", sa.String(32), nullable=False),
        sa.Column("explanation", sa.Text(), nullable=True),
        sa.Column("confidence", sa.Numeric(5, 4), nullable=True),
        sa.Column("assessed_at", sa.DateTime(timezone=True), nullable=False),
        _fk(t, "requirement_id", "requirements"),
        _fk(t, "analysis_run_id", "analysis_runs"),
        _uq(t, "requirement_id", "analysis_run_id"),
        _confidence_ck(t),
        _in(t, "status", ("implemented", "partial", "missing", "unverified")),
    )
    _index("ix_requirement_assessments_analysis_run_id_status", t, "analysis_run_id", "status")

    t = "assessment_evidence"
    _create(
        t,
        _uuid("assessment_id"),
        _uuid("evidence_id"),
        _fk(t, "assessment_id", "requirement_assessments"),
        _fk(t, "evidence_id", "evidence"),
        _uq(t, "assessment_id", "evidence_id"),
    )
    _index("ix_assessment_evidence_evidence_id", t, "evidence_id")

    # ------------------------------------------------------------------ #
    # F. Testing, reports and audit
    # ------------------------------------------------------------------ #
    t = "test_results"
    _create(
        t,
        _uuid("analysis_run_id"),
        _uuid("repository_id"),
        sa.Column("test_name", sa.String(500), nullable=False),
        sa.Column("test_type", sa.String(32), nullable=False),
        sa.Column("status", sa.String(32), nullable=False),
        sa.Column("duration_ms", sa.BigInteger(), nullable=True),
        sa.Column("output", sa.Text(), nullable=True, comment="Secrets must be sanitized before persistence."),
        sa.Column("executed_at", sa.DateTime(timezone=True), nullable=True),
        _fk(t, "analysis_run_id", "analysis_runs"),
        _fk(t, "repository_id", "repositories"),
        _ck(t, "duration_ms_non_negative", "duration_ms IS NULL OR duration_ms >= 0"),
        _in(t, "test_type", ("unit", "integration", "e2e", "manual")),
        _in(t, "status", ("passed", "failed", "skipped", "error")),
    )
    _index("ix_test_results_analysis_run_id", t, "analysis_run_id")
    _index("ix_test_results_repository_id", t, "repository_id")

    t = "reports"
    _create(
        t,
        _uuid("analysis_run_id"),
        _uuid("generated_by", nullable=True),
        sa.Column("report_type", sa.String(32), nullable=False),
        sa.Column("file_url", sa.Text(), nullable=False),
        sa.Column("format", sa.String(16), nullable=False),
        sa.Column("status", sa.String(32), nullable=False),
        sa.Column("generated_at", sa.DateTime(timezone=True), nullable=True),
        _fk(t, "analysis_run_id", "analysis_runs"),
        _fk(t, "generated_by", "users"),
        _in(t, "report_type", ("full_analysis", "requirement_coverage", "security")),
        _in(t, "format", ("pdf", "html", "json")),
        _in(t, "status", ("pending", "generating", "completed", "failed")),
    )
    _index("ix_reports_analysis_run_id", t, "analysis_run_id")
    _index("ix_reports_generated_by", t, "generated_by")

    t = "audit_logs"
    _create(
        t,
        _uuid("organization_id"),
        _uuid("project_id", nullable=True),
        _uuid("user_id", nullable=True),
        sa.Column("action", sa.String(150), nullable=False),
        sa.Column("resource_type", sa.String(150), nullable=False),
        # Polymorphic reference (depends on resource_type); intentionally not a FK.
        _uuid("resource_id", nullable=True),
        sa.Column("metadata", postgresql.JSONB(), server_default=sa.text("'{}'::jsonb"), nullable=False),
        _fk(t, "organization_id", "organizations"),
        _fk(t, "project_id", "projects"),
        _fk(t, "user_id", "users"),
    )
    _index("ix_audit_logs_organization_id_created_at", t, "organization_id", "created_at")
    _index("ix_audit_logs_project_id_created_at", t, "project_id", "created_at")
    _index("ix_audit_logs_user_id", t, "user_id")
    _index("ix_audit_logs_resource_type_resource_id", t, "resource_type", "resource_id")


def downgrade() -> None:
    # Reverse dependency order. Dropping a table drops its indexes and trigger.
    for table in (
        "audit_logs",
        "reports",
        "test_results",
        "assessment_evidence",
        "requirement_assessments",
        "requirements",
        "prd_documents",
        "finding_evidence",
        "evidence",
        "findings",
        "analysis_files",
        "analysis_stages",
        "analysis_attempts",
        "analysis_run_repositories",
        "analysis_runs",
        "repositories",
        "repository_connections",
        "project_members",
        "projects",
        "organization_members",
        "users",
        "organizations",
    ):
        op.drop_table(table)
    op.execute("DROP FUNCTION IF EXISTS set_updated_at()")
