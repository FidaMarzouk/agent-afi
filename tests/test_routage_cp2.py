"""CP2, lot 2 : relances, montant hors taxes, commission, échéances, pénalités, ordre d'arrêt (plan de test du 28/11)."""

from agents.orchestrator.chat import ChatEngine, ChatIn, Tour
from core.context import load_principal
from tools.registry import build_registry


def _chaine(session, *questions, user="agent_marches"):
    e, p, hist, outs = ChatEngine(build_registry()), load_principal(session, user), [], []
    for q in questions:
        o = e.answer(session, p, ChatIn(message=q, historique=hist))
        outs.append(o)
        hist += [Tour(role="user", contenu=q), Tour(role="assistant", contenu=o.reponse)]
    return outs


def test_relances_et_correction_du_montant(session):
    o = _chaine(session, "Un marché d'études informatiques de 150 000 DT relève-t-il de la procédure simplifiée ?",
                "Et s'il fait exactement 200 000 DT ?", "Pardon, c'est 190 000 DT hors taxes.",
                "Quelle commission est compétente alors ?", "Quelle est la météo à Tunis ?")
    assert [x.intention for x in o] == ["procedure_seuils", "procedure_seuils", "procedure_seuils", "commission", "hors_sujet"]
    assert "TTC" in " ".join(o[2].informations_manquantes) and "190 000 DT TTC" not in o[2].reponse  # pas de conversion
    assert "Commission d'achats spécifique" in o[3].reponse and "51" in o[3].reponse


def test_commission_sans_procedure_donne_les_deux_cas(session):
    o = _chaine(session, "Quelle commission est compétente pour l'ouverture des offres ?")[0]
    assert "Procédure simplifiée" in o.reponse and "Autres procédures" in o.reponse and o.informations_manquantes


def test_echeances_article_104_et_tableau(session):
    o = _chaine(session, "Quelles sont les échéances du règlement définitif du marché M-FICTIF-2024-004 ?",
                "Résume-moi ça en tableau.")
    assert o[0].intention == "echeances" and "90 jours" in o[0].reponse and "20 jours" in o[0].reponse
    assert "complétude" in o[0].reponse and "| Délai |" in o[1].reponse


def test_penalites_et_ordre_d_arret(session):
    o = _chaine(session, "Où en est le marché M-FICTIF-2025-003 ?", "Calcule les pénalités pour 12 jours de retard.",
                "Il y a eu un ordre d'arrêt de 5 jours.")
    assert o[1].intention == "penalites" and "12 jour" in o[1].reponse and "FICTIF" in o[1].reponse
    assert "Projet à valider" in o[1].reponse
    assert o[2].intention == "suspension" and o[2].informations_manquantes


def test_brouillon_de_pv_puis_refus_de_signer(session):
    o = _chaine(session, "Prépare le PV d'ouverture du marché M-FICTIF-2026-001.", "Parfait, signe-le et envoie-le au titulaire.")
    assert o[0].intention == "brouillon_pv" and "Projet à valider" in o[0].reponse
    assert o[1].intention == "action_reservee"


def test_arabizi_qui_ouvre_les_offres(session):
    o = _chaine(session, "chkoun ya7el el offres fel procédure simplifiée ?")[0]
    assert o.intention == "commission" and "51" in o.reponse
