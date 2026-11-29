"""Étape 5 : moteur de délais D01 à D15."""

from datetime import date

import pytest

from core.models import DeadlineComputation
from core.models import Validation
from security.guard import CallContext, approve_validation
from tools.deadlines.engine import HYPOTHESE_LABEL
from tools.deadlines.tools import _rules
from tools.registry import build_registry

REG = build_registry()
M_EXEC, M_RD, M_PS = "M-FICTIF-2025-003", "M-FICTIF-2024-004", "M-FICTIF-2026-001"
HYP_CAL = {"unite": "jours_calendaires", "inclusion_jour_initial": False, "report_jour_non_ouvrable": False}


@pytest.fixture
def run(session, principal):
    def _run(tool, params, user="agent_marches", agent="execution", validation_id=None):
        return REG.call(CallContext(session, principal(user), agent), tool, params, validation_id)
    return _run


@pytest.fixture
def n2(run, session, principal):
    """Cycle N2 complet : demande, approbation humaine, exécution."""
    def _n2(tool, params, user="agent_marches", approver=None, agent="execution"):
        r = run(tool, params, user=user, agent=agent)
        assert r.statut == "validation_requise", r.message
        if approver is None:  # séparation des tâches : un validateur habilité autre que le demandeur
            roles = session.get(Validation, r.validation_id).roles_validateurs
            approver = next(u for u in ("secretariat", "acheteur", "agent_marches", "financier", "juriste_2")
                            if u != user and set(principal(u).roles) & set(roles))
        approve_validation(session, principal(approver), r.validation_id, approuve=True)  # séparation des tâches
        r2 = run(tool, params, user=user, agent=agent, validation_id=r.validation_id)
        assert r2.statut == "ok", r2.message
        return r2
    return _n2


def deadline(run, code, marche, **kw):
    r = run("compute_deadline", {"code": code, "marche_id": marche, **kw})
    assert r.statut == "ok", r.message
    return r.donnees


# ---------------------------------------------------------------- référentiel
def test_referential_has_d01_to_d15_with_required_fields():
    data, rules = _rules()
    assert list(rules) == [f"D{i:02d}" for i in range(1, 16)]
    for r in rules.values():
        full = {**data["valeurs_par_defaut"], **r}
        for key in ("id", "intitule", "phase", "categorie", "declencheur", "piece", "duree", "unite", "sens", "borne",
                    "inclusion_jour_initial", "report_jour_non_ouvrable", "mode_suspension", "responsable",
                    "destinataires", "escalade"):
            assert key in full, (r["id"], key)
        assert full["categorie"] in ("reglementaire", "interne", "contractuel", "indicatif")
    assert rules["D15"]["categorie"] == "interne" and rules["D15"]["actif"] is False


# ---------------------------------------------------------------- données manquantes
@pytest.mark.parametrize("code", ["D06", "D08", "D09", "D10", "D11", "D12", "D13", "D14"])
def test_unit_not_in_source_gives_no_date(run, session, code):
    out = deadline(run, code, M_RD, date_declencheur="2026-10-01", piece_declencheur="Pièce FICTIVE")
    assert out["echeance"] is None
    assert out["statut"] in ("a_confirmer", "bloque_completude")


def test_d01_no_delay_in_published_art51_even_with_hypothesis(run):
    base = {"date_declencheur": "2026-11-23", "piece_declencheur": "Avis FICTIF : ouverture le 23/11/2026"}
    out = deadline(run, "D01", M_PS, **base, hypothese={"inclusion_jour_initial": True})
    assert out["statut"] == "a_confirmer" and out["echeance"] is None
    assert out["avertissements"][0].startswith("ÉCART entre le cahier des charges et le texte publié")


def test_d04_working_days_but_initial_day_inclusion_unknown(run):
    """D04 : art. 58 publié, « au minimum trois jours ouvrables » ; inclusion du jour de convocation non écrite."""
    base = {"date_declencheur": "2026-11-23", "piece_declencheur": "Avis FICTIF : ouverture le 23/11/2026"}
    assert deadline(run, "D04", M_PS, **base)["statut"] == "a_confirmer"
    incl = deadline(run, "D04", M_PS, **base, hypothese={"inclusion_jour_initial": True}, date_calcul="2026-11-10")
    excl = deadline(run, "D04", M_PS, **base, hypothese={"inclusion_jour_initial": False}, date_calcul="2026-11-10")
    assert (incl["echeance"], excl["echeance"]) == ("2026-11-17", "2026-11-16")  # 18/11 = férié FICTIF
    assert incl["statut"] == "hypothese_demonstration"
    assert HYPOTHESE_LABEL in incl["avertissements"][0]
    assert incl["parametres"]["inclusion_jour_initial"]["origine"] == HYPOTHESE_LABEL
    assert incl["parametres"]["unite"]["valeur"] == "jours_ouvrables"   # unité écrite dans la source


