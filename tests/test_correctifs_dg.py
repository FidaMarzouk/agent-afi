"""correctifs-dg : indicateurs de pilotage K01 à K10, vocabulaire de la DG (ar, tn, mixte), phases et montants lisibles."""

import pytest

from agents.orchestrator import cadre_routes as cr
from agents.orchestrator.chat import ChatEngine, ChatIn
from core.context import load_principal
from tools.registry import build_registry


@pytest.mark.parametrize("question", [
    "Montre-moi les indicateurs de pilotage de la Direction Générale",
    "أعطيني les indicateurs de pilotage متاع الإدارة العامة",
    "اعطيني مؤشرات القيادة متاع الإدارة العامة",
    "Show me the Directorate General steering indicators",
])
def test_indicateurs_k01_k10(session, question):
    o = ChatEngine(build_registry()).answer(session, load_principal(session, "dg"), ChatIn(message=question))
    assert o.intention == "indicateurs_dg" and not o.hors_sujet
    assert any(x["outil"] == "compute_kpi" for x in o.outils)
    assert all(f"K{i:02d}" in o.reponse for i in range(1, 11))


def test_marches_critiques_toujours_le_classement(session):
    o = ChatEngine(build_registry()).answer(session, load_principal(session, "dg"),
                                            ChatIn(message="Présente les marchés les plus critiques pour la Direction Générale."))
    assert o.intention == "pilotage" and "Exécution" in o.reponse and "execution |" not in o.reponse


def test_vrais_hors_sujet_toujours_refuses(session):
    for q in ("Quelle est la météo à Tunis ?", "شنوة الطقس اليوم؟"):
        o = ChatEngine(build_registry()).answer(session, load_principal(session, "dg"), ChatIn(message=q))
        assert o.hors_sujet, q


def test_montants_et_phases_lisibles():
    assert cr.montant("480000.000") == "480 000,000 DT" and cr.montant(1234567.5, "") == "1 234 567,500"
    assert cr.phase("reglement_definitif", "fr") == "Règlement définitif" and cr.phase("execution", "ar") == "التنفيذ"
    assert cr.phase("inconnue", "fr") == "inconnue"
