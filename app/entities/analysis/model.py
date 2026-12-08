from sqlalchemy import (
    CheckConstraint,
    Column,
    DateTime,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)

from app.db.base import Base, BaseModel
from app.db.columns import enum_check, jsonb_object, uuid_fk
from app.entities.enums import (
    AnalysisFileStatus,
    EvidenceType,
    ExecutionStatus,
    FindingCategory,
    FindingStatus,
    Severity,
)


class AnalysisRun(Base, BaseModel):
    """One logical request to analyze a project. Never overwritten or deleted."""

    __tablename__ = "analysis_runs"

    project_id = uuid_fk("projects.id")
    triggered_by = uuid_fk("users.id")
    status = Column(String(32), nullable=False)
    started_at = Column(DateTime(timezone=True), nullable=True)
    completed_at = Column(DateTime(timezone=True), nullable=True)

    __table_args__ = (
        enum_check("status", ExecutionStatus),
        Index("ix_analysis_runs_project_id_created_at", "project_id", "created_at"),
        Index("ix_analysis_runs_status", "status"),
        Index("ix_analysis_runs_triggered_by", "triggered_by"),
    )


class AnalysisRunRepository(Base, BaseModel):
    """A repository + exact revision (commit) included in a logical run."""

    __tablename__ = "analysis_run_repositories"

    analysis_run_id = uuid_fk("analysis_runs.id")
    repository_id = uuid_fk("repositories.id")
    commit_hash = Column(String(255), nullable=False)
    branch = Column(String(255), nullable=True)
    status = Column(String(32), nullable=False)

    __table_args__ = (
        UniqueConstraint("analysis_run_id", "repository_id"),
        enum_check("status", ExecutionStatus),
        Index("ix_analysis_run_repositories_repository_id", "repository_id"),
    )


class AnalysisAttempt(Base, BaseModel):
    """One execution attempt of a logical run. A retry adds an attempt, not a run."""

    __tablename__ = "analysis_attempts"

    analysis_run_id = uuid_fk("analysis_runs.id")
    attempt_number = Column(Integer, nullable=False)
    status = Column(String(32), nullable=False)
    started_at = Column(DateTime(timezone=True), nullable=True)
    completed_at = Column(DateTime(timezone=True), nullable=True)
    error_message = Column(Text, nullable=True)

    __table_args__ = (
        UniqueConstraint("analysis_run_id", "attempt_number"),
        CheckConstraint("attempt_number > 0", name="attempt_number_positive"),
        enum_check("status", ExecutionStatus),
    )


class AnalysisStage(Base, BaseModel):
    """Progress/failure of a named pipeline stage within one attempt."""

    __tablename__ = "analysis_stages"

    attempt_id = uuid_fk("analysis_attempts.id")
    stage_name = Column(String(100), nullable=False)
    status = Column(String(32), nullable=False)
    started_at = Column(DateTime(timezone=True), nullable=True)
    completed_at = Column(DateTime(timezone=True), nullable=True)
    error_message = Column(Text, nullable=True)

    __table_args__ = (
        UniqueConstraint("attempt_id", "stage_name"),
        enum_check("status", ExecutionStatus),
    )


class AnalysisFile(Base, BaseModel):
    """File inventory (analyzed/skipped/failed) for one repository revision in a run."""

    __tablename__ = "analysis_files"

    analysis_run_repository_id = uuid_fk(
        "analysis_run_repositories.id", name="fk_analysis_files_run_repository_id"
    )
    file_path = Column(Text, nullable=False)
    language = Column(String(80), nullable=True)
    file_hash = Column(String(128), nullable=True)
    status = Column(String(32), nullable=False)
    skip_reason = Column(Text, nullable=True)

    __table_args__ = (
        UniqueConstraint("analysis_run_repository_id", "file_path"),
        enum_check("status", AnalysisFileStatus),
    )


class Finding(Base, BaseModel):
    """Code-quality/security issue detected in a logical run."""

    __tablename__ = "findings"

    analysis_run_id = uuid_fk("analysis_runs.id")
    analysis_file_id = uuid_fk("analysis_files.id", nullable=True)
    category = Column(String(32), nullable=False)
    title = Column(String(500), nullable=False)
    description = Column(Text, nullable=False)
    severity = Column(String(32), nullable=False)
    confidence = Column(Numeric(5, 4), nullable=True)
    status = Column(String(32), nullable=False)
    # Deterministic hash identifying the issue within a run; makes persistence
    # idempotent (a retried attempt cannot insert the same finding twice).
    fingerprint = Column(String(255), nullable=False)

    __table_args__ = (
        UniqueConstraint("analysis_run_id", "fingerprint"),
        CheckConstraint(
            "confidence IS NULL OR (confidence >= 0 AND confidence <= 1)",
            name="confidence_range",
        ),
        enum_check("category", FindingCategory),
        enum_check("severity", Severity),
        enum_check("status", FindingStatus),
        Index("ix_findings_analysis_run_id_severity", "analysis_run_id", "severity"),
        Index("ix_findings_analysis_file_id", "analysis_file_id"),
    )


class Evidence(Base, BaseModel):
    """Verifiable source evidence tied to an exact analyzed repository revision."""

    __tablename__ = "evidence"

    analysis_run_repository_id = uuid_fk(
        "analysis_run_repositories.id", name="fk_evidence_run_repository_id"
    )
    analysis_file_id = uuid_fk("analysis_files.id", nullable=True)
    evidence_type = Column(String(32), nullable=False)
    line_start = Column(Integer, nullable=True)
    line_end = Column(Integer, nullable=True)
    excerpt = Column(Text, nullable=True, comment="Secrets must be redacted before persistence.")
    reference_metadata = jsonb_object()

    __table_args__ = (
        CheckConstraint("line_start IS NULL OR line_start > 0", name="line_start_positive"),
        CheckConstraint(
            "line_end IS NULL OR line_start IS NULL OR line_end >= line_start",
            name="line_end_after_start",
        ),
        enum_check("evidence_type", EvidenceType),
        Index("ix_evidence_analysis_run_repository_id", "analysis_run_repository_id"),
        Index("ix_evidence_analysis_file_id", "analysis_file_id"),
    )


class FindingEvidence(Base, BaseModel):
    """Many-to-many: findings <-> supporting evidence."""

    __tablename__ = "finding_evidence"

    finding_id = uuid_fk("findings.id")
    evidence_id = uuid_fk("evidence.id")

    __table_args__ = (
        UniqueConstraint("finding_id", "evidence_id"),
        Index("ix_finding_evidence_evidence_id", "evidence_id"),
    )
