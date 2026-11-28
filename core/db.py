"""Accès base de données (PostgreSQL en cible, SQLite en mémoire pour les tests unitaires)."""

from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker
from sqlalchemy.pool import StaticPool


class Base(DeclarativeBase):
    pass


def make_engine(url: str) -> Engine:
    if url.startswith("sqlite") and ":memory:" in url:
        return create_engine(url, connect_args={"check_same_thread": False}, poolclass=StaticPool)
    if url.startswith("sqlite"):  # base fichier de démonstration, partagée entre les threads de l'API
        return create_engine(url, connect_args={"check_same_thread": False})
    return create_engine(url)


def vector_available(engine: Engine) -> bool:
    if engine.dialect.name != "postgresql":
        return True  # JSON en test
    with engine.begin() as conn:
        try:
            conn.exec_driver_sql("CREATE EXTENSION IF NOT EXISTS vector")
        except Exception:
            pass
    with engine.connect() as conn:
        return bool(conn.exec_driver_sql("SELECT 1 FROM pg_extension WHERE extname='vector'").first())


def init_db(engine: Engine) -> None:
    """Crée les tables. Sans pgvector, la table des vecteurs est omise (recherche par mots-clés seule)."""
    import core.models  # noqa: F401  enregistre les tables

    tables = [t for t in Base.metadata.sorted_tables if t.name != "chunk_embeddings" or vector_available(engine)]
    Base.metadata.create_all(engine, tables=tables)


def make_session_factory(engine: Engine) -> sessionmaker[Session]:
    return sessionmaker(bind=engine, expire_on_commit=False)
