from sqlalchemy import BigInteger, CheckConstraint, Column, DateTime, Index, String, Text
from sqlalchemy.dialects.postgresql import UUID

from app.db.base import Base, BaseModel
from app.db.columns import enum_check, jsonb_object, uuid_fk
from app.entities.enums import ReportFormat, ReportStatus, ReportType, TestStatus, TestType


class TestResult(Base, BaseModel):
    """Test outcome/evidence associated with an analysis run (no isolated execution in MVP)."""

    __tablename__ = "test_results"
    __test__ = False  # not a pytest class

    analysis_run_id = uuid_fk("analysis_runs.id")
    repository_id = uuid_fk("repositories.id")
    test_name = Column(String(500), nullable=False)
    test_type = Column(String(32), nullable=False)
    status = Column(String(32), nullable=False)
    duration_ms = Column(BigInteger, nullable=True)
    output = Column(Text, nullable=True, comment="Secrets must be sanitized before persistence.")
    executed_at = Column(DateTime(timezone=True), nullable=True)

    __table_args__ = (
        CheckConstraint("duration_ms IS NULL OR duration_ms >= 0", name="duration_ms_non_negative"),
        enum_check("test_type", TestType),
        enum_check("status", TestStatus),
        Index("ix_test_results_analysis_run_id", "analysis_run_id"),
        Index("ix_test_results_repository_id", "repository_id"),
    )


class Report(Base, BaseModel):
    """Generated report artifact for one analysis run."""

    __tablename__ = "reports"

    analysis_run_id = uuid_fk("analysis_runs.id")
    generated_by = uuid_fk("users.id", nullable=True)
    report_type = Column(String(32), nullable=False)
    file_url = Column(Text, nullable=False)
    format = Column(String(16), nullable=False)
    status = Column(String(32), nullable=False)
    generated_at = Column(DateTime(timezone=True), nullable=True)

    __table_args__ = (
        enum_check("report_type", ReportType),
        enum_check("format", ReportFormat),
        enum_check("status", ReportStatus),
        Index("ix_reports_analysis_run_id", "analysis_run_id"),
        Index("ix_reports_generated_by", "generated_by"),
    )


class AuditLog(Base, BaseModel):
    """Append-only record of important actions. Never log secrets or source content."""

    __tablename__ = "audit_logs"

    organization_id = uuid_fk("organizations.id")
    project_id = uuid_fk("projects.id", nullable=True)
    user_id = uuid_fk("users.id", nullable=True)
    action = Column(String(150), nullable=False)
    resource_type = Column(String(150), nullable=False)
    # Polymorphic reference (depends on resource_type) so deliberately NOT a FK.
    resource_id = Column(UUID(as_uuid=True), nullable=True)
    # Python attribute is `metadata_` because `metadata` is reserved by SQLAlchemy.
    metadata_ = jsonb_object("metadata")

    __table_args__ = (
        Index("ix_audit_logs_organization_id_created_at", "organization_id", "created_at"),
        Index("ix_audit_logs_project_id_created_at", "project_id", "created_at"),
        Index("ix_audit_logs_user_id", "user_id"),
        Index("ix_audit_logs_resource_type_resource_id", "resource_type", "resource_id"),
    )
