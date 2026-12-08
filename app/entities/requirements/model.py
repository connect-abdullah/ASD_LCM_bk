from sqlalchemy import CheckConstraint, Column, DateTime, Index, Integer, Numeric, String, Text, UniqueConstraint

from app.db.base import Base, BaseModel
from app.db.columns import enum_check, uuid_fk
from app.entities.enums import AssessmentStatus, PrdStatus, RequirementPriority, RequirementType


class PrdDocument(Base, BaseModel):
    """Uploaded PRD and its (project-wide) version history."""

    __tablename__ = "prd_documents"

    project_id = uuid_fk("projects.id")
    name = Column(String(255), nullable=False)
    version = Column(Integer, nullable=False)
    file_url = Column(Text, nullable=False)
    content_hash = Column(String(128), nullable=False)
    uploaded_by = uuid_fk("users.id")
    status = Column(String(32), nullable=False)

    __table_args__ = (
        UniqueConstraint("project_id", "version"),
        CheckConstraint("version > 0", name="version_positive"),
        enum_check("status", PrdStatus),
        Index("ix_prd_documents_uploaded_by", "uploaded_by"),
    )


class Requirement(Base, BaseModel):
    """Reviewable requirement extracted from a PRD.

    Users correct content in place; `id` and (`prd_document_id`, `requirement_key`)
    stay stable so assessments keep pointing at the same requirement.
    """

    __tablename__ = "requirements"

    prd_document_id = uuid_fk("prd_documents.id")
    requirement_key = Column(String(100), nullable=False)
    title = Column(String(500), nullable=False)
    description = Column(Text, nullable=False)
    requirement_type = Column(String(32), nullable=False)
    priority = Column(String(32), nullable=True)

    __table_args__ = (
        UniqueConstraint("prd_document_id", "requirement_key"),
        enum_check("requirement_type", RequirementType),
        CheckConstraint(
            "priority IS NULL OR priority IN ("
            + ", ".join(f"'{p.value}'" for p in RequirementPriority)
            + ")",
            name="priority_valid",
        ),
    )


class RequirementAssessment(Base, BaseModel):
    """Assessment of one requirement in one analysis run (history is retained)."""

    __tablename__ = "requirement_assessments"

    requirement_id = uuid_fk("requirements.id")
    analysis_run_id = uuid_fk("analysis_runs.id")
    status = Column(String(32), nullable=False)
    explanation = Column(Text, nullable=True)
    confidence = Column(Numeric(5, 4), nullable=True)
    assessed_at = Column(DateTime(timezone=True), nullable=False)

    __table_args__ = (
        UniqueConstraint("requirement_id", "analysis_run_id"),
        CheckConstraint(
            "confidence IS NULL OR (confidence >= 0 AND confidence <= 1)",
            name="confidence_range",
        ),
        enum_check("status", AssessmentStatus),
        Index("ix_requirement_assessments_analysis_run_id_status", "analysis_run_id", "status"),
    )


class AssessmentEvidence(Base, BaseModel):
    """Many-to-many: requirement assessments <-> supporting evidence."""

    __tablename__ = "assessment_evidence"

    assessment_id = uuid_fk("requirement_assessments.id")
    evidence_id = uuid_fk("evidence.id")

    __table_args__ = (
        UniqueConstraint("assessment_id", "evidence_id"),
        Index("ix_assessment_evidence_evidence_id", "evidence_id"),
    )
