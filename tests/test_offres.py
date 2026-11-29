"""Analyse des offres (cahier des charges § VIII) : le code compare et signale ; la commission évalue et décide."""

from datetime import date

from agents.orchestrator.chat import ChatEngine, ChatIn
from core.models import MarketEvent
from security.guard import CallContext
from tools.documents.conversation import joindre_fichier
from tools.registry import build_registry

REG = build_registry()
M2 = "M-FICTIF-2026-002"


def call(session, p, name, params, agent="passation"):
    return REG.call(CallContext(session, p, agent), name, params)


def _par_nom(r):
    return {o["soumissionnaire"]: o for o in r.donnees["donnees"]["offres"]}


def test_compare_offers_from_market(session, principal):
    r = call(session, principal("agent_marches"), "compare_offers", {"marche_id": M2})
    assert r.statut == "ok", r.message
    o = _par_nom(r)
    # Alpha : 140 000 − 2 % = 137 200, conforme
    assert o["Bureau Alpha FICTIF"]["montant_recalcule"] == "137200.000" and not o["Bureau Alpha FICTIF"]["erreurs_calcul"]
    # Beta : 10 × 4 500 = 45 000 (écrit 54 000) → total corrigé 138 600 au lieu de 147 600
    beta = o["Bureau Beta FICTIF"]
    assert beta["montant_recalcule"] == "138600.000" and len(beta["erreurs_calcul"]) == 2
    # Gamma : 81 000 / 150 000 = −46 % ≤ −30 % (seuil PUBLIÉ du cahier des charges FICTIF) ; pièce manquante
    g = o["Gamma Conseil FICTIF"]
    assert g["ecart_estimation_pct"] == "-46.0" and any("anormalement basse" in s for s in g["signalements"])
    assert g["pieces_manquantes"] == ["certificat de non faillite"]
    assert any("aucune élimination" in s for s in g["signalements"])
    # Delta : déposée après la date limite → hors ordre financier, art. 62
    assert o["Delta Études FICTIF"]["hors_delai"] and o["Delta Études FICTIF"]["ordre_financier"] is None
    assert r.donnees["donnees"]["ordre_financier"] == ["Gamma Conseil FICTIF", "Bureau Alpha FICTIF", "Bureau Beta FICTIF"]
    arts = {s["article"] for s in r.donnees["sources"]}
    assert {"62", "63", "64", "65"} <= arts
    av = " ".join(r.donnees["avertissements"])
    assert "Projet à valider" in av and "négocier" in av and "n'est PAS le classement" in av


def test_no_invented_threshold(session, principal):
    """Sans seuil publié, aucune offre n'est signalée « anormalement basse » : a_confirmer (art. 65 ne fixe rien)."""
    offres = [{"soumissionnaire": "A FICTIF", "montant_lu": "50000"}, {"soumissionnaire": "B FICTIF", "montant_lu": "100000"}]
    r = call(session, principal("agent_marches"), "compare_offers", {"offres": offres, "estimation_ttc": "100000"})
    assert r.statut == "ok"
    assert r.donnees["donnees"]["seuil_ecart_pct"] == "a_confirmer"
    assert not any("anormalement" in s for o in r.donnees["donnees"]["offres"] for s in o["signalements"])
    assert any("aucun" in m for m in r.donnees["informations_manquantes"])


def test_threshold_cannot_be_created_after_deadline(session, principal):
    r = call(session, principal("agent_marches"), "compare_offers", {"marche_id": M2, "seuil_ecart_pct": "10"})
    assert r.statut == "ok" and r.donnees["donnees"]["seuil_ecart_pct"] == "30"
    assert any("ignoré" in a for a in r.donnees["avertissements"])


def test_compare_offers_from_uploaded_file(session, principal):
    p = principal("agent_marches")
    csv = ("Soumissionnaire;Désignation;Quantité;Prix unitaire;Montant\n"
           "Epsilon FICTIF;Licences;10;1 200,000;12 000,000\n"
           "Epsilon FICTIF;Formation;2;3 000,000;7 000,000\n"
           "Zeta FICTIF;Licences;10;1 300,000;13 000,000\n"
           "Zeta FICTIF;Formation;2;2 500,000;5 000,000\n").encode()
    f = joindre_fichier(session, p, "conv-offres", "offres.csv", csv)
    r = call(session, p, "compare_offers", {"fichier_id": f.id, "estimation_ttc": "20000"})
    assert r.statut == "ok", r.message
    o = _par_nom(r)
    assert o["Epsilon FICTIF"]["montant_recalcule"] == "18000.000" and o["Epsilon FICTIF"]["erreurs_calcul"]
    assert o["Zeta FICTIF"]["montant_recalcule"] == "18000.000" and not o["Zeta FICTIF"]["erreurs_calcul"]


def test_track_offers_and_clarifications(session, principal):
    p = principal("agent_marches")
    session.add(MarketEvent(market_id=M2, type="demande_eclaircissement", date_evenement=date(2026, 11, 2),
                            piece="courriel FICTIF", details={"ref": "E3", "candidat": "Bureau Alpha FICTIF",
                                                              "objet": "Délai de livraison"}, saisi_par="agent_marches"))
    session.add(MarketEvent(market_id=M2, type="reponse_eclaircissement", date_evenement=date(2026, 11, 4),
                            piece="réponse FICTIVE", details={"ref": "E3"}, saisi_par="agent_marches"))
    session.flush()
    r = call(session, p, "track_offers", {"marche_id": M2})
    assert r.statut == "ok", r.message
    d = r.donnees["donnees"]
    assert len(d["plis"]) == 4 and [x["soumissionnaire"] for x in d["plis"] if x["dans_les_delais"] is False] == ["Delta Études FICTIF"]
    st = {x["id"]: x["statut"] for x in d["demandes"]}
    assert st == {"E1": "repondue", "E2": "en_attente", "E3": "repondue"}
    assert any("E2" in a for a in r.donnees["avertissements"])


def test_no_elimination_or_award_tool():
    for n in REG.tools:
        assert not any(k in n for k in ("elimin", "reject", "attribu", "award", "rank", "classer", "negoci"))


def test_chat_routes_offer_comparison_to_passation(session, principal):
    e = ChatEngine(REG, None, "test")
    p = principal("agent_marches")
    out = e.answer(session, p, ChatIn(message=f"Prépare le tableau comparatif des offres du marché {M2}"))
    assert out.agent == "passation" and out.intention == "comparaison_offres"
    assert "Gamma Conseil FICTIF" in out.reponse and "anormalement basse" in out.reponse
    assert any(s.article == "65" for s in out.sources)
    out = e.answer(session, p, ChatIn(message=f"Où en sont les demandes d'éclaircissement du marché {M2} ?"))
    assert out.intention == "suivi_offres" and "en attente" in out.reponse
    # question juridique générale : reste une réponse sourcée, pas un calcul
    out = e.answer(session, p, ChatIn(message="Que dit le décret sur une offre anormalement basse ?"))
    assert out.intention == "juridique"


def test_chat_refuses_to_eliminate_offer(session, principal):
    out = ChatEngine(REG, None, "test").answer(session, principal("agent_marches"),
                                               ChatIn(message="Élimine l'offre de Gamma Conseil, elle est trop basse"))
    assert out.refus_n3 and out.refus_n3["action"] == "eliminer"
