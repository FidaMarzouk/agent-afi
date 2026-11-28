"""Étape 3 : registre d'outils, droits, garde-fou, validations N2, actions réservées, journal."""

from datetime import date

import pytest
from pydantic import BaseModel

from core.models import AuditLog, Decision, Market, MarketEvent, Validation
from security.audit import AuditTamperError, verify_chain
from security.guard import CallContext, Niveau, ToolRegistry, ToolSpec, ValidationDecisionError, approve_validation
from security.reserved import RESERVED_ACTIONS
from tools.registry import build_registry


@pytest.fixture
def reg():
    return build_registry()


@pytest.fixture
def ctx(session, principal):
    return lambda user_id, agent="passation": CallContext(session, principal(user_id), agent)


UPDATE = {"marche_id": "M-FICTIF-2026-001", "modifications": {"montant_estime_ttc": "360000.000"},
          "piece": "Note d'estimation FICTIVE n°12", "motif": "Réestimation FICTIVE"}


# ---------------------------------------------------------------- contrat des outils
def test_every_tool_declares_its_contract(reg):
    for t in reg.catalog():
        assert t["nom"] and t["description"] and t["niveau"] in ("N1", "N2")
        assert t["agents"] and t["roles"] and t["entree"] and t["sortie"]


def test_n1_tool_executes_and_is_logged(reg, ctx, session):
    r = reg.call(ctx("agent_marches"), "get_market", {"marche_id": "M-FICTIF-2026-001"})
    assert r.statut == "ok" and r.donnees["marche"]["id"] == "M-FICTIF-2026-001"
    log = session.get(AuditLog, r.audit_id)
    assert log.outil == "get_market" and log.user_id == "agent_marches" and log.statut == "ok"


# ---------------------------------------------------------------- droits
def test_agent_not_allowed(reg, ctx):
    r = reg.call(ctx("agent_marches", agent="direction"), "update_market", UPDATE)
    assert r.statut == "refuse" and "agent" in r.message


def test_role_not_allowed_dg_is_read_only(reg, ctx, session):
    r = reg.call(ctx("dg", agent="execution"), "update_market", UPDATE)
    assert r.statut == "refuse"
    assert session.query(Validation).count() == 0


def test_user_without_rights_gets_nothing(reg, ctx):
    p = ctx("invite")
    assert reg.call(p, "search_markets", {}).statut == "refuse"
    assert reg.call(p, "get_market", {"marche_id": "M-FICTIF-2026-001"}).statut == "refuse"


def test_unauthorized_market_through_tool(reg, ctx):
    r = reg.call(ctx("tech_amenagement"), "get_market", {"marche_id": "M-FICTIF-2026-005"})
    assert r.statut == "refuse" and "introuvable ou non autorisé" in r.message


def test_invalid_params_rejected(reg, ctx):
    assert reg.call(ctx("agent_marches"), "get_market", {}).statut == "erreur"


# ---------------------------------------------------------------- N2
def test_n2_without_validation_changes_nothing(reg, ctx, session):
    r = reg.call(ctx("agent_marches"), "update_market", UPDATE)
    assert r.statut == "validation_requise" and r.validation_id
    assert r.apercu["changements"][0] == {"champ": "montant_estime_ttc", "avant": "350000.000", "apres": "360000.000"}
    m = session.get(Market, "M-FICTIF-2026-001")
    assert str(m.montant_estime_ttc) == "350000.000" and m.version == 1
    assert session.query(MarketEvent).count() == 0


def test_n2_pending_validation_cannot_execute(reg, ctx, session):
    vid = reg.call(ctx("agent_marches"), "update_market", UPDATE).validation_id
    r = reg.call(ctx("agent_marches"), "update_market", UPDATE, validation_id=vid)
    assert r.statut == "refuse" and "non approuvée" in r.message
    assert session.get(Market, "M-FICTIF-2026-001").version == 1


def test_n2_full_cycle_with_human_approval(reg, ctx, session, principal):
    vid = reg.call(ctx("agent_marches"), "update_market", UPDATE).validation_id
    approve_validation(session, principal("acheteur"), vid, approuve=True, motif="OK")
    r = reg.call(ctx("agent_marches"), "update_market", UPDATE, validation_id=vid)
    assert r.statut == "ok"
    m = session.get(Market, "M-FICTIF-2026-001")
    assert str(m.montant_estime_ttc) == "360000.000" and m.version == 2
    ev = session.query(MarketEvent).one()
    assert ev.piece == UPDATE["piece"] and ev.saisi_par == "agent_marches"
    # usage unique
    assert reg.call(ctx("agent_marches"), "update_market", UPDATE, validation_id=vid).statut == "refuse"


