"""Catalogue des jeux de données exportables. Le LLM CHOISIT un jeu et des filtres ; le CODE extrait les données.

Chaque jeu applique les droits existants (rôle, direction, niveau de confidentialité) : on n'exporte que ce que
l'utilisateur peut déjà voir.
"""

from dataclasses import dataclass, field
from datetime import date
from typing import Any, Callable

from sqlalchemy import select
from sqlalchemy.orm import Session

from core.context import Principal
from core.models import Chunk, DeadlineComputation, Market, PlanItem, Validation
from security.permissions import _conf_allowed, market_read_filter
from tools.markets.service import search_markets


@dataclass
class Colonne:
    cle: str
    libelle: str
    type: str = "texte"  # texte | nombre | date


@dataclass
class Jeu:
    nom: str
    titre: str
    description: str
    colonnes: list[Colonne]
    filtres: dict[str, str]  # nom du filtre → description
    source: str
    extraire: Callable[[Session, Principal, dict], list[dict]]
    confidentialite: str = "interne"
    avertissements: list[str] = field(default_factory=list)


class DatasetRefused(PermissionError):
    pass


JALONS_PLAN = [("cahier_des_charges", "Cahier des charges"), ("annonce", "Publication"), ("ouverture", "Ouverture des offres"),
               ("commission_achats", "Commission d'achats"), ("transmission_commission_marches", "Transmission commission des marchés"),
               ("transmission_pdg", "Transmission au PDG"), ("avis", "Avis"), ("publication_resultats", "Publication des résultats"),
               ("notification", "Notification"), ("demarrage", "Démarrage")]


def _contains(v: Any, needle: str | None) -> bool:
    return needle is None or needle.strip().lower() in str(v or "").lower()


def _plan(session: Session, p: Principal, f: dict) -> list[dict]:
    if "interne" not in _conf_allowed(p) or not p.roles:
        raise DatasetRefused("Le plan prévisionnel est une donnée interne : vos droits ne permettent pas de l'exporter.")
    rows = []
    for it in session.scalars(select(PlanItem).order_by(PlanItem.categorie, PlanItem.numero)):
        if f.get("annee") and str(it.annee) != str(f["annee"]):
            continue
        if f.get("categorie") and it.categorie != f["categorie"]:
            continue
        if not (_contains(it.procedure, f.get("procedure")) and _contains(it.financement, f.get("financement"))
                and _contains(it.objet, f.get("objet"))):
            continue
        r = {"id": it.id, "categorie": "Appel d'offres" if it.categorie == "appel_offres" else "Consultation",
             "numero": it.numero, "objet": it.objet, "cout_estime_kdt": it.cout_estime_kdt,
             "delai_execution_jours": it.delai_execution_jours, "mode_passation": it.mode_passation,
             "procedure": it.procedure, "financement": it.financement, "anomalies": " ; ".join(it.anomalies)}
        for code, _ in JALONS_PLAN:
            j = (it.jalons or {}).get(code) or {}
            r[code] = j.get("mois") or j.get("brut") or ""
        rows.append(r)
    return rows


def _marches(session: Session, p: Principal, f: dict) -> list[dict]:
    out = []
    for m in search_markets(session, p, f.get("texte"), f.get("phase"), f.get("nature")):
        out.append({"id": m.id, "objet": m.objet, "nature": m.nature, "secteur": m.secteur,
                    "montant_estime_ttc": m.montant_estime_ttc, "procedure": m.procedure or "à décider", "phase": m.phase,
                    "direction": m.direction, "date_limite_offres": m.date_limite_offres})
    return out


def _echeances(session: Session, p: Principal, f: dict) -> list[dict]:
    stmt = (select(DeadlineComputation).join(Market, Market.id == DeadlineComputation.market_id)
            .where(market_read_filter(p)).order_by(DeadlineComputation.id))
    latest: dict[tuple, DeadlineComputation] = {}
    for dc in session.scalars(stmt):
        latest[(dc.market_id, dc.code_delai)] = dc
    today = date.today()
    out = []
    for (mid, code), dc in sorted(latest.items()):
        etat = ("sans échéance" if dc.echeance is None else "dépassée" if dc.echeance < today else "à venir")
        if f.get("etat") and f["etat"] != etat:
            continue
        out.append({"marche_id": mid, "code": code, "intitule": dc.detail.get("intitule"), "echeance": dc.echeance,
                    "statut_calcul": dc.statut, "etat": etat, "date_calcul": dc.date_calcul})
    return out


def _validations(session: Session, p: Principal, f: dict) -> list[dict]:
    out = []
    for v in session.scalars(select(Validation).where(Validation.statut == "en_attente").order_by(Validation.created_at)):
        if v.demande_par == p.user_id or set(p.roles) & set(v.roles_validateurs):
            out.append({"validation_id": v.id, "outil": v.outil, "demande_par": v.demande_par,
                        "valideurs": ", ".join(v.roles_validateurs), "demandee_le": v.created_at.date() if v.created_at else None})
    return out


def _articles(session: Session, p: Principal, f: dict) -> list[dict]:
    if not p.roles:
        raise DatasetRefused("Aucun droit d'accès au référentiel.")
    ref = f.get("texte") or "2014-1039"
    stmt = (select(Chunk).where(Chunk.kind == "article", Chunk.confidentialite.in_(_conf_allowed(p)),
                                Chunk.reference.ilike(f"%{ref}%"))
            .order_by(Chunk.doc_id, Chunk.id))
    out, seen = [], set()
    for c in session.scalars(stmt):
        if "consolid" in c.version.lower() and not f.get("inclure_consolidee"):
            continue
        key = (c.doc_id, c.article)
        if key in seen:  # article long en plusieurs parties : regroupé
            out[-1]["texte"] = (out[-1]["texte"] + "\n" + c.texte)[:30000]
            continue
        seen.add(key)
        out.append({"texte_juridique": c.reference, "article": int(c.article) if (c.article or "").isdigit() else c.article,
                    "page": c.page, "version": c.version, "statut": c.statut, "texte": c.texte[:30000]})
    return out


