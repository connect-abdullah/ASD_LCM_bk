from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import AliasChoices, BaseModel, ConfigDict, Field

from app.core.schema import TimestampedRead
from app.entities.enums import ReportFormat, ReportStatus, ReportType, TestStatus, TestType


# --------------------------------------------------------------------------- #
# test_results
# --------------------------------------------------------------------------- #
class TestResultBase(BaseModel):
    __test__ = False  # not a pytest class

    test_name: str = Field(min_length=1, max_length=500)
    test_type: TestType
    status: TestStatus
    duration_ms: int | None = Field(default=None, ge=0)
    output: str | None = None  # sanitize secrets before persistence
    executed_at: datetime | None = None


class TestResultCreate(TestResultBase):
    analysis_run_id: UUID
    repository_id: UUID


class TestResultUpdate(BaseModel):
    __test__ = False

    status: TestStatus | None = None
    duration_ms: int | None = Field(default=None, ge=0)
    output: str | None = None
    executed_at: datetime | None = None


class TestResultRead(TestResultBase, TimestampedRead):
    analysis_run_id: UUID
    repository_id: UUID


# --------------------------------------------------------------------------- #
# reports
# --------------------------------------------------------------------------- #
class ReportBase(BaseModel):
    report_type: ReportType
    file_url: str = Field(min_length=1)
    format: ReportFormat
    status: ReportStatus = ReportStatus.PENDING
    generated_at: datetime | None = None


class ReportCreate(ReportBase):
    analysis_run_id: UUID


class ReportUpdate(BaseModel):
    file_url: str | None = Field(default=None, min_length=1)
    status: ReportStatus | None = None
    generated_at: datetime | None = None


class ReportRead(ReportBase, TimestampedRead):
    analysis_run_id: UUID
    generated_by: UUID | None = None


# --------------------------------------------------------------------------- #
# audit_logs (append-only: no Update schema)
# --------------------------------------------------------------------------- #
class AuditLogBase(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    action: str = Field(min_length=1, max_length=150)
    resource_type: str = Field(min_length=1, max_length=150)
    resource_id: UUID | None = None
    # Never put secrets or source content here. The ORM attribute is `metadata_`
    # (`metadata` is reserved by SQLAlchemy); the DB column and API field are `metadata`.
    metadata: dict[str, Any] = Field(
        default_factory=dict,
        # `metadata_` must come first: on ORM objects `metadata` is SQLAlchemy's MetaData.
        validation_alias=AliasChoices("metadata_", "metadata"),
    )


class AuditLogCreate(AuditLogBase):
    organization_id: UUID
    project_id: UUID | None = None
    user_id: UUID | None = None


class AuditLogRead(AuditLogBase, TimestampedRead):
    organization_id: UUID
    project_id: UUID | None = None
    user_id: UUID | None = None
