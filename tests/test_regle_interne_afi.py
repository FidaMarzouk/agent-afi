"""Règle interne AFI : une place réservée dans la recherche, citée en tête quand la question vise l'AFI.

Constaté le 29/11 : la clause de pénalités AFI (1 passage) était évincée par la doctrine ONMP, plus abondante.
Corpus FICTIF : la note DG n° 2026-05 (type `interne_afi`) joue le rôle de la clause.
"""
from agents.orchestrator.chat import ChatEngine, ChatIn
from tools.registry import build_registry


def test_regle_interne_afi_citee_en_tete(rag_session, principal):
    eng = ChatEngine(build_registry())
    out = eng.answer(rag_session, principal("agent_marches"),
                     ChatIn(message="Quel est le délai interne de l'AFI pour le rapport d'évaluation ?"))
    assert out.intention == "juridique" and out.etiquette.value == "interne", out.reponse
    assert "Note DG" in out.reponse
    assert any("Note DG" in s.texte for s in out.sources)
