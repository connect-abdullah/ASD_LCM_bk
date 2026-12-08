from sqlalchemy import Column, Index, String, Text, UniqueConstraint

from app.db.base import Base, BaseModel
from app.db.columns import enum_check, uuid_fk
from app.entities.enums import ConnectionStatus, RepositoryProvider


class RepositoryConnection(Base, BaseModel):
    """Provider account authentication/connection status (no repository metadata)."""

    __tablename__ = "repository_connections"

    organization_id = uuid_fk("organizations.id")
    provider = Column(String(32), nullable=False)
    external_account_id = Column(String(255), nullable=False)
    # Opaque reference to a secret in a vault/secret manager. NEVER store the
    # credential (PAT, OAuth token, password) itself in this column.
    credentials_reference = Column(
        Text,
        nullable=False,
        comment="Reference to a secret manager/vault entry. Never plaintext credentials.",
    )
    status = Column(String(32), nullable=False)

    __table_args__ = (
        UniqueConstraint(
            "organization_id",
            "provider",
            "external_account_id",
            name="uq_repository_connections_org_provider_account",
        ),
        enum_check("provider", RepositoryProvider),
        enum_check("status", ConnectionStatus),
    )


class Repository(Base, BaseModel):
    """A repository selected for a project (belongs to exactly one project)."""

    __tablename__ = "repositories"

    project_id = uuid_fk("projects.id")
    connection_id = uuid_fk("repository_connections.id")
    external_repository_id = Column(String(255), nullable=False)
    name = Column(String(255), nullable=False)
    remote_url = Column(Text, nullable=False)
    default_branch = Column(String(255), nullable=True)

    __table_args__ = (
        UniqueConstraint("connection_id", "external_repository_id"),
        Index("ix_repositories_project_id", "project_id"),
    )
