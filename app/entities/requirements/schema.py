from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field

from app.core.schema import TimestampedRead
from app.entities.enums import AssessmentStatus, PrdStatus, RequirementPriority, RequirementType


# --------------------------------------------------------------------------- #
# prd_documents
# --------------------------------------------------------------------------- #
class PrdDocumentBase(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    version: int = Field(gt=0)
    file_url: str = Field(min_length=1)
    content_hash: str = Field(min_length=1, max_length=128)
    status: PrdStatus = PrdStatus.UPLOADED


class PrdDocumentCreate(PrdDocumentBase):
    project_id: UUID


class PrdDocumentUpdate(BaseModel):
    """A new document revision is a new row/version; only name and status change in place."""

    name: str | None = Field(default=None, min_length=1, max_length=255)
    status: PrdStatus | None = None


class PrdDocumentRead(PrdDocumentBase, TimestampedRead):
    project_id: UUID
    uploaded_by: UUID  # set by the service from the authenticated user


# --------------------------------------------------------------------------- #
# requirements
# --------------------------------------------------------------------------- #
class RequirementBase(BaseModel):
    requirement_key: str = Field(min_length=1, max_length=100)
    title: str = Field(min_length=1, max_length=500)
    description: str = Field(min_length=1)
    requirement_type: RequirementType
    priority: RequirementPriority | None = None


class RequirementCreate(RequirementBase):
    prd_document_id: UUID


class RequirementUpdate(BaseModel):
    """User corrections. `requirement_key` and the source PRD stay fixed (stable identity)."""

    title: str | None = Field(default=None, min_length=1, max_length=500)
    description: str | None = Field(default=None, min_length=1)
    requirement_type: RequirementType | None = None
    priority: RequirementPriority | None = None


class RequirementRead(RequirementBase, TimestampedRead):
    prd_document_id: UUID


# --------------------------------------------------------------------------- #
# requirement_assessments
# --------------------------------------------------------------------------- #
class RequirementAssessmentBase(BaseModel):
    status: AssessmentStatus
    explanation: str | None = None
    confidence: float | None = Field(default=None, ge=0, le=1)
    assessed_at: datetime


class RequirementAssessmentCreate(RequirementAssessmentBase):
    requirement_id: UUID
    analysis_run_id: UUID


class RequirementAssessmentUpdate(BaseModel):
    status: AssessmentStatus | None = None
    explanation: str | None = None
    confidence: float | None = Field(default=None, ge=0, le=1)
    assessed_at: datetime | None = None


class RequirementAssessmentRead(RequirementAssessmentBase, TimestampedRead):
    requirement_id: UUID
    analysis_run_id: UUID


# --------------------------------------------------------------------------- #
# assessment_evidence (association: no Update schema)
# --------------------------------------------------------------------------- #
class AssessmentEvidenceBase(BaseModel):
    assessment_id: UUID
    evidence_id: UUID


class AssessmentEvidenceCreate(AssessmentEvidenceBase):
    pass


class AssessmentEvidenceRead(AssessmentEvidenceBase, TimestampedRead):
    pass
