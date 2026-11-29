"""Exécution : pénalités, décomptes et paiements, avenants, garanties (règles du texte publié et du marché)."""

import pytest

from core.models import PaymentEvent
from security.guard import CallContext, approve_validation
from tools.execution.tools import add_months
from tools.registry import build_registry

REG = build_registry()
M = "M-FICTIF-2025-003"


@pytest.fixture
def call(session, principal):
    return lambda tool, params, user="agent_marches", agent="execution", vid=None: REG.call(
        CallContext(session, principal(user), agent), tool, params, vid)


# ---------------------------------------------------------------- pénalités
def test_penalties_from_contract_formula_with_cap(call):
    r = call("compute_penalties", {"marche_id": M, "date_calcul": "2026-01-08"}).donnees
    assert r["resultat"] == "calcul_provisoire"                     # formule non validée par un humain
    assert r["donnees"]["jours_retard"] == 40 and r["donnees"]["penalites"] == "16000.000"
    assert any("400000.000 × 0.001 × 40" in c for c in r["calculs"])
    capped = call("compute_penalties", {"marche_id": M, "date_calcul": "2026-03-01"}).donnees["donnees"]
    assert capped["brut"] == "36800.000" and capped["penalites"] == "20000.000" and capped["plafond_atteint"]
    on_time = call("compute_penalties", {"marche_id": M, "date_achevement": "2025-11-20", "date_calcul": "2026-01-08"}).donnees
    assert on_time["donnees"]["penalites"] == "0.000"


def test_no_default_formula(call):
    r = call("compute_penalties", {"marche_id": "M-FICTIF-2026-001"}).donnees
    assert r["resultat"] == "a_confirmer" and any("aucune formule par défaut" in m for m in r["informations_manquantes"])


def test_penalties_respect_validated_prorogation(call, session, principal):
    p = {"marche_id": M, "code_delai": "D07", "type": "prorogation", "jours": 30, "piece": "Avenant FICTIF", "date_piece": "2025-10-01"}
    v = call("apply_suspension", p)
    approve_validation(session, principal("acheteur"), v.validation_id, True)
    call("apply_suspension", p, vid=v.validation_id)
    r = call("compute_penalties", {"marche_id": M, "date_calcul": "2026-01-08"}).donnees
    assert r["donnees"]["echeance_contractuelle"] == "2025-12-29" and r["donnees"]["jours_retard"] == 10


# ---------------------------------------------------------------- décomptes et paiements
def _step(call, session, principal, etape, d, montant=None):
    p = {"marche_id": M, "decompte": "DP-03", "etape": etape, "date_etape": d, "montant": montant, "piece": f"Pièce FICTIVE {etape}"}
    v = call("track_payments", p)
    assert v.statut == "validation_requise" and session.query(PaymentEvent).filter_by(etape=etape).count() == 0
    approve_validation(session, principal("financier"), v.validation_id, True)
    assert call("track_payments", p, vid=v.validation_id).statut == "ok"


def test_payment_tracking_delays_and_interest(call, session, principal):
    _step(call, session, principal, "terme_ou_demande", "2025-10-01")
    _step(call, session, principal, "constatation", "2025-10-15", "120000")
    _step(call, session, principal, "mandatement", "2025-11-20")
    assert call("suivi_delais_decomptes", {"marche_id": M, "date_calcul": "2025-12-01"}).donnees["statut"] == "a_confirmer"
    r = call("suivi_delais_decomptes", {"marche_id": M, "date_calcul": "2025-12-01", "hypothese_unite": "jours_calendaires",
                                        "taux_tmm_pct": "7.5", "base_jours": 365}).donnees
    ctl = {c["controle"]: c for c in r["decomptes"][0]["controles"]}
    assert ctl["constatation"]["delai_max"] == 8 and ctl["constatation"]["retard_jours"] == 6     # travaux : 8 jours (art. 101)
    assert ctl["mandatement"]["delai_max"] == 30 and ctl["mandatement"]["retard_jours"] == 6     # art. 103
    assert ctl["constatation"]["interets_moratoires"]["montant"] == "147.945"
    assert any("hypothèse de démonstration" in w for w in r["avertissements"])
    r45 = call("suivi_delais_decomptes", {"marche_id": M, "date_calcul": "2025-12-01", "hypothese_unite": "jours_calendaires",
                                          "batiment_civil_mod": True}).donnees
    assert {c["controle"]: c for c in r45["decomptes"][0]["controles"]}["mandatement"]["delai_max"] == 45


def test_payment_tracking_rights_and_no_payment_tool(call):
    assert call("track_payments", {"marche_id": M, "decompte": "x", "etape": "paiement", "date_etape": "2025-11-01",
                                   "piece": "xxx"}, user="dg", agent="direction").statut == "refuse"
    assert call("payer", {"marche_id": M}).statut == "refuse"
    assert "suivi_delais_decomptes" in REG.tools and "etat_paiements" not in REG.tools   # nom « paie » interdit


# ---------------------------------------------------------------- avenants
def test_amendment_rules(call):
    r = call("check_amendment", {"marche_id": M, "variation_montant": "100000"}).donnees
    assert r["resultat"] == "avenant_requis" and r["donnees"]["variation_pct"] == "21.164"
    assert any("art. 85" in e for e in r["donnees"]["exigences"]) and any("45 jours" in w for w in r["avertissements"])
    assert any("Commission d'achats spécifique" in e for e in r["donnees"]["exigences"])   # procédure simplifiée
    small = call("check_amendment", {"marche_id": M, "variation_montant": "50000"}).donnees
    assert small["resultat"] == "pas_d_avenant_requis"
    custom = call("check_amendment", {"marche_id": M, "variation_montant": "50000", "limite_cahier_pct": "10"}).donnees
    assert custom["resultat"] == "avenant_requis"
    delay = call("check_amendment", {"marche_id": M, "modification_delai": True}).donnees
    assert any("art. 83" in e for e in delay["donnees"]["exigences"])
    assert call("check_amendment", {"marche_id": M}).donnees["resultat"] == "a_confirmer"


# ---------------------------------------------------------------- garanties
def test_guarantee_caps_and_release(call):
    r = call("check_guarantee", {"marche_id": M, "date_fin_garantie": "2026-12-10", "date_calcul": "2026-11-29"}).donnees
    assert r["resultat"] == "pas_encore_restituable" and r["donnees"]["restituable_a_partir_du"] == "2027-04-10"
    assert any("conforme" in c for c in r["calculs"])
    later = call("check_guarantee", {"marche_id": M, "date_fin_garantie": "2026-12-10", "date_calcul": "2027-05-01"}).donnees
    assert later["resultat"] == "restituable" and any("ne restitue aucune garantie" in w for w in later["avertissements"])
    blocked = call("check_guarantee", {"marche_id": M, "date_fin_garantie": "2026-12-10", "manquement_notifie": True}).donnees
    assert blocked["resultat"] == "bloquee_mainlevee_requise"
    assert call("check_guarantee", {"marche_id": M}).donnees["resultat"] == "a_confirmer"


def test_add_months_end_of_month():
    from datetime import date
    assert add_months(date(2026, 10, 31), 4) == date(2027, 2, 28) and add_months(date(2026, 1, 15), 12) == date(2027, 1, 15)