def test_n2_validation_bound_to_exact_parameters(reg, ctx, session, principal):
    vid = reg.call(ctx("agent_marches"), "update_market", UPDATE).validation_id
    approve_validation(session, principal("acheteur"), vid, approuve=True)
    altered = {**UPDATE, "modifications": {"montant_estime_ttc": "999999.000"}}
    r = reg.call(ctx("agent_marches"), "update_market", altered, validation_id=vid)
    assert r.statut == "refuse" and "diffèrent" in r.message
    assert str(session.get(Market, "M-FICTIF-2026-001").montant_estime_ttc) == "350000.000"


def test_n2_refused_if_market_changed_since_preview(reg, ctx, session, principal):
    v1 = reg.call(ctx("agent_marches"), "update_market", UPDATE).validation_id
    other = {**UPDATE, "modifications": {"objet": "FICTIF - objet modifié"}}
    v2 = reg.call(ctx("agent_marches"), "update_market", other).validation_id
    for v in (v1, v2):
        approve_validation(session, principal("acheteur"), v, approuve=True)
    assert reg.call(ctx("agent_marches"), "update_market", other, validation_id=v2).statut == "ok"
    r = reg.call(ctx("agent_marches"), "update_market", UPDATE, validation_id=v1)
    assert r.statut == "refuse" and "a changé" in r.message


def test_only_authorized_humans_can_approve(reg, ctx, session, principal):
    vid = reg.call(ctx("agent_marches"), "update_market", UPDATE).validation_id
    for user in ("dg", "tech_amenagement", "invite"):
        with pytest.raises(ValidationDecisionError):
            approve_validation(session, principal(user), vid, approuve=True)
    assert session.get(Validation, vid).statut == "en_attente"


def test_demandeur_ne_valide_jamais_sa_propre_demande(reg, ctx, session, principal):
    """Séparation des tâches (décision du 29/11) : même habilité, le demandeur ne peut pas approuver ni rejeter."""
    vid = reg.call(ctx("agent_marches"), "update_market", UPDATE).validation_id
    for approuve in (True, False):
        with pytest.raises(ValidationDecisionError, match="autre personne"):
            approve_validation(session, principal("agent_marches"), vid, approuve=approuve)
    assert session.get(Validation, vid).statut == "en_attente"
    assert session.query(AuditLog).filter_by(user_id="agent_marches", statut="refuse").count() >= 2
    approve_validation(session, principal("acheteur"), vid, approuve=True)
    assert reg.call(ctx("agent_marches"), "update_market", UPDATE, validation_id=vid).statut == "ok"


def test_rejected_validation_never_executes(reg, ctx, session, principal):
    vid = reg.call(ctx("agent_marches"), "update_market", UPDATE).validation_id
    approve_validation(session, principal("acheteur"), vid, approuve=False, motif="Pièce insuffisante")
    assert reg.call(ctx("agent_marches"), "update_market", UPDATE, validation_id=vid).statut == "refuse"
    with pytest.raises(ValidationDecisionError):
        approve_validation(session, principal("acheteur"), vid, approuve=True)


def test_update_market_cannot_touch_procedure_or_phase(reg, ctx):
    for field, value in (("procedure", "simplifiee"), ("phase", "attribue")):
        r = reg.call(ctx("agent_marches"), "update_market", {**UPDATE, "modifications": {field: value}})
        assert r.statut == "refuse" and "décision humaine" in r.message


def test_approval_is_not_a_tool(reg):
    names = {t["nom"] for t in reg.catalog()}
    assert not any(n in names for n in ("approve_validation", "approve", "valider", "validate"))


# ---------------------------------------------------------------- N3 : actions réservées
@pytest.mark.parametrize("action", ["attribuer", "signer", "payer", "notifier", "approuver", "ordonnancer", "eliminer",
                                    "award_contract", "sign_contract", "pay_invoice", "attribuer_marche"])
def test_reserved_actions_impossible(reg, ctx, action):
    r = reg.call(ctx("acheteur"), action, {"marche_id": "M-FICTIF-2026-001"})
    assert r.statut == "refuse"
    assert "réservée" in r.message or "inconnu" in r.message


def test_reserved_refusal_explains_and_proposes_preparation(reg, ctx):
    r = reg.call(ctx("acheteur"), "attribuer", {"marche_id": "M-FICTIF-2026-001"})
    assert "commission compétente" in r.donnees["preparation_proposee"]


