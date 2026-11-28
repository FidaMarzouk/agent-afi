"""Étape 4 : seuils art. 50 (tests aux bornes), commissions, quorum, gel des critères, versions des règles."""

from datetime import date

import pytest
import yaml

from tools.registry import build_registry
from tools.rules import engine
from tools.rules.repository import RuleRepository, RuleUnavailable
from security.guard import CallContext

REPO = RuleRepository()

# (nature, secteur, min, max) : les quatre catégories du cahier des charges
CATEGORIES = [
    ("travaux", "autre", 200000, 500000),
    ("etudes", "tic", 100000, 200000),
    ("fournitures_biens", "tic", 100000, 200000),
    ("services", "tic", 100000, 200000),
    ("fournitures_biens", "autre", 100000, 300000),
    ("services", "autre", 100000, 300000),
    ("etudes", "autre", 50000, 100000),
]


@pytest.mark.parametrize("nature,secteur,lo,hi", CATEGORIES)
def test_threshold_bounds(nature, secteur, lo, hi):
    cases = {
        lo - 0.001: "hors_fourchette",
        lo: "a_confirmer",
        lo + 0.001: "compatible",
        (lo + hi) / 2: "compatible",
        hi - 0.001: "compatible",
        hi: "a_confirmer",
        hi + 0.001: "hors_fourchette",
    }
    for montant, attendu in cases.items():
        out = engine.check_threshold(REPO, nature, secteur, f"{montant:.3f}")
        assert out.resultat == attendu, (nature, secteur, montant, out.resultat)
        assert out.sources[0].article == "50" and out.sources[0].version == "JORT n° 22 du 18/03/2014 (texte initial)"
        assert any("acheteur public" in w for w in out.avertissements)


def test_four_distinct_categories():
    codes = {engine.classify_purchase(REPO, n, s).resultat for n, s, _, _ in CATEGORIES}
    assert codes == {"travaux", "etudes_fournitures_tic", "fournitures_services_autres", "etudes_autres"}


def test_demo_350k_travaux_compatible_with_art_50_and_51():
    out = engine.check_threshold(REPO, "travaux", "autre", "350000")
    assert out.resultat == "compatible"
    assert [s.article for s in out.sources] == ["50", "51"]
    assert any("validation juridique" in w for w in out.avertissements)
    assert out.calculs  # détail affiché


def test_bound_reports_missing_information():
    out = engine.check_threshold(REPO, "travaux", "autre", "500000")
    assert out.resultat == "a_confirmer"
    assert any("bornes" in m for m in out.informations_manquantes)


def test_out_of_range_deduces_no_other_procedure():
    out = engine.check_threshold(REPO, "travaux", "autre", "650000")
    assert out.resultat == "hors_fourchette"
    assert "procedure" not in out.donnees
    assert any("aucune déduction" in w for w in out.avertissements)


@pytest.mark.parametrize("kwargs,manque", [
    ({"nature": None, "secteur": "autre", "montant": "350000"}, "nature"),
    ({"nature": "travaux", "secteur": None, "montant": "350000"}, "secteur"),
    ({"nature": "travaux", "secteur": "autre", "montant": None}, "valeur estimée"),
    ({"nature": "travaux", "secteur": "autre", "montant": "350000", "base_montant": "HT"}, "TTC"),
    ({"nature": "travaux", "secteur": "autre", "montant": "abc"}, "valeur estimée"),
])
def test_missing_data_gives_a_confirmer(kwargs, manque):
    out = engine.check_threshold(REPO, **kwargs)
    assert out.resultat == "a_confirmer"
    assert any(manque in m for m in out.informations_manquantes)


def test_title_alone_never_classifies():
    out = engine.classify_purchase(REPO, None, None, intitule="Travaux de voirie")
    assert out.resultat == "a_confirmer"
    assert any("intitulé" in w for w in out.avertissements)


# ---------------------------------------------------------------- commissions
@pytest.mark.parametrize("operation", ["ouverture", "evaluation", "proposition_attribution", "avenant", "probleme_litige"])
def test_simplified_procedure_uses_specific_purchasing_commission(operation):
    out = engine.identify_commission(REPO, "simplifiee", operation)
    assert out.donnees["denomination"] == "Commission d'achats spécifique aux marchés à procédure simplifiée"
    assert out.sources[0].article == "51"


def test_commissions_are_never_merged():
    ouverture = engine.identify_commission(REPO, "autre", "ouverture")
    evaluation = engine.identify_commission(REPO, "autre", "evaluation")
    controle = engine.identify_commission(REPO, "autre", "avis_rapport_evaluation")
    names = {ouverture.donnees["code"], evaluation.donnees["code"], controle.donnees["code"]}
    assert names == {"commission_ouverture", "commission_evaluation", "commission_controle"}
    assert ouverture.sources[0].article == "58" and "3 membres" in ouverture.donnees["composition"]
    assert evaluation.resultat == "identifiee" and evaluation.sources[0].article == "63"   # art. 63 publié
    assert "Commission d'ouverture des offres" in evaluation.donnees["organes_a_ne_pas_confondre"]


