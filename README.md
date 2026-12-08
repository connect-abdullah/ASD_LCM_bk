# ASD-LCM Backend

FastAPI + SQLAlchemy + Alembic + PostgreSQL.

## Setup

```bash
poetry install
cp .env.example .env        # then add your Supabase / PostgreSQL credentials
poetry run alembic upgrade head
poetry run uvicorn app.main:app --reload
poetry run pytest
```

Database schema documentation: [docs/database/README.md](docs/database/README.md)