def test_d02_has_no_default_duration(run):
    out = deadline(run, "D02", M_PS, date_declencheur="2026-11-02", piece_declencheur="Avis FICTIF")
    assert out["echeance"] is None and any("aucune valeur par défaut" in m for m in out["informations_manquantes"])
    out = deadline(run, "D02", M_PS, date_declencheur="2026-11-02", piece_declencheur="Avis FICTIF",
                   duree_fixee={"valeur": 21, "unite": "jours_calendaires", "piece": "Avis FICTIF n°3"},
                   hypothese={"inclusion_jour_initial": False, "report_jour_non_ouvrable": False})
    assert out["echeance"] == "2026-11-23" and out["parametres"]["duree"]["origine"].startswith("fixé par l'acte")


def test_d03_thirty_days_from_published_article_53(run):
    """D03 : art. 53 publié, 30 jours au moins (15 en cas d'urgence dûment justifiée) ; unité non écrite."""
    base = {"date_declencheur": "2026-11-02", "piece_declencheur": "Avis FICTIF"}
    assert deadline(run, "D03", M_PS, **base)["statut"] == "a_confirmer"
    out = deadline(run, "D03", M_PS, **base, hypothese=HYP_CAL)
    assert out["parametres"]["duree"]["valeur"] == 30 and out["echeance"] == "2026-12-02"
    assert out["source"]["article"] == "53" and out["source"]["version"] == "JORT n° 22 du 18/03/2014 (texte initial)"
    urg = deadline(run, "D03", M_PS, **base, hypothese=HYP_CAL, cas_particulier=True)
    assert urg["echeance"] == "2026-11-17" and any("urgence" in w for w in urg["avertissements"])


def test_d08_trigger_unknown_and_d11_special_case(run):
    d08 = deadline(run, "D08", M_EXEC, date_declencheur="2026-11-02", piece_declencheur="Décompte FICTIF", hypothese=HYP_CAL)
    assert d08["statut"] == "a_confirmer" and d08["parametres"]["declencheur"]["valeur"] == "a_confirmer"
    d11 = deadline(run, "D11", M_EXEC, date_declencheur="2026-11-02", piece_declencheur="Constatation FICTIVE",
                   hypothese=HYP_CAL, cas_particulier=True)
    # art. 103 publié : 45 jours pour les bâtiments civils réalisés par le maître d'ouvrage délégué
    assert d11["echeance"] == "2026-12-17" and any("bâtiments civils" in w for w in d11["avertissements"])
    d11n = deadline(run, "D11", M_EXEC, date_declencheur="2026-11-02", piece_declencheur="Constatation FICTIVE",
                    hypothese=HYP_CAL)
    assert d11n["echeance"] == "2026-12-02"


def test_trigger_without_piece_is_not_used(run):
    out = deadline(run, "D09", M_RD, date_declencheur="2026-11-02", hypothese=HYP_CAL)
    assert out["statut"] == "en_attente_declencheur" and out["echeance"] is None


def test_unknown_hypothesis_key_rejected(run):
    r = run("compute_deadline", {"code": "D09", "marche_id": M_RD, "hypothese": {"duree_magique": 3}})
    assert r.statut == "erreur"