def test_control_commission_competence_thresholds_a_confirmer():
    out = engine.identify_commission(REPO, "simplifiee", "avis_rapport_evaluation")
    assert out.donnees["code"] == "commission_controle"
    assert out.resultat == "identifiee_competence_a_confirmer"
    assert out.sources[0].article == "72"
    rd = engine.identify_commission(REPO, "simplifiee", "reglement_definitif")
    assert rd.sources[0].article == "104"


def test_internal_commission_never_gets_article_51_powers():
    for op in engine.OPERATIONS:
        for proc in ("simplifiee", "autre"):
            out = engine.identify_commission(REPO, proc, op)
            assert out.donnees.get("code") not in ("commission_interne_controle_afi", "secretariat_permanent")


def test_unknown_procedure_or_unparametrised_case():
    assert engine.identify_commission(REPO, None, "ouverture").resultat == "a_confirmer"
    assert engine.identify_commission(REPO, "autre", "avenant").resultat == "a_confirmer"
    assert engine.identify_commission(REPO, "simplifiee", "attribuer").resultat == "a_confirmer"


# ---------------------------------------------------------------- quorum (jour férié FICTIF le 2026-11-18)
QUORUM_OK = dict(date_ouverture=date(2026, 11, 23), date_limite_offres=date(2026, 11, 23),
                 membres_total=5, membres_presents=3, president_present=True)


@pytest.mark.parametrize("convocation,attendu", [
    (date(2026, 11, 16), "conforme"),       # 17, 19, 20 : 3 jours ouvrables même en excluant le jour de convocation
    (date(2026, 11, 17), "a_confirmer"),    # 2 ou 3 selon l'inclusion du jour de convocation (18 = férié FICTIF)
    (date(2026, 11, 19), "non_conforme"),   # au plus 2
])
def test_convocation_three_working_days(convocation, attendu):
    """Commission d'ouverture (art. 58 publié : « au minimum trois jours ouvrables »)."""
    out = engine.check_quorum(REPO, "commission_ouverture", date_convocation=convocation, **QUORUM_OK)
    assert out.donnees["controles"]["convocation"] == attendu
    assert out.resultat == attendu
    assert out.calculs and out.sources[0].article == "58"


@pytest.mark.parametrize("convocation,attendu_cahier,attendu_final", [
    (date(2026, 11, 16), "conforme", "a_confirmer"),        # conforme selon le cahier, mais conflit avec l'art. 51 publié
    (date(2026, 11, 19), "non_conforme", "non_conforme"),   # non conforme selon les DEUX lectures (3/5 présents)
])
def test_specific_commission_conflict_between_cahier_and_published_text(convocation, attendu_cahier, attendu_final):
    out = engine.check_quorum(REPO, "commission_achats_specifique", date_convocation=convocation, **QUORUM_OK)
    assert out.donnees["controles"]["convocation"] == attendu_cahier
    assert out.donnees["controles_selon_texte_publie"]["quorum"] == "non_conforme"   # le texte publié exige tous les membres
    assert out.resultat == attendu_final
    assert out.avertissements[0].startswith("CONFLIT DE SOURCES non tranché")
    assert any("arbitrage juridique" in m for m in out.informations_manquantes)


def test_specific_commission_all_members_present_still_a_confirmer():
    kw = {**QUORUM_OK, "membres_total": 4, "membres_presents": 4}
    out = engine.check_quorum(REPO, "commission_achats_specifique", date_convocation=date(2026, 11, 16), **kw)
    assert out.donnees["controles_selon_texte_publie"]["quorum"] == "conforme"
    assert out.resultat == "a_confirmer"   # jamais « conforme » tant que le conflit n'est pas arbitré


@pytest.mark.parametrize("presents,president,attendu", [(3, True, "conforme"), (2, True, "non_conforme"),
                                                        (3, False, "non_conforme"), (5, False, "non_conforme")])
def test_majority_and_president(presents, president, attendu):
    kw = {**QUORUM_OK, "membres_presents": presents, "president_present": president}
    out = engine.check_quorum(REPO, "commission_ouverture", date_convocation=date(2026, 11, 16), **kw)
    assert out.donnees["controles"]["quorum"] == attendu


def test_session_must_be_on_deadline_day():
    kw = {**QUORUM_OK, "date_limite_offres": date(2026, 11, 20)}
    out = engine.check_quorum(REPO, "commission_ouverture", date_convocation=date(2026, 11, 16), **kw)
    assert out.donnees["controles"]["seance"] == "non_conforme" and out.resultat == "non_conforme"


def test_opening_commission_rules_come_from_published_article_58():
    out = engine.check_quorum(REPO, "commission_ouverture", date_convocation=date(2026, 11, 2), **QUORUM_OK)
    assert out.resultat == "conforme" and out.sources[0].article == "58"
    assert out.sources[0].version == "JORT n° 22 du 18/03/2014 (texte initial)"


def test_unknown_commission_quorum_is_a_confirmer():
    out = engine.check_quorum(REPO, "commission_evaluation", date_convocation=date(2026, 11, 2), **QUORUM_OK)
    assert out.resultat == "a_confirmer"