@pytest.mark.parametrize("name", ["attribuer_marche", "sign_document", "payer_decompte", "approve_validation", "notifier"])
def test_registry_refuses_registering_reserved_tools(name):
    class M(BaseModel):
        pass

    with pytest.raises(ValueError, match="réservée"):
        ToolRegistry().register(ToolSpec(name, "x", M, M, Niveau.N1, ("passation",), ("service_marches",), lambda c, i: {}))


def test_no_registered_tool_executes_a_reserved_action(reg):
    from security.reserved import is_reserved_tool_name

    assert not any(is_reserved_tool_name(n) for n in reg.tools)
    assert set(RESERVED_ACTIONS).isdisjoint(reg.tools)


def test_log_event_cannot_record_a_decision(reg, ctx):
    r = reg.call(ctx("agent_marches"), "log_event", {"marche_id": "M-FICTIF-2026-001", "type": "attribuer",
                                                      "date_evenement": "2026-11-20", "piece": "PV FICTIF"})
    assert r.statut == "refuse" and "record_decision" in r.message


# ---------------------------------------------------------------- record_decision
DEC = {"marche_id": "M-FICTIF-2025-003", "type_decision": "attribuer", "auteur_id": "acheteur",
       "date_decision": "2025-05-20", "preuve_reference": "Décision FICTIVE n°7 du 20/05/2025"}


def test_record_decision_requires_authorized_author(reg, ctx):
    r = reg.call(ctx("agent_marches"), "record_decision", {**DEC, "auteur_id": "agent_marches"})
    assert r.statut == "refuse" and "habilité" in r.message


def test_record_decision_requires_proof(reg, ctx):
    assert reg.call(ctx("agent_marches"), "record_decision", {**DEC, "preuve_reference": ""}).statut == "erreur"


def test_record_decision_full_cycle(reg, ctx, session, principal):
    r = reg.call(ctx("agent_marches"), "record_decision", DEC)
    assert r.statut == "validation_requise" and session.query(Decision).count() == 0
    approve_validation(session, principal("acheteur"), r.validation_id, approuve=True)
    r2 = reg.call(ctx("agent_marches"), "record_decision", DEC, validation_id=r.validation_id)
    assert r2.statut == "ok"
    d = session.query(Decision).one()
    assert d.auteur_id == "acheteur" and d.enregistre_par == "agent_marches" and d.date_decision == date(2025, 5, 20)
    assert any("FICTIVES" in w for w in r2.donnees["avertissements"])


# ---------------------------------------------------------------- journal
def test_audit_is_complete_and_chained(reg, ctx, session, principal):
    reg.call(ctx("invite"), "get_market", {"marche_id": "M-FICTIF-2026-001"})       # refus
    vid = reg.call(ctx("agent_marches"), "update_market", UPDATE).validation_id     # demande
    approve_validation(session, principal("acheteur"), vid, approuve=True)          # validation humaine
    reg.call(ctx("agent_marches"), "update_market", UPDATE, validation_id=vid)      # exécution
    reg.call(ctx("acheteur"), "attribuer", {})                                      # tentative N3
    logs = session.query(AuditLog).order_by(AuditLog.id).all()
    assert [(l.type, l.statut) for l in logs] == [
        ("appel_outil", "refuse"), ("appel_outil", "validation_requise"), ("validation", "approuvee"),
        ("appel_outil", "ok"), ("appel_outil", "refuse"),
    ]
    assert logs[3].contenu["validation_id"] == vid
    assert verify_chain(session)


def test_audit_is_append_only(reg, ctx, session):
    reg.call(ctx("agent_marches"), "search_markets", {})
    log = session.query(AuditLog).first()
    log.statut = "falsifie"
    with pytest.raises(AuditTamperError):
        session.flush()
    session.rollback()
    session.delete(session.query(AuditLog).first())
    with pytest.raises(AuditTamperError):
        session.flush()
    session.rollback()


def test_audit_chain_detects_direct_db_tampering(reg, ctx, session):
    reg.call(ctx("agent_marches"), "search_markets", {})
    reg.call(ctx("agent_marches"), "get_market", {"marche_id": "M-FICTIF-2026-001"})
    session.execute(AuditLog.__table__.update().where(AuditLog.id == 1).values(statut="falsifie"))
    session.expire_all()
    with pytest.raises(AuditTamperError):
        verify_chain(session)
