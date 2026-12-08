from uuid import UUID

from pydantic import BaseModel, Field

from app.core.schema import TimestampedRead
from app.entities.enums import ConnectionStatus, RepositoryProvider


# --------------------------------------------------------------------------- #
# repository_connections
# --------------------------------------------------------------------------- #
class RepositoryConnectionBase(BaseModel):
    provider: RepositoryProvider
    external_account_id: str = Field(min_length=1, max_length=255)
    status: ConnectionStatus


class RepositoryConnectionCreate(RepositoryConnectionBase):
    organization_id: UUID
    # Reference to a secret manager/vault entry. NEVER the credential itself.
    credentials_reference: str = Field(min_length=1)


class RepositoryConnectionUpdate(BaseModel):
    status: ConnectionStatus | None = None
    credentials_reference: str | None = Field(default=None, min_length=1)


class RepositoryConnectionRead(RepositoryConnectionBase, TimestampedRead):
    """`credentials_reference` is deliberately not exposed."""

    organization_id: UUID


# --------------------------------------------------------------------------- #
# repositories
# --------------------------------------------------------------------------- #
class RepositoryBase(BaseModel):
    external_repository_id: str = Field(min_length=1, max_length=255)
    name: str = Field(min_length=1, max_length=255)
    remote_url: str = Field(min_length=1)
    default_branch: str | None = Field(default=None, max_length=255)


class RepositoryCreate(RepositoryBase):
    project_id: UUID
    connection_id: UUID


class RepositoryUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=255)
    remote_url: str | None = Field(default=None, min_length=1)
    default_branch: str | None = Field(default=None, max_length=255)


class RepositoryRead(RepositoryBase, TimestampedRead):
    project_id: UUID
    connection_id: UUID
