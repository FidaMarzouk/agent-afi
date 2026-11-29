"""Plan prévisionnel (données internes AFI) : lecture par `search_plan`, route du chat, droits.

Lignes FICTIVES : le vrai plan (data/corpus/afi/) n'entre jamais dans le dépôt ni dans les tests.
"""
from decimal import Decimal

from agents.orchestrator.chat import ChatEngine, ChatIn
from core.models import PlanItem
from security.guard import CallContext
from tools.registry import build_registry

REG = build_registry()


def _plan(session):
    for i, (cat, objet, cout, anomalies) in enumerate([
        ("appel_offres", "FICTIF - Travaux d'aménagement de la zone A", "1200.000", []),
        ("appel_offres", "FICTIF - Travaux de voirie de la zone B", "800.000", ["coût saisi en texte"]),
        ("consultation", "FICTIF - Étude géotechnique de la zone C", "30.000", []),
    ], start=1):
        session.add(PlanItem(id=f"PLAN-FICTIF-{i}", annee=2026, version_plan="FICTIF", categorie=cat, numero=i,
                             objet=objet, cout_estime_kdt=Decimal(cout), jalons={}, brut={}, anomalies=anomalies,
                             source_fichier="FICTIF.xlsx", source_empreinte="0" * 64))
    session.commit()


def test_search_plan_lit_la_base_et_respecte_les_droits(session, principal):
    _plan(session)
    r = REG.call(CallContext(session, principal("dg"), "direction"), "search_plan", {"categorie": "appel_offres"})
    assert r.statut == "ok" and len(r.donnees["lignes"]) == 2 and r.donnees["total_kdt"] == "2000.000"
    assert r.donnees["source"]["confidentialite"] == "interne"
    assert REG.call(CallContext(session, principal("invite"), "direction"), "search_plan", {}).statut == "refuse"


def test_chat_plan_previsionnel_fr_ar_et_anomalies(session, principal):
    _plan(session)
    eng = ChatEngine(REG)
    out = eng.answer(session, principal("agent_marches"), ChatIn(message="Que prévoit le plan prévisionnel 2026 ?"))
    assert out.intention == "plan_previsionnel" and out.etiquette.value == "interne"
    assert "3 achats" in out.reponse and "2030.000 kDT" in out.reponse
    assert any("anomalies" in a for a in out.avertissements) and out.sources
    ar = eng.answer(session, principal("agent_marches"), ChatIn(message="ما هي الشراءات في المخطط التقديري؟"))
    assert ar.langue == "ar" and "المخطط التقديري" in ar.reponse
