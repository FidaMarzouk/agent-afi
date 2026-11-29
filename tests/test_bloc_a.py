"""Bloc A (matin du 29/11) : corpus FICTIF exclu du mode réel, secours dans la langue de la question."""

from core.context import load_principal


def test_corpus_fictif_exclu_de_la_recherche_reelle(rag_session, monkeypatch):
    from core.config import get_settings
    from core.models import Chunk
    from rag.search import prefilter
    from datetime import date

    p = load_principal(rag_session, "agent_marches")
    for fictif, attendu in ((True, True), (False, False)):
        monkeypatch.setenv("RAG_CORPUS_FICTIF", "true" if fictif else "false")
        get_settings.cache_clear()
        ids = {c.doc_id for c in rag_session.query(Chunk).filter(*prefilter(rag_session, p, date.today()))}
        generaux = {i for i in ids if "FICTIF" in i and not i.startswith(("CCAP", "RAPPORT"))}
        assert bool(generaux) is attendu, generaux
