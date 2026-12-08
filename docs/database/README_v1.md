# ASD-LCM Database Schema

PostgreSQL schema managed with SQLAlchemy models (`app/entities/<domain>/model.py`) and
Alembic migrations (`alembic/versions/`).

- Current migration: `0002_access_management` (revises `0001_initial_mvp_schema`; 23 MVP tables).
- Apply: `poetry run alembic upgrade head` (requires PostgreSQL 13+ for `gen_random_uuid()`).
- Credentials: set `DATABASE_URL` in `.env` (see `.env.example`). With Supabase use the direct or
  session-pooler connection (port 5432) for migrations, not the transaction pooler.

## Scope at a glance

| Scope | Tables | Status |
|---|---|---|
| **MVP core** | 23 tables in sections A-F below | Implemented |
| **Conditional (DI-dependent)** | `code_symbols`, `code_relationships`, `requirement_embeddings` | **Not implemented**, documented only |
| **Future V1** | `webhook_events`, `repository_dependencies`, `generated_tests`, `quality_gate_policies`, `quality_gate_evaluations` | **Not implemented**, documented only |

## Shared base fields

Every table inherits `Base, BaseModel` from `app/db/base.py` (there is no other base class):

| Field | Type | Behavior |
|---|---|---|
| `id` | UUID | Primary key, default `gen_random_uuid()` (ORM default `uuid4`) |
| `created_at` | TIMESTAMPTZ | NOT NULL, default `now()` |
| `updated_at` | TIMESTAMPTZ | NOT NULL, default `now()`; refreshed by the ORM (`onupdate`) **and** by a `BEFORE UPDATE` trigger (`set_updated_at()`), so raw SQL updates are covered |

## Conventions

- **Enumerations** are `VARCHAR` + `CHECK (col IN (...))` constraints, not PostgreSQL native enums, so
  adding or removing a value is a cheap constraint change. Allowed values live in
  `app/entities/enums.py`. Values not fixed by the product brief are marked `# assumed` there and can be
  changed as the project proceeds (edit the enum, then add a migration that replaces the CHECK).
- **Foreign keys** are all `ON DELETE RESTRICT`. Nothing is cascade-deleted, so run, finding,
  assessment, report and audit history cannot be lost by deleting a parent. A retention/deletion policy
  is an open decision (see below); introduce `CASCADE` or `SET NULL` only when that policy exists.
- **Constraint names** follow `NAMING_CONVENTION` in `app/db/base.py`
  (`pk_`, `fk_`, `uq_`, `ck_`, `ix_` prefixes). Three names are shortened explicitly to stay under
  PostgreSQL's 63-character limit.
- **JSONB** is used only for `evidence.reference_metadata` and `audit_logs.metadata` (evidence/audit
  metadata), both `NOT NULL DEFAULT '{}'`.
- **Secrets**: `repository_connections.credentials_reference` stores a vault/secret-manager *reference*
  only. Plaintext credentials are never stored. `evidence.excerpt`, `test_results.output` and
  `audit_logs.metadata` must be redacted/sanitized by the application before persistence.

## Relationship overview

```text
organizations
 ├── organization_members ── users
 ├── invitations ── users (invited_by); optional project (same org)
 ├── repository_connections
 └── projects
      ├── project_members ── users
      ├── repositories ── repository_connections
      ├── prd_documents
      │    └── requirements
      │         └── requirement_assessments ── analysis_runs
      │              └── assessment_evidence ── evidence
      └── analysis_runs
           ├── analysis_run_repositories ── repositories
           │    ├── analysis_files
           │    └── evidence ── (analysis_files, optional)
           ├── analysis_attempts
           │    └── analysis_stages
           ├── findings ── analysis_files (optional)
           │    └── finding_evidence ── evidence
           ├── test_results ── repositories
           └── reports

users.platform_role ── platform-wide (user | admin | super_admin); separate from org/project roles
audit_logs ── organizations (required), projects / users (optional)
```

## Tables

### A. Organization and access management

