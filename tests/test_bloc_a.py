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


import re  # noqa: E402

import pytest  # noqa: E402

from agents.orchestrator.chat import ChatEngine, ChatIn, detect_lang  # noqa: E402
from core.llm import FakeChatModel  # noqa: E402
from tools.registry import build_registry  # noqa: E402

AR = re.compile(r"[؀-ۿ]")


@pytest.mark.parametrize("question,langue,arabe,mot", [
    ("Quelles sont les échéances du règlement définitif du marché M-FICTIF-2024-004 ?", "fr", False, "délai"),
    ("What are the deadlines of the final settlement of contract M-FICTIF-2024-004?", "en", False, "deadline"),
    ("ما هي آجال الختم النهائي للصفقة M-FICTIF-2024-004؟", "ar", True, "الختم"),
    ("شنوة الآجال متاع الخلاص النهائي للمارشي M-FICTIF-2024-004؟", "tn", True, "آجال"),
    ("chnouma les délais mta3 règlement définitif lel marché M-FICTIF-2024-004 ?", "arabizi", False, "délai"),
])
def test_secours_dans_la_langue_de_la_question(session, monkeypatch, question, langue, arabe, mot):
    """Rédaction LLM refusée (chiffre inventé) : la réponse déterministe affichée suit la langue de la question."""
    monkeypatch.setenv("LLM_MODE", "redaction")
    from core.config import get_settings

    get_settings.cache_clear()
    assert detect_lang(question) == langue
    llm = FakeChatModel(responses=["Réponse inventée : 999 999 DT, article 777."])
    o = ChatEngine(build_registry(), llm, "test").answer(session, load_principal(session, "agent_marches"), ChatIn(message=question))
    assert (o.chemin.startswith("secours") or o.chemin == "deterministe") and "999" not in o.reponse
    assert bool(AR.search(o.reponse.replace("M-FICTIF-2024-004", ""))) is arabe, o.reponse
    assert mot in o.reponse, o.reponse


def test_article_absent_du_decret_ne_cite_pas_une_autre_loi(session):
    o = ChatEngine(build_registry()).answer(session, load_principal(session, "agent_marches"), ChatIn(message="Que dit l'article 250 ?"))
    assert "non trouvé dans le décret" in o.reponse and not o.sources


def test_delai_interne_sans_note_dg(session):
    o = ChatEngine(build_registry()).answer(session, load_principal(session, "agent_marches"),
                                            ChatIn(message="Le délai de 15 jours pour le rapport d'évaluation est-il légal ?"))
    assert o.intention == "delai_interne" and "Note de la Direction générale : non fournie" in o.reponse
