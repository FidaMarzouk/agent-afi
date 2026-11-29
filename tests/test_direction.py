"""Direction Générale : indicateurs définis et traçables, décisions attendues, export du tableau de bord."""

from datetime import date

import pytest

from core.models import PaymentEvent
from security.guard import CallContext
from tests.test_base_donnees import _fake_plan
from tools.markets.plan_import import load_plan
from tools.registry import build_registry

REG = build_registry()
H = {"unite": "jours_calendaires", "inclusion_jour_initial": False, "report_jour_non_ouvrable": False}


@pytest.fixture
def situation(session, principal, tmp_path):
    c = CallContext(session, principal("agent_marches"), "execution")
    REG.call(c, "compute_deadline", {"code": "D07", "marche_id": "M-FICTIF-2025-003", "date_calcul": "2026-11-29"})
    REG.call(c, "compute_deadline", {"code": "D13", "marche_id": "M-FICTIF-2024-004", "hypothese": H, "date_calcul": "2026-11-29"})
    for et, d in (("constatation", date(2025, 10, 15)), ("mandatement", date(2025, 11, 20))):
        session.add(PaymentEvent(market_id="M-FICTIF-2025-003", decompte="DP-03", etape=et, date_etape=d, piece="FICTIF",
                                 saisi_par="agent_marches"))
    session.commit()
    REG.call(CallContext(session, principal("agent_marches"), "passation"), "update_market",
             {"marche_id": "M-FICTIF-2026-001", "modifications": {"objet": "FICTIF x"}, "piece": "Note FICTIVE", "motif": "test"})
    load_plan(session, _fake_plan(tmp_path / "plan.xlsx"), "test")
    return session


def kpis(session, principal, user="dg"):
    r = REG.call(CallContext(session, principal(user), "direction"), "compute_kpi", {"date_calcul": "2026-11-29"})
    return r, {k["code"]: k for k in (r.donnees or {}).get("indicateurs", [])}


def test_all_indicators_defined_and_traceable(situation, principal):
    r, k = kpis(situation, principal)
    assert r.statut == "ok" and set(k) == {f"K{i:02d}" for i in range(1, 11)}
    for x in k.values():
        assert x["formule"] and x["unite"] and x["calcul"] and isinstance(x["elements"], list)
        assert x["etiquette_valeur"] == "interne" and x["etiquette_definition"] == "recommandation"
    assert k["K01"]["valeur"] == {"evaluation": 1, "execution": 1, "preparation": 1, "programmation": 1, "reglement_definitif": 1}
    assert k["K03"]["valeur"] == 1 and k["K03"]["elements"][0]["delai"] == "D07"
    assert k["K04"]["valeur"] == 1 and k["K04"]["elements"][0]["echeance"] == "2026-12-14"
    assert k["K05"]["elements"][0]["jours_retard"] == 365
    assert k["K06"]["valeur"] == "20000.000" and k["K06"]["elements"][0]["statut"] == "calcul_provisoire"
    assert k["K07"]["valeur"] == 36.0 and k["K08"]["valeur"] == 1
    assert k["K09"]["valeur"] == "480.000" and k["K09"]["avertissements"]       # plan FICTIF de test : 400 + 80


def test_indicators_respect_rights(situation, principal):
    _, tech = kpis(situation, principal, "tech_amenagement")
    assert tech["K01"]["valeur"] == {"execution": 1, "preparation": 1}           # sa direction seulement
    _, admin = kpis(situation, principal, "admin_juridique")                      # niveau « interne »
    assert sum(admin["K01"]["valeur"].values()) == 3
    r, _ = kpis(situation, principal, "invite")
    assert r.statut == "refuse"


def test_pending_decisions_action_vs_information(situation, principal):
    dg = REG.call(CallContext(situation, principal("dg"), "direction"), "list_pending_decisions", {}).donnees
    assert dg["pour_information"] == 1 and dg["a_traiter_par_moi"] == 0          # la DG ne valide pas une action N2
    ach = REG.call(CallContext(situation, principal("acheteur"), "direction"), "list_pending_decisions", {}).donnees
    assert ach["a_traiter_par_moi"] == 1 and ach["elements"][0]["qui_decide"]


def test_dashboard_export(situation, principal):
    r = REG.call(CallContext(situation, principal("dg"), "direction"), "generer_fichier", {"jeu": "indicateurs", "format": "xlsx"})
    assert r.statut == "ok" and r.donnees["lignes"] == 10
    assert REG.call(CallContext(situation, principal("dg"), "direction"), "update_market",
                    {"marche_id": "M-FICTIF-2026-001", "modifications": {"objet": "x"}, "piece": "xxx", "motif": "xxx"}).statut == "refuse"
