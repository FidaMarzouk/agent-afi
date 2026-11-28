"""Étape 2 : schémas, base, marchés fictifs, lecture selon les droits."""

import pytest

from core.context import UnknownUserError
from core.models import Market
from core.schemas import Etiquette, ReponseSousAgent, Source
from tools.markets.service import MarketNotFound, get_market, list_events, search_markets


def ids(markets):
    return {m.id for m in markets}


def test_fixtures_are_all_fictive(session):
    markets = session.query(Market).all()
    assert 3 <= len(markets) <= 5
    assert all(m.fictif and "FICTIF" in m.objet for m in markets)


def test_service_marches_sees_everything(session, principal):
    assert len(search_markets(session, principal("agent_marches"))) == 5


def test_direction_technique_sees_only_its_direction_and_level(session, principal):
    p = principal("tech_amenagement")
    assert ids(search_markets(session, p)) == {"M-FICTIF-2026-001", "M-FICTIF-2025-003"}
    with pytest.raises(MarketNotFound):
        get_market(session, p, "M-FICTIF-2024-004")  # autre direction


def test_confidentiality_level_enforced(session, principal):
    p = principal("admin_juridique")  # toutes directions mais niveau "interne"
    seen = ids(search_markets(session, p))
    assert "M-FICTIF-2026-002" not in seen and "M-FICTIF-2026-005" not in seen
    with pytest.raises(MarketNotFound):
        get_market(session, p, "M-FICTIF-2026-005")


def test_user_without_rights_sees_nothing(session, principal):
    p = principal("invite")
    assert search_markets(session, p) == []
    with pytest.raises(MarketNotFound):
        get_market(session, p, "M-FICTIF-2026-001")
    with pytest.raises(MarketNotFound):
        list_events(session, p, "M-FICTIF-2026-001")


def test_not_found_and_unauthorized_are_indistinguishable(session, principal):
    p = principal("invite")
    with pytest.raises(MarketNotFound) as e1:
        get_market(session, p, "M-FICTIF-2026-001")
    with pytest.raises(MarketNotFound) as e2:
        get_market(session, p, "M-INEXISTANT")
    assert "introuvable ou non autorisé" in str(e1.value) and "introuvable ou non autorisé" in str(e2.value)


def test_search_filters_combine_with_rights(session, principal):
    p = principal("tech_amenagement")
    assert ids(search_markets(session, p, nature="travaux", phase="execution")) == {"M-FICTIF-2025-003"}
    assert search_markets(session, p, texte="mobilier") == []  # existe, mais pas dans ses droits


def test_unknown_user_rejected(session, principal):
    with pytest.raises(UnknownUserError):
        principal("pirate")


def test_principal_is_immutable(principal):
    p = principal("invite")
    with pytest.raises(Exception):
        p.roles = ("direction_generale",)


def test_response_contract_defaults_to_a_confirmer():
    r = ReponseSousAgent(reponse="x", etiquette=Etiquette.legale, sources=[Source(texte="Décret 2014-1039")])
    assert r.sources[0].article == "a_confirmer" and r.sources[0].version == "a_confirmer"
    assert set(ReponseSousAgent.model_fields) >= {
        "reponse", "etiquette", "sources", "calculs", "actions_proposees", "informations_manquantes", "avertissements"
    }