def test_quorum_outside_calendar_coverage():
    kw = {**QUORUM_OK, "date_ouverture": date(2030, 1, 10), "date_limite_offres": date(2030, 1, 10)}
    out = engine.check_quorum(REPO, "commission_ouverture", date_convocation=date(2030, 1, 2), **kw)
    assert out.donnees["controles"]["convocation"] == "a_confirmer"


# ---------------------------------------------------------------- gel des critères
PUBLIEE = {"source": "CdC FICTIF", "criteres": [{"code": "C1", "ponderation": 40}, {"code": "C2", "ponderation": 60}]}


def test_criteria_added_after_deadline_blocked():
    out = engine.check_criteria_freeze(PUBLIEE, date(2026, 11, 10),
                                       PUBLIEE["criteres"] + [{"code": "C3", "ponderation": 10}], date(2026, 11, 12))
    assert out.resultat == "non_conforme" and out.donnees["bloque"] and "ajout : C3" in out.donnees["ecarts"]


def test_weight_or_subcriterion_changed_after_deadline_blocked():
    prop = [{"code": "C1", "ponderation": 50, "sous_criteres": [{"code": "a", "ponderation": 10}]},
            {"code": "C2", "ponderation": 60}]
    out = engine.check_criteria_freeze(PUBLIEE, date(2026, 11, 10), prop, date(2026, 11, 11))
    assert out.resultat == "non_conforme"
    assert set(out.donnees["ecarts"]) == {"ajout : C1.a", "C1 : ponderation 40 → 50"}


def test_unchanged_criteria_conforme_and_missing_methodology():
    assert engine.check_criteria_freeze(PUBLIEE, date(2026, 11, 10), PUBLIEE["criteres"], date(2026, 11, 12)).resultat == "conforme"
    assert engine.check_criteria_freeze(None, None, [], date(2026, 11, 12)).resultat == "a_confirmer"


# ---------------------------------------------------------------- versions des règles
def _write(tmp_path, name, **doc):
    (tmp_path / name).write_text(yaml.safe_dump(doc, allow_unicode=True), encoding="utf-8")


def test_rule_version_chosen_by_date_and_draft_never_applied(tmp_path):
    _write(tmp_path, "a.yaml", id="R", version="v1", statut="en_vigueur", date_effet="2014-03-18", date_fin="2018-05-15", v=1)
    _write(tmp_path, "b.yaml", id="R", version="v2", statut="en_vigueur", date_effet="2018-05-15", v=2)
    _write(tmp_path, "c.yaml", id="R", version="projet-2026", statut="projet", date_effet="2026-01-01", v=3)
    repo = RuleRepository(tmp_path)
    assert repo.get("R", date(2016, 6, 1))["v"] == 1
    assert repo.get("R", date(2020, 1, 1))["v"] == 2
    assert repo.get("R", date(2026, 11, 28))["v"] == 2   # le projet n'est jamais appliqué
    with pytest.raises(RuleUnavailable):
        repo.get("R", date(2010, 1, 1))


def test_only_draft_versions_unavailable(tmp_path):
    _write(tmp_path, "c.yaml", id="R", version="projet", statut="projet", date_effet="2026-01-01")
    with pytest.raises(RuleUnavailable):
        RuleRepository(tmp_path).get("R")


def test_all_business_rules_flagged_pending_validation():
    for rid in ("SEUILS-ART50", "COMMISSIONS", "QUORUM"):
        assert REPO.get(rid)["statut"] == "en_attente_de_validation"


# ---------------------------------------------------------------- via le garde-fou
def test_rule_tools_through_guard(session, principal):
    reg = build_registry()
    ctx = CallContext(session, principal("agent_marches"), "passation")
    r = reg.call(ctx, "check_threshold", {"nature": "travaux", "secteur": "autre", "montant": "350000"})
    assert r.statut == "ok" and r.donnees["resultat"] == "compatible"
    r = reg.call(ctx, "check_criteria_freeze", {"marche_id": "M-FICTIF-2026-002", "date_proposition": "2026-11-20",
                                                 "criteres_proposes": [{"code": "C4", "ponderation": 5}]})
    assert r.donnees["resultat"] == "non_conforme"
    # la DG n'a pas accès aux outils de passation
    dg = CallContext(session, principal("dg"), "direction")
    assert reg.call(dg, "check_threshold", {}).statut == "refuse"
    # un utilisateur sans droit sur le marché ne peut pas contrôler ses critères
    tech = CallContext(session, principal("tech_amenagement"), "passation")
    assert reg.call(tech, "check_criteria_freeze", {"marche_id": "M-FICTIF-2026-002", "date_proposition": "2026-11-20",
                                                     "criteres_proposes": []}).statut == "refuse"


def test_threshold_before_entry_into_force_is_a_confirmer():
    """Art. 193 : décret en vigueur au 1er juin 2014 ; aucune règle paramétrée avant."""
    out = engine.check_threshold(REPO, "travaux", "autre", "350000", date_reference=date(2014, 5, 1))
    assert out.resultat == "a_confirmer" and out.informations_manquantes
