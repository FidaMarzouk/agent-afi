"""Intégration RAG sur PostgreSQL réel : plein texte arabe/français (Snowball) et, si présent, pgvector.

Attention : réinitialise les tables de la base DATABASE_URL (base de développement uniquement).
"""

import pytest
from sqlalchemy import inspect

from core.config import get_settings
from core.context import load_principal
from core.db import Base, init_db, make_engine, make_session_factory
from core.fixtures import load_fixtures
from rag.embeddings import FakeEmbedder, FakeReranker
from rag.ingest import ingest_corpus
from rag.query import LexiconRewriter
from rag.search import SearchEngine, _keyword_ranking, _vector_ranking, prefilter
from tests.conftest import TEST_CORPUS

pytestmark = pytest.mark.integration


@pytest.fixture(scope="module")
def pg():
    engine = make_engine(get_settings().database_url)
    assert engine.dialect.name == "postgresql"
    Base.metadata.drop_all(engine)
    init_db(engine)
    s = make_session_factory(engine)()
    load_fixtures(s)
    ingest_corpus(s, TEST_CORPUS, embedder=FakeEmbedder(get_settings().embedding_dim))
    yield s
    s.close()
    engine.dispose()


def _articles(session, ids):
    from core.models import Chunk
    return [session.get(Chunk, i).article for i in ids]


@pytest.mark.parametrize("query,article", [
    ("الإجراءات المبسطة الأشغال", "50"),     # forme de base
    ("صفقة مبرمة", "51"),                     # singulier ↔ « بالصفقات المبرمة » (préfixe + pluriel)
    ("الأجل الأقصى للختم النهائي", "104"),
    ("procedure simplifiee travaux", "50"),   # sans accents ↔ texte accentué
    ("commissions de contrôle", "72"),       # pluriel ↔ singulier
])
def test_postgres_keyword_search_arabic_and_french(pg, query, article):
    p = load_principal(pg, "agent_marches")
    from datetime import date
    ids = _keyword_ranking(pg, prefilter(pg, p, date(2026, 11, 28)), query)
    assert article in _articles(pg, ids[:5]), (query, _articles(pg, ids[:5]))


def test_postgres_default_simple_config_is_insufficient(pg):
    """Preuve que la configuration par défaut ne suffit pas (d'où le choix `arabic` + normalisation)."""
    row = pg.execute(__import__("sqlalchemy").text(
        "SELECT to_tsvector('simple','بالصفقات المبرمة') @@ to_tsquery('simple','صفقة')")).scalar()
    assert row is False


def test_postgres_full_pipeline_demo_question(pg):
    p = load_principal(pg, "agent_marches")
    out = SearchEngine(FakeEmbedder(get_settings().embedding_dim), FakeReranker()).search(
        pg, p, LexiconRewriter().rewrite("صفقة أشغال ب 350 ألف دينار ينجم يمشي بالإجراءات المبسطة؟"))
    assert out.suffisant and out.passages[0].article == "50"


def test_postgres_vector_search_when_pgvector_present(pg):
    if not inspect(pg.get_bind()).has_table("chunk_embeddings"):
        pytest.skip("pgvector absent sur cette base : recherche vectorielle non testée ici")
    p = load_principal(pg, "agent_marches")
    from datetime import date
    q = FakeEmbedder(get_settings().embedding_dim).embed(["seuils procédure simplifiée travaux"])[0]
    assert _vector_ranking(pg, prefilter(pg, p, date(2026, 11, 28)), q)


def test_postgres_real_decree_french_keyword_search(pg):
    """Décret réel (JORT) : la recherche plein texte française retrouve les articles attendus."""
    from datetime import date
    ingest_corpus(pg, embedder=FakeEmbedder(get_settings().embedding_dim))
    p = load_principal(pg, "agent_marches")
    conds = prefilter(pg, p, date(2026, 11, 28))
    for query, article in (("procédure simplifiée valeur estimée travaux", "50"),
                           ("règlement définitif réception définitive quatre-vingt-dix jours", "104")):
        ids = _keyword_ranking(pg, conds, query)
        assert article in _articles(pg, ids[:5]), (query, _articles(pg, ids[:5]))
