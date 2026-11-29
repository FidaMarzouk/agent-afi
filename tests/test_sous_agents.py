"""Architecture : orchestrateur qui délègue, sous-agents Passation / Exécution / Direction limités à LEURS outils."""

from langchain_core.messages import AIMessage

from agents.orchestrator.chat import ChatEngine, ChatIn, ChatOut
import pytest

import core.llm
from core.config import Settings
from core.llm import FakeChatModel
from core.models import AuditLog
from tools.registry import build_registry


@pytest.fixture
def moteur_local(monkeypatch):
    """Moteur local autorisé à recevoir des données internes (règle 10), comme Ollama sur le poste."""
    local = Settings(llm_provider="openai", llm_base_url="http://localhost:11434/v1",
                     llm_allowed_confidentiality=["public", "interne"])
    monkeypatch.setattr(core.llm, "get_settings", lambda: local)


def engine(llm=None):
    return ChatEngine(build_registry(), llm, "test")


def test_sub_agents_have_their_own_tools():
    e = engine()
    assert set(e.sous_agents) == {"passation", "execution", "direction"}
    assert "compute_penalties" in e.execution.outils and "compute_penalties" not in e.passation.outils
    assert "compute_kpi" in e.direction.outils and "update_market" not in e.direction.outils   # DG en lecture seule
    for a in e.sous_agents.values():
        assert len(a.outils) < len(e.reg.tools) and a.mission and a.delegation
        assert all(n in e.reg.tools for n in a.outils)


def test_tool_outside_scope_refused_and_logged(session, principal):
    e = engine()
    out = ChatOut(reponse="", etiquette="interne")
    r = e.passation.call(session, principal("agent_marches"), out, "compute_penalties", {"marche_id": "M-FICTIF-2025-003"})
    assert r.statut == "refuse" and "hors du périmètre" in r.message
    log = session.query(AuditLog).filter_by(outil="compute_penalties", agent="passation").one()
    assert log.statut == "refuse"
    ok = e.execution.call(session, principal("agent_marches"), out, "compute_penalties", {"marche_id": "M-FICTIF-2025-003"})
    assert ok.statut == "ok" and out.outils[-1]["agent"] == "execution"


def test_deterministic_routing_delegates(session, principal):
    e, p = engine(), principal("agent_marches")
    cases = [("Marché de travaux de 350 000 DT TTC, secteur autre : procédure simplifiée ?", "passation"),
             ("Le marché est réalisé à 40 %, alors que 65 % du délai contractuel est écoulé. Analyse la situation.", "execution"),
             ("Présente les marchés les plus critiques pour la Direction Générale", "direction")]
    for msg, agent in cases:
        out = e.answer(session, principal("dg") if agent == "direction" else p, ChatIn(message=msg))
        assert out.agent == agent, (msg, out.agent)
        assert all(o["agent"] == agent for o in out.outils), out.outils     # aucun outil appelé par un autre agent


def test_llm_orchestrator_delegates_and_sub_agent_uses_only_its_tools(session, principal, moteur_local):
    llm = FakeChatModel(responses=[
        AIMessage(content="", tool_calls=[{"name": "confier_passation", "id": "t1",
                                            "args": {"demande": "Travaux 350 000 DT TTC, secteur autre : procédure simplifiée ?"}}]),
        AIMessage(content="", tool_calls=[
            {"name": "check_threshold", "id": "t2", "args": {"nature": "travaux", "secteur": "autre", "montant": "350000"}},
            {"name": "compute_kpi", "id": "t3", "args": {}}]),                       # hors périmètre de la passation
        "Montant compatible avec la procédure simplifiée (art. 50).",              # fin du sous-agent
        "Le montant est compatible ; choix final de l'acheteur public.",           # réponse de l'orchestrateur
    ])
    out = engine(llm).answer(session, principal("agent_marches"),
                             ChatIn(message="Marché de travaux de 350 000 DT TTC : procédure simplifiée ?"))
    assert out.agent == "passation" and out.reponse.startswith("Le montant est compatible")
    used = {(o["outil"], o["agent"], o["statut"]) for o in out.outils}
    assert ("check_threshold", "passation", "ok") in used
    assert ("compute_kpi", "passation", "refuse") in used
    assert any(s.article == "50" for s in out.sources)


def test_llm_orchestrator_cannot_call_business_tool_directly(session, principal, moteur_local):
    llm = FakeChatModel(responses=[
        AIMessage(content="", tool_calls=[{"name": "update_market", "id": "t1",
                                            "args": {"marche_id": "M-FICTIF-2026-001", "modifications": {"objet": "x"}}}]),
        "Je dois passer par le sous-agent compétent.",
    ])
    out = engine(llm).answer(session, principal("agent_marches"), ChatIn(message="Modifie l'objet du marché M-FICTIF-2026-001"))
    assert not any(o["outil"] == "update_market" for o in out.outils)    # jamais exécuté par l'orchestrateur
    assert out.agent == "orchestrateur"


def test_internal_data_never_sent_to_external_llm(session, principal, monkeypatch):
    """Règle 10 : moteur externe → aucun appel LLM, repli déterministe signalé."""
    monkeypatch.setattr(core.llm, "get_settings", lambda: Settings(llm_provider="openai",
                                                                    llm_base_url="https://openrouter.ai/api/v1"))
    llm = FakeChatModel(responses=["ne doit jamais être lu"])
    out = engine(llm).answer(session, principal("agent_marches"), ChatIn(message="Travaux 350 000 DT TTC : procédure simplifiée ?"))
    assert out.agent == "passation" and "ne doit jamais" not in out.reponse
    assert any("ConfidentialityError" in w for w in out.avertissements)


def test_team_answers_go_through_sub_agents(session, principal):
    """PV, pénalités, échéances, commission : traités par le sous-agent compétent, outils sous SON nom."""
    e, p = engine(), principal("agent_marches")
    cases = [("Prépare le PV d'ouverture du marché M-FICTIF-2026-001", "passation"),
             ("Calcule les pénalités du marché M-FICTIF-2025-003", "execution"),
             ("Quelles sont les échéances du règlement définitif du marché M-FICTIF-2024-004 ?", "execution"),
             ("Quelle commission ouvre les offres en procédure simplifiée ?", "passation")]
    for msg, agent in cases:
        out = e.answer(session, p, ChatIn(message=msg))
        assert out.agent == agent, (msg, out.agent, out.intention)
        assert all(o["agent"] == agent for o in out.outils), (msg, out.outils)   # échéances : lecture du référentiel, sans outil
    import agents.orchestrator.chat as chat
    for name in ("_pv", "_penalites", "_echeances", "_commission"):
        assert not hasattr(chat.ChatEngine, name)
