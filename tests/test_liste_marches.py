"""correctifs-dg 4-5 : vocabulaire anglais du métier ; liste des marchés en CSV / Excel selon les droits de lecture."""

import pytest
from fastapi.testclient import TestClient

from agents.orchestrator.chat import ChatEngine, ChatIn, Tour, out_of_scope
from apps.api import main
from core.context import load_principal
from tests.api_client import MOT_DE_PASSE_DEMO
from tools.markets.service import search_markets
from tools.registry import build_registry


@pytest.mark.parametrize("q", ["generate a csv file that contains the reference of every market",
                               "list all public procurement markets", "show the KPI dashboard", "who is on the award committee?",
                               "what is the tender deadline for this contract?"])
def test_vocabulaire_anglais_du_metier(q):
    assert not out_of_scope(q)


def test_hors_sujet_anglais_toujours_refuse():
    assert out_of_scope("what is the weather in Tunis?")


def test_liste_des_marches_selon_le_role_csv_puis_excel(official_session):
    main.app.dependency_overrides[main.get_session] = lambda: official_session
    try:
        c = TestClient(main.app)
        for user in ("agent_marches", "dg", "tech_amenagement"):  # tech_amenagement : une seule direction
            c.post("/api/logout")
            c.post("/api/login", json={"user_id": user, "mot_de_passe": MOT_DE_PASSE_DEMO})
            r = c.post("/api/chat", json={"message": "generate a csv file that contains the reference of every market"}).json()
            assert r["intention"] == "liste_marches", r
            lien = r["reponse"].split("](")[1].rstrip(")")
            texte = c.get(lien).content.decode("utf-8-sig")
            visibles = {m.id for m in search_markets(official_session, load_principal(official_session, user))}
            assert {i for i in visibles if i in texte} == visibles and "FICTIF" in texte  # exactement ses marchés
            autres = {m for m in ("M-FICTIF-2024-004", "M-FICTIF-2025-003", "M-FICTIF-2026-001", "M-FICTIF-2026-002",
                                  "M-FICTIF-2026-005") if m not in visibles}
            assert not any(m in texte for m in autres)
        r = c.post("/api/chat", json={"message": "Liste les références de tous les marchés en Excel"}).json()
        assert "XLSX" in r["reponse"] and c.get(r["reponse"].split("](")[1].rstrip(")")).content[:2] == b"PK"
    finally:
        main.app.dependency_overrides.clear()


def test_format_lu_dans_le_message_meme_en_relance(session):
    e, p = ChatEngine(build_registry()), load_principal(session, "agent_marches")
    o1 = e.answer(session, p, ChatIn(message="Liste les références de tous les marchés en Excel"))
    o2 = e.answer(session, p, ChatIn(message="Exporte les références de tous les marchés en CSV",
                                     historique=[Tour(role="user", contenu=o1.reponse and "Liste les références de tous les marchés en Excel"),
                                                 Tour(role="assistant", contenu=o1.reponse)]))
    assert "XLSX" in o1.reponse and "CSV" in o2.reponse