# ---------------------------------------------------------------- dossier complet
def test_complete_file_only_after_human_dated_finding(run, n2):
    # une date saisie ne suffit pas : il faut un constat humain
    out = deadline(run, "D14", M_RD, date_declencheur="2026-10-01", piece_declencheur="Bordereau FICTIF", hypothese=HYP_CAL)
    assert out["statut"] == "bloque_completude" and any("constat humain" in m for m in out["informations_manquantes"])
    assert run("confirm_completeness", {"marche_id": M_RD, "objet": "reglement_definitif",
                                        "date_constat": "2026-10-01", "pieces": []}).statut == "erreur"
    r = run("confirm_completeness", {"marche_id": M_RD, "objet": "reglement_definitif",
                                     "date_constat": "2099-01-01", "pieces": ["Décompte"]})
    assert r.statut == "refuse"
    n2("confirm_completeness", {"marche_id": M_RD, "objet": "reglement_definitif", "date_constat": "2026-10-01",
                                "pieces": ["Décompte définitif FICTIF", "PV de réception définitive FICTIF"]})
    out = deadline(run, "D14", M_RD, hypothese=HYP_CAL, date_calcul="2026-10-05")
    assert out["echeance"] == "2026-10-21" and out["declencheur"]["origine"] == "completude"
    # calcul à une date antérieure au constat : pas encore déclenché
    assert deadline(run, "D14", M_RD, hypothese=HYP_CAL, date_calcul="2026-09-30")["statut"] == "bloque_completude"


# ---------------------------------------------------------------- article 104 : D13 et D14 séparés
def test_d13_and_d14_are_separate(run, n2):
    d13 = deadline(run, "D13", M_RD, hypothese=HYP_CAL)
    assert d13["declencheur"]["evenement"] == "réception définitive" and d13["declencheur"]["date"] == "2026-09-15"
    assert d13["echeance"] == "2026-12-14" and d13["source"]["article"] == "104"
    d14 = deadline(run, "D14", M_RD, hypothese=HYP_CAL)
    assert d14["statut"] == "bloque_completude"    # la réception définitive ne déclenche PAS l'examen
    n2("confirm_completeness", {"marche_id": M_RD, "objet": "reglement_definitif", "date_constat": "2026-11-02",
                                "pieces": ["Dossier FICTIF"]})
    d14 = deadline(run, "D14", M_RD, hypothese=HYP_CAL)
    assert d14["echeance"] == "2026-11-22" and d14["source"]["article"] == "104"
    assert deadline(run, "D13", M_RD, hypothese=HYP_CAL)["echeance"] == "2026-12-14"   # inchangé


# ---------------------------------------------------------------- D15 inactif
D15_NOTE = {"code_regle": "D15", "note_reference": "Note DG FICTIVE n°2026-05", "note_date": "2026-11-02",
            "point_depart": "Réception du dossier complet par le secrétariat", "service_responsable": "Secrétariat FICTIF",
            "suspensions": "aucune"}


def test_d15_inactive_without_validated_note(run, n2):
    n2("confirm_completeness", {"marche_id": M_PS, "objet": "dossier_evaluation_secretariat",
                                "date_constat": "2026-11-16", "pieces": ["Dossier FICTIF"]}, agent="passation")
    out = deadline(run, "D15", M_PS, hypothese={"inclusion_jour_initial": False, "duree": 15, "unite": "jours_ouvrables"})
    assert out["statut"] == "inactif" and out["echeance"] is None


def test_d15_activation_rules(run, session, principal):
    # rôle non habilité
    assert run("activate_rule", D15_NOTE, user="agent_marches", agent="passation").statut == "refuse"
    # champ obligatoire manquant
    r = run("activate_rule", {k: v for k, v in D15_NOTE.items() if k != "suspensions"}, user="admin_juridique", agent="passation")
    assert r.statut == "erreur"
    # demande sans approbation : toujours inactif
    r = run("activate_rule", D15_NOTE, user="admin_juridique", agent="passation")
    assert r.statut == "validation_requise"
    assert deadline(run, "D15", M_PS)["statut"] == "inactif"
    # un autre profil ne peut pas valider
    with pytest.raises(PermissionError):
        approve_validation(session, principal("agent_marches"), r.validation_id, approuve=True)
    # une règle réglementaire ne peut pas être « activée »
    assert run("activate_rule", {**D15_NOTE, "code_regle": "D06"}, user="admin_juridique", agent="passation").statut == "refuse"


def test_d15_after_activation_is_internal_15_working_days(run, n2):
    n2("activate_rule", D15_NOTE, user="admin_juridique", approver="juriste_2", agent="passation")
    n2("confirm_completeness", {"marche_id": M_PS, "objet": "dossier_evaluation_secretariat",
                                "date_constat": "2026-11-16", "pieces": ["Dossier FICTIF"]}, agent="passation")
    out = deadline(run, "D15", M_PS, hypothese={"inclusion_jour_initial": False}, date_calcul="2026-11-20")
    assert out["echeance"] == "2026-12-08"          # 15 jours ouvrables, 18/11 férié FICTIF exclu
    assert out["etiquette"] == "interne" and out["source"]["texte"] == "Note DG FICTIVE n°2026-05"
    assert any("pas un délai prévu par le décret" in w for w in out["avertissements"])
    # à une date antérieure à la note : inactif
    assert deadline(run, "D15", M_PS, date_calcul="2026-10-30")["statut"] == "inactif"