| Table | Purpose | Key constraints |
|---|---|---|
| `organizations` | Tenant/company that owns projects | `slug` UNIQUE |
| `users` | User identity. `password_hash` is NULL when auth is delegated to an identity provider. `platform_role`: `user` (default), `admin`, `super_admin` — platform-wide only; not mixed with org/project membership | `email` UNIQUE; CHECK on `platform_role` |
| `organization_members` | Organization-level membership; roles `owner`, `admin`, `viewer` | UNIQUE (`organization_id`, `user_id`); FK → `organizations`, `users`; index on `user_id` |
| `projects` | Project workspace; belongs to exactly one organization. `status`: `active`, `archived` | FK `organization_id` → `organizations`, `created_by` → `users`; UNIQUE (`id`, `organization_id`) for composite invitation FKs; indexes on org and creator |
| `project_members` | Project-scoped membership; roles `admin`, `developer`, `project_manager`, `qa`, `viewer`. Exact permission matrix is not fixed yet. A user can hold different roles in different projects | UNIQUE (`project_id`, `user_id`); index on `user_id` |
| `invitations` | Unified org- and project-level invites. `project_id IS NULL` = organization invite; otherwise project invite. Stores `token_hash` only (never the raw token). Status: `pending`, `accepted`, `expired`, `revoked` | FK `organization_id` → `organizations`, `invited_by` → `users`; composite FK (`project_id`, `organization_id`) → `projects` (`id`, `organization_id`) so a project invite must belong to the given org (MATCH SIMPLE skips when `project_id` is NULL); UNIQUE `token_hash`; CHECK role matches scope; CHECK `accepted_at` set iff `status = accepted`; partial UNIQUE pending invites per `(organization_id, email)` or `(project_id, email)`; indexes on org, project, inviter, email |

### B. Repository management

| Table | Purpose | Key constraints |
|---|---|---|
| `repository_connections` | Provider account authentication and status (providers: `azure_devops`, `github`). Kept separate from repository metadata | UNIQUE (`organization_id`, `provider`, `external_account_id`); `credentials_reference` is a vault reference only |
| `repositories` | A repository selected for a project. **One repository record belongs to exactly one project** | UNIQUE (`connection_id`, `external_repository_id`); index on `project_id` |

### C. Analysis lifecycle

| Table | Purpose | Key constraints |
|---|---|---|
| `analysis_runs` | One *logical* request to analyze a project. Preserved forever as history. `status`: `pending`, `running`, `completed`, `failed`, `cancelled` | Indexes: (`project_id`, `created_at`), `status`, `triggered_by` |
| `analysis_run_repositories` | Each repository and exact `commit_hash` (and optional `branch`) included in a run, so a run can span several repositories | UNIQUE (`analysis_run_id`, `repository_id`); index on `repository_id` |
| `analysis_attempts` | One actual *execution attempt* of a run | UNIQUE (`analysis_run_id`, `attempt_number`); CHECK `attempt_number > 0` |
| `analysis_stages` | Progress/failure per named stage in an attempt (e.g. ingestion, code analysis, security checks, requirement assessment) | UNIQUE (`attempt_id`, `stage_name`) |

**Run vs. attempt.** A *run* is the user's request ("analyze this project at these commits"). An
*attempt* is one execution of that request. A retry creates a new `analysis_attempts` row
(`attempt_number` 2, 3, ...) under the **same** run; it never creates a new run. Stages hang off an
attempt, so each attempt has its own progress and failure trail while findings and assessments belong to
the run.

Stage decision: stages are unique per attempt (`attempt_id`, `stage_name`), i.e. each stage occurs at most
once per attempt. If stages ever need to repeat within an attempt, replace this with a stage sequence
number and a UNIQUE on (`attempt_id`, `stage_sequence`).

### D. Code analysis results

| Table | Purpose | Key constraints |
|---|---|---|
| `analysis_files` | File inventory for one repository revision in a run: `analyzed`, `skipped`, `failed`, with `skip_reason` | UNIQUE (`analysis_run_repository_id`, `file_path`) |
| `findings` | Code-quality/security issue detected in a run. `status` (review lifecycle: `open`, `confirmed`, `false_positive`, `resolved`) is separate from `severity` | UNIQUE (`analysis_run_id`, `fingerprint`); CHECK `confidence` in [0, 1]; indexes (`analysis_run_id`, `severity`), `analysis_file_id` |
| `evidence` | Verifiable source evidence tied to the exact analyzed revision (`analysis_run_repository_id`) and optionally a file | CHECK `line_start > 0`; CHECK `line_end >= line_start` when both set; indexes on both FKs |
| `finding_evidence` | Many-to-many: findings ↔ evidence | UNIQUE (`finding_id`, `evidence_id`); index on `evidence_id` |

