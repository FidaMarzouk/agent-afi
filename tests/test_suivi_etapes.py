"""BF10 (transmissions aux commissions) et BF11 (approbation, signature, notification, garanties) : lecture et pièces."""

from datetime import date

from agents.orchestrator.chat import ChatEngine, ChatIn
from core.models import Completeness, MarketEvent
from security.guard import CallContext
from tools.registry import build_registry

REG = build_registry()


def call(session, p, name, params):
    return REG.call(CallContext(session, p, "passation"), name, params)


def test_suivi_controle(session, principal):
    p = principal("agent_marches")
    r = call(session, p, "suivi_controle", {"marche_id": "M-FICTIF-2026-002", "date_calcul": "2026-11-29"})
    assert r.statut == "ok", r.message
    d = r.donnees["donnees"]
    assert d["etat"] == "en attente d'avis" and d["reserves_ouvertes"] == 1 and len(d["chronologie"]) == 4
    assert d["echeance_avis"] == "2026-12-15"            # complément du 25/11 + 20 jours (art. 72)
    assert any("Constat humain" in m for m in r.donnees["informations_manquantes"])
    # constat humain de complétude enregistré : il fait foi ; avis rendu ensuite
    session.add(Completeness(market_id="M-FICTIF-2026-002", objet="dossier_controle", date_constat=date(2026, 11, 26),
                             pieces=["rapport"], constate_par="secretariat"))
    session.add(MarketEvent(market_id="M-FICTIF-2026-002", type="avis_controle", date_evenement=date(2026, 12, 10),
                            piece="avis n° 3 (FICTIF)", details={"sens": "favorable"}, saisi_par="agent_marches"))
    session.flush()
    d = call(session, p, "suivi_controle", {"marche_id": "M-FICTIF-2026-002"}).donnees["donnees"]
    assert d["etat"] == "avis rendu" and d["avis"] == "favorable" and d["dossier_complet_le"] == "2026-11-26"


def test_suivi_contractualisation(session, principal):
    r = call(session, principal("agent_marches"), "suivi_contractualisation", {"marche_id": "M-FICTIF-2025-003"})
    assert r.statut == "ok"
    et = {e["etape"]: e for e in r.donnees["donnees"]["etapes"]}
    assert all(et[k]["faite"] and et[k]["piece"] for k in ("approbation", "signature", "notification"))
    assert not et["cautionnement_definitif"]["faite"]
    assert any("Cautionnement définitif" in m for m in r.donnees["informations_manquantes"])
    r2 = call(session, principal("agent_marches"), "suivi_contractualisation", {"marche_id": "M-FICTIF-2026-001"})
    assert "manque" in r2.donnees["resultat"]


def test_rights_and_chat(session, principal):
    assert call(session, principal("invite"), "suivi_controle", {"marche_id": "M-FICTIF-2026-002"}).statut == "refuse"
    e = ChatEngine(REG, None, "test")
    out = e.answer(session, principal("agent_marches"), ChatIn(message="Où en est le dossier M-FICTIF-2026-002 à la commission de contrôle ?"))
    assert out.intention == "suivi_controle" and out.agent == "passation" and "2026-12-15" in out.reponse
    out = e.answer(session, principal("agent_marches"), ChatIn(message="Le marché M-FICTIF-2025-003 : approbation, signature et notification ?"))
    assert out.intention == "suivi_contractualisation" and "NON" in out.reponse
