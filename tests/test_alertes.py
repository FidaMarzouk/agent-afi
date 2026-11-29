"""Alertes, escalade et signalement d'une réponse erronée (cahier des charges § VI, annexe 2.5, § XI)."""

import pytest

from agents.orchestrator.chat import ChatEngine, ChatIn, Tour
from core.models import AuditLog, ErrorReport, HumanRequest
from security.guard import CallContext
from tools.registry import build_registry

REG = build_registry()
M3 = "M-FICTIF-2025-003"  # échéance contractuelle D07 : 2025-11-29 (données FICTIVES)


def call(session, p, name, params, agent="execution", **kw):
    return REG.call(CallContext(session, p, agent), name, params, **kw)


@pytest.mark.parametrize("jour,niveau,dg", [("2025-11-24", "rappel", False), ("2025-11-27", "imminente", False),
                                            ("2025-11-29", "echeance", False), ("2025-12-01", "depassement", False),
                                            ("2025-12-05", "depassement", True)])
def test_alert_levels(session, principal, jour, niveau, dg):
    r = call(session, principal("agent_marches"), "compute_alerts", {"date_calcul": jour, "marche_id": M3})
    assert r.statut == "ok", r.message
    a = r.donnees["donnees"]["alertes"]
    assert [x["niveau"] for x in a] == [niveau]
    assert a[0]["information_dg"] is dg and a[0]["responsable_role"] == "direction_technique"
    assert a[0]["fondement"] and a[0]["article"] == "83"
    assert any("pas des délais légaux" in w for w in r.donnees["avertissements"])


def test_no_alert_far_from_deadline(session, principal):
    r = call(session, principal("agent_marches"), "compute_alerts", {"date_calcul": "2025-10-01", "marche_id": M3})
    assert r.donnees["donnees"]["alertes"] == []


def test_alerts_respect_rights(session, principal):
    """Un utilisateur sans droit sur la direction du marché ne voit pas son alerte (droits vérifiés par le code)."""
    from core.models import Market

    session.get(Market, M3).direction = "DIR-AUTRE-FICTIF"
    session.flush()
    r = call(session, principal("tech_amenagement"), "compute_alerts", {"date_calcul": "2025-12-05"})
    assert M3 not in {a["marche_id"] for a in r.donnees["donnees"]["alertes"]}
    assert call(session, principal("invite"), "compute_alerts", {}).statut == "refuse"


def test_escalation_once_and_dg_only_after_threshold(session, principal):
    p = principal("agent_marches")
    r = call(session, p, "escalate_alert", {"marche_id": M3, "code": "D07", "date_calcul": "2025-12-01", "vers_dg": True})
    assert r.statut == "refuse" and "après 5 jours" in r.message
    r = call(session, p, "escalate_alert", {"marche_id": M3, "code": "D07", "date_calcul": "2025-12-05", "vers_dg": True})
    assert r.statut == "ok" and {d["role"] for d in r.donnees["demandes_creees"]} == {"direction_technique", "direction_generale"}
    again = call(session, p, "escalate_alert", {"marche_id": M3, "code": "D07", "date_calcul": "2025-12-06", "vers_dg": True})
    assert again.donnees["demandes_creees"] == [] and set(again.donnees["deja_escaladee_a"]) == {"direction_technique", "direction_generale"}
    assert session.query(HumanRequest).filter_by(market_id=M3, destinataire_role="direction_generale").count() == 1
    nope = call(session, p, "escalate_alert", {"marche_id": M3, "code": "D07", "date_calcul": "2025-11-20"})
    assert nope.statut == "refuse"


def test_report_error_and_resolution_needs_admin_validation(session, principal):
    p, admin = principal("agent_marches"), principal("admin_juridique")
    r = call(session, p, "report_error", {"description": "L'article cité n'est pas le bon", "reponse": "… art. 99 …"},
             agent="orchestrateur")
    assert r.statut == "ok"
    sid = r.donnees["signalement_id"]
    # l'agent ne peut pas clore lui-même : outil réservé à l'administrateur juridique
    no = call(session, p, "resolve_error_report", {"signalement_id": sid, "decision": "rejete", "motif": "pas d'accord"},
              agent="orchestrateur")
    assert no.statut == "refuse"
    v = call(session, admin, "resolve_error_report", {"signalement_id": sid, "decision": "corrige", "motif": "art. 65 et non 99",
                                                      "correction": "… art. 65 …"}, agent="orchestrateur")
    assert v.statut == "validation_requise"   # N2 : aperçu, puis validation humaine
    e = session.get(ErrorReport, sid)
    assert e.statut == "ouvert" and len(e.historique) == 1
    # chacun ne voit que ses signalements ; l'administrateur voit tout
    assert len(call(session, p, "list_error_reports", {}, agent="orchestrateur").donnees["signalements"]) == 1
    assert len(call(session, principal("dg"), "list_error_reports", {}, agent="orchestrateur").donnees["signalements"]) == 0
    assert session.query(AuditLog).filter_by(outil="report_error").count() >= 1


def test_chat_alerts_and_report(session, principal):
    e = ChatEngine(REG, None, "test")
    out = e.answer(session, principal("agent_marches"), ChatIn(message="Quelles sont les alertes en cours ?"))
    assert out.intention == "alertes" and out.agent == "execution" and "D07" in out.reponse
    out = e.answer(session, principal("dg"), ChatIn(message="Montre-moi les alertes et escalades"))
    assert out.agent == "direction" and "information DG" in out.reponse
    hist = [Tour(role="user", contenu="Quel article pour l'offre anormalement basse ?"),
            Tour(role="assistant", contenu="C'est l'article 99.")]
    out = e.answer(session, principal("agent_marches"),
                   ChatIn(message="Je signale une erreur : ce n'est pas l'article 99", historique=hist))
    assert out.intention == "signalement_erreur" and "Signalement n°" in out.reponse
    rep = session.query(ErrorReport).order_by(ErrorReport.id.desc()).first()
    assert rep.reponse == "C'est l'article 99." and rep.question.startswith("Quel article")