**Idempotent findings.** `fingerprint` is a deterministic identifier of an issue within a run. With
UNIQUE (`analysis_run_id`, `fingerprint`), a retried attempt that re-persists the same finding conflicts
instead of silently duplicating it (use `INSERT ... ON CONFLICT`).

### E. PRD and requirement tracking

| Table | Purpose | Key constraints |
|---|---|---|
| `prd_documents` | Uploaded PRD and its version history | UNIQUE (`project_id`, `version`); CHECK `version > 0`; index on `uploaded_by` |
| `requirements` | Individual reviewable requirement extracted from a PRD. Users correct content in place; `id` and (`prd_document_id`, `requirement_key`) stay stable | UNIQUE (`prd_document_id`, `requirement_key`) |
| `requirement_assessments` | Assessment of one requirement in one run: `implemented`, `partial`, `missing`, `unverified` | UNIQUE (`requirement_id`, `analysis_run_id`); CHECK `confidence` in [0, 1]; index (`analysis_run_id`, `status`) |
| `assessment_evidence` | Many-to-many: assessments ↔ evidence | UNIQUE (`assessment_id`, `evidence_id`); index on `evidence_id` |

Versioning decision: PRD versions are **project-wide** (UNIQUE `project_id` + `version`). If a project
will hold several distinct PRD documents with independent version numbers, add a stable document identity
and constrain that identity plus `version` instead.

### F. Testing, reports and audit

| Table | Purpose | Key constraints |
|---|---|---|
| `test_results` | Test outcomes/evidence for a run (manual MVP: persist available evidence; isolated execution is later) | CHECK `duration_ms >= 0`; indexes on `analysis_run_id`, `repository_id` |
| `reports` | Generated report artifact for one run | indexes on `analysis_run_id`, `generated_by` |
| `audit_logs` | Record of important user/system actions. `resource_id` is a polymorphic reference (depends on `resource_type`) and is intentionally **not** a foreign key | Indexes: (`organization_id`, `created_at`), (`project_id`, `created_at`), `user_id`, (`resource_type`, `resource_id`) |

## Preserving history

- **Findings** belong to a logical run (`findings.analysis_run_id`). A new run creates new rows; earlier
  runs' findings are never updated or replaced. Because all FKs are `RESTRICT`, a run with findings
  cannot be deleted.
- **Requirement assessments** are keyed by (`requirement_id`, `analysis_run_id`). Each run adds a new
  assessment; earlier assessments remain, giving assessment history across runs.
- **Evidence** is tied to `analysis_run_repositories` (a repository at an exact commit), so it stays
  verifiable against the revision that was analyzed.
- **Audit logs** and reports reference their parents with `RESTRICT`; nothing cascades into them.

## Application-level invariants (not enforced by the database)

The schema enforces ownership through foreign keys, but these cross-table rules must be enforced in the
service layer (composite FKs were not added to avoid extra speculative columns):

- A run's repositories (`analysis_run_repositories.repository_id`) and `test_results.repository_id` must
  belong to the run's project.
- `findings.analysis_file_id` and `evidence.analysis_file_id` must belong to the same run (and
  repository revision) as the finding/evidence.
- A `finding_evidence` / `assessment_evidence` link should join items from the same run.
- Requirement assessments must reference a requirement whose PRD belongs to the run's project.
- `users.email` and `invitations.email` should be normalized (e.g. lower-cased) before insert; uniqueness is case-sensitive.
- Invitation accept must verify the authenticated user's email, create membership, and mark the invitation `accepted` (setting `accepted_at`) in one transaction. Re-accept is blocked by updating only rows still `pending`.
- Replacing an overdue pending invitation requires marking it `expired` (or `revoked`) first; the pending unique indexes do not compare `expires_at` to `now()`.
- `reports.file_url` is NOT NULL, so a pending report needs a reserved/target URL at creation time.

## Conditional tables: DI ownership decision

> **DI ownership decision.** `code_symbols`, `code_relationships` and `requirement_embeddings` are
> **conditional** tables. They are **not** part of the initial migration and may be **omitted or removed
> entirely** if DI owns code ingestion, symbol extraction, relationship mapping, embedding generation and
> retrieval. In that case ASD-LCM should consume DI's APIs/results rather than keep duplicate copies.
> Do not duplicate DI-owned data without a confirmed persistence, querying, retention or audit
> requirement. **The team must verify DI's actual capabilities and data contract before deciding.**
> Nothing here assumes DI capabilities that have not been confirmed.