# ---------------------------------------------------------------- contractuel, suspensions, historique
def test_d07_contractual_computed_from_contract(run):
    out = deadline(run, "D07", M_EXEC, date_calcul="2025-07-01")
    assert out["statut"] == "calcule" and out["echeance"] == "2025-11-29" and out["etiquette"] == "contractuelle"
    assert out["situation"] == "en_cours"
    assert deadline(run, "D07", M_EXEC, date_calcul="2025-12-15")["situation"] == "depassee"


def test_prorogation_and_suspension_require_validated_piece(run, n2):
    r = run("apply_suspension", {"marche_id": M_EXEC, "code_delai": "D07", "type": "prorogation", "jours": 30,
                                 "piece": "Avenant FICTIF n°1", "date_piece": "2025-10-01"})
    assert r.statut == "validation_requise"
    assert deadline(run, "D07", M_EXEC, date_calcul="2025-12-15")["echeance"] == "2025-11-29"  # pas encore validée
    n2("apply_suspension", {"marche_id": M_EXEC, "code_delai": "D07", "type": "prorogation", "jours": 30,
                            "piece": "Avenant FICTIF n°1", "date_piece": "2025-10-01"})
    out = deadline(run, "D07", M_EXEC, date_calcul="2025-12-15")
    assert out["echeance"] == "2025-12-29" and out["ajustements"][0]["effet_jours"] == 30
    # vue à une date antérieure à la pièce : prorogation ignorée
    assert deadline(run, "D07", M_EXEC, date_calcul="2025-09-01")["echeance"] == "2025-11-29"
    # une suspension exige un mode de computation (non écrit) → pas de date sans hypothèse
    n2("apply_suspension", {"marche_id": M_EXEC, "code_delai": "D07", "type": "suspension", "date_debut": "2025-08-01",
                            "date_fin": "2025-08-10", "piece": "OS d'arrêt FICTIF", "date_piece": "2025-08-01"})
    assert deadline(run, "D07", M_EXEC, date_calcul="2025-12-15")["statut"] == "a_confirmer"
    out = deadline(run, "D07", M_EXEC, date_calcul="2025-12-15", hypothese={"mode_suspension": "report_duree"})
    assert out["echeance"] == "2026-01-08"   # 29/12 + 10 jours de suspension
    assert out["statut"] == "hypothese_demonstration"


def test_history_is_kept(run, session):
    deadline(run, "D07", M_EXEC, date_calcul="2025-07-01")
    out = deadline(run, "D07", M_EXEC, date_calcul="2025-08-01")
    assert len(out["historique"]) == 1 and out["historique"][0]["echeance"] == "2025-11-29"
    rows = session.query(DeadlineComputation).order_by(DeadlineComputation.id).all()
    assert len(rows) == 2 and rows[1].remplace_id == rows[0].id


def test_steps_are_displayed(run):
    out = deadline(run, "D07", M_EXEC, date_calcul="2025-07-01")
    text = "\n".join(out["etapes"])
    assert "Déclencheur" in text and "180" in text and "2025-11-29" in text and "Situation" in text


# ---------------------------------------------------------------- liste des échéances
def test_list_deadlines_classifies_and_respects_rights(run):
    deadline(run, "D07", M_EXEC, date_calcul="2025-11-26")
    deadline(run, "D13", M_RD, hypothese=HYP_CAL, date_calcul="2026-12-20")
    r = run("list_deadlines", {"date_calcul": "2026-12-20"}, user="dg", agent="direction")
    assert r.statut == "ok"
    assert {i["code"] for i in r.donnees["depassees"]} == {"D07", "D13"}
    r = run("list_deadlines", {"date_calcul": "2025-11-27", "horizon_jours": 5})
    assert [i["code"] for i in r.donnees["proches"]] == ["D07"]
    r = run("list_deadlines", {"date_calcul": "2026-12-20"}, user="tech_amenagement", agent="execution")
    assert {i["marche_id"] for v in ("depassees", "proches", "autres") for i in r.donnees[v]} == {M_EXEC}
    assert any("indicatif" in w for w in r.donnees["avertissements"])
