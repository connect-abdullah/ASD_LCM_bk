"""Import every model module so `Base.metadata` is complete for Alembic.

Only the MVP core tables are registered. The conditional tables (`code_symbols`,
`code_relationships`, `requirement_embeddings`) and the Future V1 tables are
intentionally NOT modelled; see docs/database/README.md.
"""

from app.entities.access import model as _access  # noqa: F401
from app.entities.analysis import model as _analysis  # noqa: F401
from app.entities.reporting import model as _reporting  # noqa: F401
from app.entities.repositories import model as _repositories  # noqa: F401
from app.entities.requirements import model as _requirements  # noqa: F401