def _indicateurs(session: Session, p: Principal, f: dict) -> list[dict]:
    from security.guard import CallContext
    from tools.dashboard.tools import KpiIn, compute_kpis

    if not p.roles:
        raise DatasetRefused("Aucun droit.")
    out = compute_kpis(CallContext(session, p, "direction"), KpiIn())
    rows = []
    for k in out["indicateurs"]:
        rows.append({"code": k["code"], "libelle": k["libelle"], "valeur": str(k["valeur"]), "unite": k.get("unite"),
                     "formule": k.get("formule"), "perimetre": k.get("perimetre"),
                     "elements": "; ".join(str(e) for e in (k.get("elements") or []))[:30000],
                     "anomalies": " ; ".join(k.get("avertissements") or [])})
    return rows


CATALOGUE: dict[str, Jeu] = {j.nom: j for j in [
    Jeu("indicateurs", "Tableau de bord de la Direction Générale", "Indicateurs K01 à K10 avec formule et éléments (traçabilité)",
        [Colonne("code", "Code"), Colonne("libelle", "Indicateur"), Colonne("valeur", "Valeur"), Colonne("unite", "Unité"),
         Colonne("formule", "Définition"), Colonne("perimetre", "Périmètre"), Colonne("elements", "Éléments (traçabilité)"),
         Colonne("anomalies", "Avertissements")],
        {}, "Base de l'agent (définitions proposées, à valider par la DG)", _indicateurs, "interne",
        ["Définitions des indicateurs proposées par l'équipe : à valider par la Direction Générale."]),
    Jeu("plan_annuel", "Plan prévisionnel annuel des marchés", "Lignes du plan prévisionnel (AO et consultations), jalons et anomalies",
        [Colonne("id", "Identifiant"), Colonne("categorie", "Catégorie"), Colonne("numero", "N°", "nombre"),
         Colonne("objet", "Objet"), Colonne("cout_estime_kdt", "Coût estimé (kDT)", "nombre"),
         Colonne("delai_execution_jours", "Délai d'exécution (jours)", "nombre"), Colonne("mode_passation", "Mode de passation"),
         Colonne("procedure", "Procédure"), Colonne("financement", "Financement")]
        + [Colonne(c, lib) for c, lib in JALONS_PLAN] + [Colonne("anomalies", "Anomalies de saisie")],
        {"annee": "année du plan", "categorie": "appel_offres | consultation", "procedure": "texte contenu",
         "financement": "texte contenu", "objet": "texte contenu"},
        "Plan prévisionnel AFI (fichier interne importé, données réelles)", _plan, "interne",
        ["Données internes AFI : ne pas diffuser hors des services habilités."]),
    Jeu("marches", "Marchés", "Marchés visibles par l'utilisateur (données FICTIVES de démonstration)",
        [Colonne("id", "Marché"), Colonne("objet", "Objet"), Colonne("nature", "Nature"), Colonne("secteur", "Secteur"),
         Colonne("montant_estime_ttc", "Montant estimé TTC (DT)", "nombre"), Colonne("procedure", "Procédure"),
         Colonne("phase", "Phase"), Colonne("direction", "Direction"), Colonne("date_limite_offres", "Date limite des offres", "date")],
        {"phase": "phase du marché", "nature": "travaux | etudes | fournitures_biens | services", "texte": "texte contenu"},
        "Base des marchés (FICTIVE)", _marches),
    Jeu("echeances", "Échéances des marchés", "Dernière échéance calculée de chaque délai, par marché",
        [Colonne("marche_id", "Marché"), Colonne("code", "Délai"), Colonne("intitule", "Intitulé"),
         Colonne("echeance", "Échéance", "date"), Colonne("etat", "État"), Colonne("statut_calcul", "Statut du calcul"),
         Colonne("date_calcul", "Calculé à la date du", "date")],
        {"etat": "à venir | dépassée | sans échéance"}, "Historique des calculs de délais", _echeances),
    Jeu("validations_en_attente", "Validations en attente", "Actions N2 qui attendent une décision humaine",
        [Colonne("validation_id", "Validation"), Colonne("outil", "Action"), Colonne("demande_par", "Demandée par"),
         Colonne("valideurs", "Rôles validateurs"), Colonne("demandee_le", "Demandée le", "date")],
        {}, "Journal des validations", _validations),
    Jeu("articles", "Articles d'un texte juridique", "Articles d'un texte du référentiel (par défaut : décret n° 2014-1039)",
        [Colonne("texte_juridique", "Texte"), Colonne("article", "Article", "nombre"), Colonne("page", "Page", "nombre"),
         Colonne("version", "Version"), Colonne("statut", "Statut"), Colonne("texte", "Texte de l'article")],
        {"texte": "référence du texte (ex. 2014-1039, 2018-416)", "inclure_consolidee": "true pour ajouter la version consolidée"},
        "Référentiel juridique (JORT ; version à vérifier)", _articles, "public",
        ["Texte reproduit à titre de consultation : seul le texte publié au JORT fait foi."]),
]}
