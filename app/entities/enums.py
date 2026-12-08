"""Allowed values for constrained-string ("enum") columns.

Each class maps to a VARCHAR column guarded by a CHECK constraint
(see `app.db.columns.enum_check`). Values marked "assumed" are not fixed by the
product brief and should be confirmed (see docs/database/README.md).
"""

from enum import Enum


class PlatformRole(str, Enum):
    USER = "user"
    ADMIN = "admin"
    SUPER_ADMIN = "super_admin"


class OrganizationRole(str, Enum):
    OWNER = "owner"
    ADMIN = "admin"
    VIEWER = "viewer"


class ProjectRole(str, Enum):
    ADMIN = "admin"
    DEVELOPER = "developer"
    PROJECT_MANAGER = "project_manager"
    QA = "qa"
    VIEWER = "viewer"


class InvitationStatus(str, Enum):
    PENDING = "pending"
    ACCEPTED = "accepted"
    EXPIRED = "expired"
    REVOKED = "revoked"


class ProjectStatus(str, Enum):  # assumed lifecycle
    ACTIVE = "active"
    ARCHIVED = "archived"


class RepositoryProvider(str, Enum):
    AZURE_DEVOPS = "azure_devops"
    GITHUB = "github"


class ConnectionStatus(str, Enum):  # assumed
    ACTIVE = "active"
    REVOKED = "revoked"
    ERROR = "error"


class ExecutionStatus(str, Enum):
    """Used by analysis runs, run repositories, attempts and stages."""

    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class AnalysisFileStatus(str, Enum):
    ANALYZED = "analyzed"
    SKIPPED = "skipped"
    FAILED = "failed"


class FindingCategory(str, Enum):
    CODE_QUALITY = "code_quality"
    SECURITY = "security"
    DEPENDENCY = "dependency"


class Severity(str, Enum):  # assumed scale
    INFO = "info"
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class FindingStatus(str, Enum):  # review lifecycle, independent of severity (assumed)
    OPEN = "open"
    CONFIRMED = "confirmed"
    FALSE_POSITIVE = "false_positive"
    RESOLVED = "resolved"


class EvidenceType(str, Enum):  # assumed
    CODE_SNIPPET = "code_snippet"
    FILE_REFERENCE = "file_reference"
    DEPENDENCY_MANIFEST = "dependency_manifest"
    TEST_OUTPUT = "test_output"


class PrdStatus(str, Enum):  # assumed
    UPLOADED = "uploaded"
    EXTRACTING = "extracting"
    EXTRACTED = "extracted"
    FAILED = "failed"


class RequirementType(str, Enum):  # assumed
    FUNCTIONAL = "functional"
    NON_FUNCTIONAL = "non_functional"
    CONSTRAINT = "constraint"


class RequirementPriority(str, Enum):  # assumed
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class AssessmentStatus(str, Enum):
    IMPLEMENTED = "implemented"
    PARTIAL = "partial"
    MISSING = "missing"
    UNVERIFIED = "unverified"


class TestType(str, Enum):  # assumed
    __test__ = False  # not a pytest class

    UNIT = "unit"
    INTEGRATION = "integration"
    E2E = "e2e"
    MANUAL = "manual"


class TestStatus(str, Enum):
    __test__ = False

    PASSED = "passed"
    FAILED = "failed"
    SKIPPED = "skipped"
    ERROR = "error"


class ReportType(str, Enum):  # assumed
    FULL_ANALYSIS = "full_analysis"
    REQUIREMENT_COVERAGE = "requirement_coverage"
    SECURITY = "security"


class ReportFormat(str, Enum):  # assumed
    PDF = "pdf"
    HTML = "html"
    JSON = "json"


class ReportStatus(str, Enum):  # assumed
    PENDING = "pending"
    GENERATING = "generating"
    COMPLETED = "completed"
    FAILED = "failed"
