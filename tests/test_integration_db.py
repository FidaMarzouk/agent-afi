"""Tests d'intégration : nécessitent `docker compose up -d db`.

Lancement : make test-integration
"""

import pytest
from sqlalchemy import create_engine, text

from core.config import get_settings

pytestmark = pytest.mark.integration


def test_postgres_has_pgvector_and_trgm():
    engine = create_engine(get_settings().database_url)
    with engine.connect() as conn:
        exts = {r[0] for r in conn.execute(text("SELECT extname FROM pg_extension"))}
    assert {"vector", "pg_trgm"} <= exts
