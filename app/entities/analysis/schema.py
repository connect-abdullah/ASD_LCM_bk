from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field, model_validator

from app.core.schema import TimestampedRead
from app.entities.enums import (
    AnalysisFileStatus,
    EvidenceType,
    ExecutionStatus,
    FindingCategory,
    FindingStatus,
    Severity,
)


# --------------------------------------------------------------------------- #
# analysis_runs
# --------------------------------------------------------------------------- #
class AnalysisRunBase(BaseModel):
    status: ExecutionStatus = ExecutionStatus.PENDING
    started_at: datetime | None = None
    completed_at: datetime | None = None


class AnalysisRunCreate(AnalysisRunBase):
    project_id: UUID


class AnalysisRunUpdate(BaseModel):
    status: ExecutionStatus | None = None
    started_at: datetime | None = None
    completed_at: datetime | None = None


class AnalysisRunRead(AnalysisRunBase, TimestampedRead):
    project_id: UUID
    triggered_by: UUID  # set by the service from the authenticated user


# --------------------------------------------------------------------------- #
# analysis_run_repositories
# --------------------------------------------------------------------------- #
class AnalysisRunRepositoryBase(BaseModel):
    commit_hash: str = Field(min_length=1, max_length=255)
    branch: str | None = Field(default=None, max_length=255)
    status: ExecutionStatus = ExecutionStatus.PENDING


class AnalysisRunRepositoryCreate(AnalysisRunRepositoryBase):
    analysis_run_id: UUID
    repository_id: UUID


class AnalysisRunRepositoryUpdate(BaseModel):
    """`commit_hash` is immutable: it records the exact analyzed revision."""

    branch: str | None = Field(default=None, max_length=255)
    status: ExecutionStatus | None = None


class AnalysisRunRepositoryRead(AnalysisRunRepositoryBase, TimestampedRead):
    analysis_run_id: UUID
    repository_id: UUID


# --------------------------------------------------------------------------- #
# analysis_attempts
# --------------------------------------------------------------------------- #
class AnalysisAttemptBase(BaseModel):
    status: ExecutionStatus = ExecutionStatus.PENDING
    started_at: datetime | None = None
    completed_at: datetime | None = None
    error_message: str | None = None


class AnalysisAttemptCreate(AnalysisAttemptBase):
    analysis_run_id: UUID
    attempt_number: int = Field(gt=0)


class AnalysisAttemptUpdate(BaseModel):
    status: ExecutionStatus | None = None
    started_at: datetime | None = None
    completed_at: datetime | None = None
    error_message: str | None = None


class AnalysisAttemptRead(AnalysisAttemptBase, TimestampedRead):
    analysis_run_id: UUID
    attempt_number: int


# --------------------------------------------------------------------------- #
# analysis_stages
# --------------------------------------------------------------------------- #
class AnalysisStageBase(BaseModel):
    stage_name: str = Field(min_length=1, max_length=100)
    status: ExecutionStatus = ExecutionStatus.PENDING
    started_at: datetime | None = None
    completed_at: datetime | None = None
    error_message: str | None = None


class AnalysisStageCreate(AnalysisStageBase):
    attempt_id: UUID


class AnalysisStageUpdate(BaseModel):
    status: ExecutionStatus | None = None
    started_at: datetime | None = None
    completed_at: datetime | None = None
    error_message: str | None = None


class AnalysisStageRead(AnalysisStageBase, TimestampedRead):
    attempt_id: UUID


# --------------------------------------------------------------------------- #
# analysis_files
# --------------------------------------------------------------------------- #
class AnalysisFileBase(BaseModel):
    file_path: str = Field(min_length=1)
    language: str | None = Field(default=None, max_length=80)
    file_hash: str | None = Field(default=None, max_length=128)
    status: AnalysisFileStatus
    skip_reason: str | None = None


class AnalysisFileCreate(AnalysisFileBase):
    analysis_run_repository_id: UUID


class AnalysisFileUpdate(BaseModel):
    language: str | None = Field(default=None, max_length=80)
    file_hash: str | None = Field(default=None, max_length=128)
    status: AnalysisFileStatus | None = None
    skip_reason: str | None = None


class AnalysisFileRead(AnalysisFileBase, TimestampedRead):
    analysis_run_repository_id: UUID


# --------------------------------------------------------------------------- #
# findings
# --------------------------------------------------------------------------- #
class FindingBase(BaseModel):
    category: FindingCategory
    title: str = Field(min_length=1, max_length=500)
    description: str = Field(min_length=1)
    severity: Severity
    confidence: float | None = Field(default=None, ge=0, le=1)
    status: FindingStatus = FindingStatus.OPEN
    # Deterministic identifier within a run; makes persistence idempotent.
    fingerprint: str = Field(min_length=1, max_length=255)


class FindingCreate(FindingBase):
    analysis_run_id: UUID
    analysis_file_id: UUID | None = None


class FindingUpdate(BaseModel):
    """`fingerprint`, run and file are immutable; review status and wording may change."""

    title: str | None = Field(default=None, min_length=1, max_length=500)
    description: str | None = Field(default=None, min_length=1)
    severity: Severity | None = None
    confidence: float | None = Field(default=None, ge=0, le=1)
    status: FindingStatus | None = None


class FindingRead(FindingBase, TimestampedRead):
    analysis_run_id: UUID
    analysis_file_id: UUID | None = None


# --------------------------------------------------------------------------- #
# evidence (immutable once written: no Update schema)
# --------------------------------------------------------------------------- #
class EvidenceBase(BaseModel):
    evidence_type: EvidenceType
    line_start: int | None = Field(default=None, gt=0)
    line_end: int | None = Field(default=None, gt=0)
    excerpt: str | None = None  # redact secrets before persistence
    reference_metadata: dict[str, Any] = Field(default_factory=dict)

    @model_validator(mode="after")
    def _line_range(self) -> "EvidenceBase":
        if self.line_start is not None and self.line_end is not None and self.line_end < self.line_start:
            raise ValueError("line_end must be >= line_start")
        return self


class EvidenceCreate(EvidenceBase):
    analysis_run_repository_id: UUID
    analysis_file_id: UUID | None = None


class EvidenceRead(EvidenceBase, TimestampedRead):
    analysis_run_repository_id: UUID
    analysis_file_id: UUID | None = None


# --------------------------------------------------------------------------- #
# finding_evidence (association: no Update schema)
# --------------------------------------------------------------------------- #
class FindingEvidenceBase(BaseModel):
    finding_id: UUID
    evidence_id: UUID


class FindingEvidenceCreate(FindingEvidenceBase):
    pass


class FindingEvidenceRead(FindingEvidenceBase, TimestampedRead):
    pass