If, and only if, ASD-LCM must own this data, the intended designs are:

**`code_symbols`** (symbols extracted from a file)
`analysis_file_id` UUID NOT NULL FK → `analysis_files.id`; `symbol_name` VARCHAR(500) NOT NULL;
`symbol_type` constrained string NOT NULL (e.g. function, class, method); `start_line` INTEGER NOT NULL
CHECK > 0; `end_line` INTEGER NOT NULL CHECK >= `start_line`; `qualified_name` TEXT NULL;
`signature` TEXT NULL. Index (`analysis_file_id`, `symbol_name`).

**`code_relationships`** (graph between symbols)
`source_symbol_id`, `target_symbol_id` UUID NOT NULL FK → `code_symbols.id`; `relationship_type`
constrained string NOT NULL (e.g. calls, imports, inherits); `confidence` NUMERIC(5,4) NULL CHECK in
[0, 1]. UNIQUE (`source_symbol_id`, `target_symbol_id`, `relationship_type`).

**`requirement_embeddings`** (vectors for requirements)
`requirement_id` UUID NOT NULL FK → `requirements.id`; `embedding_model` VARCHAR(255) NOT NULL;
`embedding` VECTOR(n) NOT NULL (pgvector); `content_hash` VARCHAR(128) NOT NULL; `model_version`
VARCHAR(100) NULL. UNIQUE (`requirement_id`, `embedding_model`, `content_hash`). The vector dimension
**must not be assumed** until the embedding model is selected.

## Future V1 tables (documented only, not implemented)

These support PRD V1 capabilities that come after the manual MVP. No models or migrations exist for them.

| Table | Purpose | Why deferred |
|---|---|---|
| `webhook_events` | Receive/track PR and commit events from the provider | Automatic webhook-triggered analysis is not in the MVP. Uniqueness scope of `provider_event_id` (per repository vs. per provider account) must be decided first |
| `repository_dependencies` | Explicit repository-to-repository dependencies (with a no-self-dependency check) for cross-repository impact analysis | Cross-repository analysis is not in the MVP and may depend on the DI decision |
| `generated_tests` | AI-generated tests run in a temporary isolated workspace (never committed to the source repository) | AI test generation and isolated execution are later capabilities |
| `quality_gate_policies` | Optional per-project quality-gate configuration (`enabled`, warn-only vs. blocking `mode`, JSONB `configuration`) | Quality-gate enforcement is not in the MVP |
| `quality_gate_evaluations` | Result of evaluating a run against a policy; UNIQUE (`analysis_run_id`, `policy_id`) | Depends on `quality_gate_policies` |

## Unresolved product decisions

Not silently decided by this schema:

1. **Final organization and project role/permission matrix.** Organization roles are `owner` /
   `admin` / `viewer`. Project roles are `admin` / `developer` / `project_manager` / `qa` /
   `viewer`. Exact permissions per project role are still subject to approval. Platform roles
   (`user` / `admin` / `super_admin`) stay separate from membership roles.
2. **Authentication provider and user identity mapping.** `users.id` is a locally generated UUID. If
   Supabase Auth or another provider is adopted, decide whether `users.id` equals the provider's stable
   user UUID, and drop or keep `password_hash` accordingly.
3. **DI ownership and API/data contract** (see the DI ownership decision above).
4. **Embedding model and vector dimensions.**
5. **Supported languages and analysis stages.** `analysis_files.language` and
   `analysis_stages.stage_name` are free-form strings.
6. **Retention/deletion policy.** All FKs are `RESTRICT` until this is defined; it determines whether any
   `CASCADE`/`SET NULL`, soft-delete or archival behavior is added.
7. **Whether repository reuse across projects will ever be supported.** Today a repository belongs to
   exactly one project (`repositories.project_id`). Supporting reuse would require a project-repository
   association table.
8. **Allowed enum values not fixed by the brief** (project/connection/finding/PRD/report statuses,
   severity scale, evidence/requirement/test/report types, requirement priority). See `# assumed` markers
   in `app/entities/enums.py`.
