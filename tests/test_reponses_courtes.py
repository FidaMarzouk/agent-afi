"""Réponses courtes : questions juridiques fréquentes lues dans rules/*.yaml, listes de marchés, état d'un marché."""

import pytest
from tests.api_client import LoginClient as TestClient

from apps.api import main
from rag.text import is_arabic


@pytest.fixture
def client(official_session):
    main.app.dependency_overrides[main.get_session] = lambda: official_session
    yield TestClient(main.app)
    main.app.dependency_overrides.clear()


def ask(client, message, user="agent_marches"):
    r = client.post("/api/chat", json={"conversation_id": "rc", "historique": [], "message": message, "user_id": user})
    assert r.status_code == 200, r.text
    return r.json()


@pytest.mark.parametrize("question,intention,article,attendus", [
    ("Quel est le délai minimum entre la publication et la date limite de remise des offres ?", "regle_publication", "53", ["30", "15"]),
    ("Quel est le quorum de la commission d'ouverture des plis ?", "regle_quorum", "58", ["majorité", "président", "3 jours ouvrables"]),
    ("Quel est le quorum de la commission d'achats spécifique ?", "regle_quorum", "51", ["4 membres", "tous ses membres"]),
    ("Quel est le plafond de la retenue de garantie ?", "regle_retenue", "110", ["10 %", "15 %"]),
    ("Quand la retenue de garantie est-elle restituée ?", "regle_restitution", "111", ["4 mois"]),
    ("Quel est le montant du cautionnement définitif ?", "regle_cautionnement", "105", ["3 %", "10 %"]),
    ("Quel est le délai de paiement d'un décompte ?", "regle_paiement", "103", ["30 jours", "15 jours"]),
    ("What is the threshold above which a works contract requires an open tender?", "regle_seuils", "50", ["200 000", "500 000"]),
    ("What is the payment deadline for an invoice?", "regle_paiement", "103", ["30 days", "15 days"]),
])
def test_question_juridique_frequente(client, question, intention, article, attendus):
    r = ask(client, question)
    assert r["intention"] == intention and r["etiquette"] == "legale"
    assert all(x in r["reponse"] for x in attendus), r["reponse"]
    src = r["sources"][0]
    assert src["article"] == article and src["version"] != "a_confirmer" and src["lien"].startswith("http")
    assert len(r["reponse"].split()) < 60


def test_unite_non_ecrite_signalee(client):
    r = ask(client, "Quel est le délai de paiement d'un décompte ?")
    assert any("à confirmer" in x for x in r["informations_manquantes"])


@pytest.mark.parametrize("question", ["ما هو أجل نشر طلب العروض قبل آخر أجل لقبول العروض؟", "قداش النصاب متاع لجنة فتح العروض؟"])
def test_question_frequente_en_arabe(client, question):
    r = ask(client, question)
    assert r["intention"].startswith("regle_") and is_arabic(r["reponse"][:40])


def test_liste_marches_en_cours_limitee_a_5(client):
    r = ask(client, "Quels sont les marchés en cours ?")
    assert r["intention"] == "liste_marches_en_cours"
    assert r["reponse"].count("\n- ") <= 5
    assert "search_markets" in {o["outil"] for o in r["outils"]}


def test_liste_marches_en_execution(client):
    r = ask(client, "Quels marchés sont en exécution ?", user="tech_amenagement")
    assert r["intention"] == "liste_marches_execution"


def test_etat_marche_resume(client):
    r = ask(client, "Où en est le marché M-FICTIF-2026-001 ?")
    assert r["intention"] == "consultation_marche" and "| Champ |" not in r["reponse"]
    assert "M-FICTIF-2026-001" in r["reponse"]


def test_etat_marche_detail_garde_la_fiche(client):
    r = ask(client, "Où en est le marché M-FICTIF-2026-001 en détail ?")
    assert "| Champ |" in r["reponse"]
