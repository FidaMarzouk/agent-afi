"""Moteur de règles déterministe : seuils de l'art. 50, commissions, quorum, gel des critères.

Aucune valeur n'est inventée : ce qui n'est pas dans les règles vaut `a_confirmer`.
Chaque résultat expose les étapes du calcul (`calculs`) et ses sources.
"""

from datetime import date
from decimal import Decimal, InvalidOperation
from typing import Any

from pydantic import BaseModel, Field

from core.schemas import A_CONFIRMER, Etiquette, Source
from tools.deadlines.calendar import Calendar, OutOfCalendar
from tools.rules.repository import RuleRepository, RuleUnavailable

NATURES = ("travaux", "etudes", "fournitures_biens", "services")
SECTEURS = ("tic", "autre")
CHOIX_HUMAIN = "Le choix définitif de la procédure appartient à l'acheteur public : ceci est une analyse, pas une décision."


class RuleOut(BaseModel):
    resultat: str
    etiquette: Etiquette
    donnees: dict[str, Any] = Field(default_factory=dict)
    sources: list[Source] = Field(default_factory=list)
    calculs: list[str] = Field(default_factory=list)
    informations_manquantes: list[str] = Field(default_factory=list)
    avertissements: list[str] = Field(default_factory=list)


def _src(texte: str, article: Any, version: Any = A_CONFIRMER, lien: Any = A_CONFIRMER) -> Source:
    return Source(texte=texte, article=str(article), version=str(version), lien=str(lien))


# ====================================================================== classification
def _unavailable(exc: Exception) -> RuleOut:
    return RuleOut(resultat=A_CONFIRMER, etiquette=Etiquette.legale, informations_manquantes=[str(exc)],
                   avertissements=["Aucune règle paramétrée applicable à cette date : aucune conclusion."])


def classify_purchase(repo: RuleRepository, nature: str | None, secteur: str | None,
                      intitule: str | None = None, date_reference: date | None = None) -> RuleOut:
    try:
        rule = repo.get("SEUILS-ART50", date_reference)
    except RuleUnavailable as exc:
        return _unavailable(exc)
    src = Source(**rule["source"])
    manque = []
    if nature not in NATURES:
        manque.append(f"nature de l'achat ({' | '.join(NATURES)})")
    if secteur not in SECTEURS:
        manque.append(f"secteur ({' | '.join(SECTEURS)})")
    warns = list(rule.avertissements)
    if intitule and manque:
        warns.append("L'intitulé du besoin ne suffit jamais à classer l'achat : nature et secteur doivent être confirmés.")
    if manque:
        return RuleOut(resultat=A_CONFIRMER, etiquette=Etiquette.legale, sources=[src],
                       informations_manquantes=manque, avertissements=warns)
    cats = [c for c in rule["categories"] if nature in c["natures"] and secteur in c["secteurs"]]
    if len(cats) != 1:
        return RuleOut(resultat=A_CONFIRMER, etiquette=Etiquette.legale, sources=[src], avertissements=warns,
                       informations_manquantes=["catégorie : combinaison nature/secteur non prévue par la règle"])
    c = cats[0]
    return RuleOut(
        resultat=c["code"], etiquette=Etiquette.legale, sources=[src], avertissements=warns,
        donnees={"categorie": c["code"], "libelle": c["libelle"]},
        calculs=[f"nature = {nature}, secteur = {secteur} → catégorie « {c['libelle']} » (règle {rule['id']})"],
    )


# ====================================================================== seuils art. 50
def check_threshold(repo: RuleRepository, nature: str | None, secteur: str | None, montant: Any,
                    base_montant: str | None = "TTC", date_reference: date | None = None) -> RuleOut:
    try:
        rule = repo.get("SEUILS-ART50", date_reference)
    except RuleUnavailable as exc:
        return _unavailable(exc)
    cls = classify_purchase(repo, nature, secteur, date_reference=date_reference)
    sources = [Source(**rule["source"])] + [Source(**s) for s in rule.get("sources_complementaires", [])]
    warns = list(dict.fromkeys(cls.avertissements + [CHOIX_HUMAIN]))
    manque = list(cls.informations_manquantes)

    m: Decimal | None = None
    try:
        m = Decimal(str(montant)) if montant is not None else None
    except InvalidOperation:
        m = None
    if m is None or m < 0:
        manque.append("valeur estimée du marché (en DT)")
    if base_montant != "TTC":
        manque.append("montant toutes taxes comprises (TTC) : aucune conversion HT → TTC n'est faite")
    if manque:
        return RuleOut(resultat=A_CONFIRMER, etiquette=Etiquette.legale, sources=sources,
                       informations_manquantes=manque, avertissements=warns, calculs=cls.calculs)

    cat = next(c for c in rule["categories"] if c["code"] == cls.resultat)
    lo, hi = Decimal(str(cat["min_ttc"])), Decimal(str(cat["max_ttc"]))
    calculs = cls.calculs + [
        f"Fourchette art. 50 pour « {cat['libelle']} » : {lo:,.0f} à {hi:,.0f} DT TTC".replace(",", " "),
        f"Montant estimé : {m:,.3f} DT TTC".replace(",", " "),
    ]
    donnees = {"categorie": cat["code"], "libelle": cat["libelle"], "min_ttc": str(lo), "max_ttc": str(hi),
               "montant_ttc": str(m), "bornes_incluses": rule["bornes_incluses"]}
    if m in (lo, hi):
        calculs.append("Montant égal à une borne : inclusion de la borne non confirmée → à confirmer")
        resultat = A_CONFIRMER
        manque.append("inclusion des bornes de l'article 50 (bornes_incluses : a_confirmer)")
    elif lo < m < hi:
        calculs.append("Montant strictement compris dans la fourchette → compatible")
        resultat = "compatible"
    else:
        calculs.append("Montant hors fourchette → aucune autre procédure n'est déduite sans règle paramétrée")
        resultat = "hors_fourchette"
        warns.append("Hors fourchette : la procédure applicable n'est pas paramétrée ; aucune déduction n'est faite.")
    return RuleOut(resultat=resultat, etiquette=Etiquette.legale, donnees=donnees, sources=sources,
                   calculs=calculs, informations_manquantes=manque, avertissements=warns)


# ====================================================================== commissions
OPERATIONS = ("ouverture", "evaluation", "proposition_attribution", "avenant", "probleme_litige",
              "avis_rapport_evaluation", "reglement_definitif")


def identify_commission(repo: RuleRepository, procedure: str | None, operation: str,
                        date_reference: date | None = None) -> RuleOut:
    rule = repo.get("COMMISSIONS", date_reference)
    warns = list(rule.avertissements)
    if operation not in OPERATIONS:
        return RuleOut(resultat=A_CONFIRMER, etiquette=Etiquette.legale, avertissements=warns,
                       informations_manquantes=[f"opération ({' | '.join(OPERATIONS)})"])
    if procedure not in ("simplifiee", "autre"):
        return RuleOut(
            resultat=A_CONFIRMER, etiquette=Etiquette.legale, avertissements=warns + [CHOIX_HUMAIN],
            informations_manquantes=["procédure retenue par l'acheteur public (simplifiee | autre)"],
        )
    found = [c for c in rule["commissions"] if operation in (c.get("competences") or {}).get(procedure, [])]
    autres = [c["denomination"] for c in rule["commissions"] if c not in found]
    if len(found) != 1:
        return RuleOut(
            resultat=A_CONFIRMER, etiquette=Etiquette.legale, avertissements=warns,
            donnees={"organes_distincts": [c["denomination"] for c in rule["commissions"]]},
            informations_manquantes=[f"organe compétent pour « {operation} » en procédure « {procedure} » : non paramétré"],
        )
    c = found[0]
    article = (c.get("articles_complementaires") or {}).get(operation, c["article"])
    src = _src(rule["texte_reference"], article, rule.get("version_reference", A_CONFIRMER), rule["lien_reference"])
    donnees = {"code": c["code"], "denomination": c["denomination"], "precaution": c["precaution"],
               "composition": c.get("composition", A_CONFIRMER),
               "organes_a_ne_pas_confondre": autres}
    resultat = "identifiee"
    manque = []
    if str(article) == A_CONFIRMER:
        resultat = "identifiee_fondement_a_confirmer"
        manque.append("article précis fondant la compétence (le cahier renvoie aux art. 63 à 71 selon la procédure)")
    if c.get("seuils_competence") == A_CONFIRMER:
        resultat = "identifiee_competence_a_confirmer"
        manque.append("seuils de compétence des commissions de contrôle (non fournis) : commission précise à confirmer")
    return RuleOut(resultat=resultat, etiquette=Etiquette(c["etiquette"]), donnees=donnees, sources=[src],
                   calculs=[f"procédure = {procedure}, opération = {operation} → {c['denomination']}"],
                   informations_manquantes=manque, avertissements=warns)


# ====================================================================== quorum
def _worst(statuses: list[str]) -> str:
    if "non_conforme" in statuses:
        return "non_conforme"
    if A_CONFIRMER in statuses:
        return A_CONFIRMER
    return "conforme"


def check_quorum(repo: RuleRepository, commission: str, *, date_convocation: date | None, date_ouverture: date | None,
                 date_limite_offres: date | None, membres_total: int | None, membres_presents: int | None,
                 president_present: bool | None, calendar: Calendar | None = None) -> RuleOut:
    rule = repo.get("QUORUM", date_ouverture)
    warns = list(rule.avertissements)
    r = rule["regles"].get(commission)
    if r is None:
        return RuleOut(resultat=A_CONFIRMER, etiquette=Etiquette.legale, avertissements=warns,
                       informations_manquantes=[f"règles de convocation et de quorum pour « {commission} » : non paramétrées"])
    src = _src(rule["texte_reference"], r["article"], rule.get("version_reference", A_CONFIRMER), rule["lien_reference"])
    cal = calendar or Calendar.load(repo)
    if cal.fictif:
        warns.append("Calendrier des jours fériés FICTIF : résultat de démonstration.")
    calculs: list[str] = []
    manque: list[str] = []
    statuts: dict[str, str] = {}

    # --- convocation
    conv = r["convocation"]
    if date_convocation is None or date_ouverture is None:
        statuts["convocation"] = A_CONFIRMER
        manque.append("dates de convocation et d'ouverture")
    else:
        unites = [conv["unite"]] if conv["unite"] != A_CONFIRMER else ["jours_calendaires", "jours_ouvrables"]
        inclusions = [True, False] if conv["inclusion_jour_convocation"] == A_CONFIRMER else [conv["inclusion_jour_convocation"]]
        try:
            counts = {
                (u, inc): cal.count_days(date_convocation, date_ouverture, ouvrables=(u == "jours_ouvrables"), include_start=inc)
                for u in unites for inc in inclusions
            }
            for (u, inc), n in counts.items():
                calculs.append(f"Convocation : {n} {u.replace('_', ' ')} entre le {date_convocation} et l'ouverture du "
                               f"{date_ouverture} (jour de convocation {'inclus' if inc else 'exclu'})")
            mn, mx = min(counts.values()), max(counts.values())
            if mn >= conv["delai_min"]:
                statuts["convocation"] = "conforme"
            elif mx < conv["delai_min"]:
                statuts["convocation"] = "non_conforme"
            else:
                statuts["convocation"] = A_CONFIRMER
                manque.append("mode de computation du délai de convocation (unité et/ou inclusion du jour) : le résultat en dépend")
            calculs.append(f"Minimum requis : {conv['delai_min']} ({conv['unite']}) → {statuts['convocation']}")
        except OutOfCalendar as exc:
            statuts["convocation"] = A_CONFIRMER
            manque.append(f"calendrier des jours ouvrables : {exc}")

    # --- quorum
    q = r["quorum"]
    if q == A_CONFIRMER:
        statuts["quorum"] = A_CONFIRMER
        manque.append(f"règle de quorum de « {commission} » : non fournie")
    elif membres_total is None or membres_presents is None or president_present is None:
        statuts["quorum"] = A_CONFIRMER
        manque.append("nombre de membres, présents et présence du président")
    else:
        maj = membres_presents * 2 > membres_total
        calculs.append(f"Majorité : {membres_presents} présents sur {membres_total} → {'atteinte' if maj else 'non atteinte'}")
        calculs.append(f"Président présent : {'oui' if president_present else 'non'} (obligatoire)")
        statuts["quorum"] = "conforme" if maj and (president_present or not q["president_obligatoire"]) else "non_conforme"

    # --- date de séance
    s = r["seance"]
    if s == A_CONFIRMER:
        statuts["seance"] = A_CONFIRMER
        manque.append(f"règle de date de séance de « {commission} » : non fournie")
    elif date_ouverture is None or date_limite_offres is None:
        statuts["seance"] = A_CONFIRMER
        manque.append("date limite de réception des offres et date de séance")
    else:
        same = date_ouverture == date_limite_offres
        calculs.append(f"Séance le {date_ouverture}, date limite des offres le {date_limite_offres} → "
                       f"{'même jour' if same else 'jours différents'}")
        statuts["seance"] = "conforme" if same else "non_conforme"

    warns.append("Contrôle d'aide : la régularité de la séance est appréciée par la commission et l'acheteur public.")
    resultat = _worst(list(statuts.values()))
    donnees: dict[str, Any] = {"controles": statuts}
    if r.get("conflit_texte_publie"):
        # Deux lectures possibles : on montre les deux, on ne tranche pas.
        tp = r.get("texte_publie", {})
        pub: dict[str, str] = {}
        if membres_total is None or membres_presents is None:
            pub["quorum"] = A_CONFIRMER
        else:
            ok = membres_total >= tp.get("membres_min", 0) and (membres_presents == membres_total if tp.get("presence_tous_membres") else True)
            pub["quorum"] = "conforme" if ok else "non_conforme"
            calculs.append(f"Lecture du texte publié : {membres_presents}/{membres_total} présents, minimum {tp.get('membres_min')} "
                           f"membres, présence de tous requise → {pub['quorum']}")
        donnees["controles_selon_texte_publie"] = pub
        donnees["conflit"] = r["conflit_texte_publie"]
        warns.insert(0, "CONFLIT DE SOURCES non tranché : " + r["conflit_texte_publie"])
        both_fail = resultat == "non_conforme" and pub.get("quorum") == "non_conforme"
        resultat = "non_conforme" if both_fail else A_CONFIRMER
        manque.append("arbitrage juridique entre le cahier des charges et le texte publié (art. 51)")
    return RuleOut(resultat=resultat, etiquette=Etiquette.legale, donnees=donnees,
                   sources=[src], calculs=calculs, informations_manquantes=manque, avertissements=warns)


# ====================================================================== gel des critères
def _flatten(criteres: list[dict], parent: str = "") -> dict[str, dict]:
    out: dict[str, dict] = {}
    for c in criteres or []:
        code = f"{parent}{c['code']}"
        out[code] = {"ponderation": c.get("ponderation"), "seuil": c.get("seuil"), "libelle": c.get("libelle")}
        out.update(_flatten(c.get("sous_criteres", []), parent=f"{code}."))
    return out


def check_criteria_freeze(methodologie_publiee: dict | None, date_limite_offres: date | None,
                          criteres_proposes: list[dict], date_proposition: date) -> RuleOut:
    src_cdc = Source(texte="Cahier des charges AFI (version de travail du 13/11/2026), section VIII", article="VIII",
                     version="2026-11-13", lien="docs/cahier de charges.pdf")
    warns = ["Fondement réglementaire à rattacher : le cahier renvoie aux art. 63 à 71 selon la procédure (a_confirmer)."]
    if not methodologie_publiee or date_limite_offres is None:
        return RuleOut(resultat=A_CONFIRMER, etiquette=Etiquette.interne, sources=[src_cdc], avertissements=warns,
                       informations_manquantes=["méthodologie publiée et date limite de réception des offres du marché"])
    sources = [src_cdc, Source(texte=methodologie_publiee.get("source", "Méthodologie publiée"))]
    pub, prop = _flatten(methodologie_publiee["criteres"]), _flatten(criteres_proposes)
    ecarts = (
        [f"ajout : {k}" for k in prop.keys() - pub.keys()]
        + [f"suppression : {k}" for k in pub.keys() - prop.keys()]
        + [f"{k} : {attr} {pub[k][attr]} → {prop[k][attr]}"
           for k in pub.keys() & prop.keys() for attr in ("ponderation", "seuil") if pub[k][attr] != prop[k][attr]]
    )
    ecarts.sort()
    calculs = [f"{len(pub)} critère(s) publié(s), {len(prop)} proposé(s) ; date limite {date_limite_offres}, "
               f"proposition du {date_proposition}"] + ecarts
    if not ecarts:
        return RuleOut(resultat="conforme", etiquette=Etiquette.interne, sources=sources, calculs=calculs,
                       avertissements=warns, donnees={"ecarts": []})
    if date_proposition > date_limite_offres:
        return RuleOut(
            resultat="non_conforme", etiquette=Etiquette.interne, sources=sources, calculs=calculs,
            donnees={"ecarts": ecarts, "bloque": True}, avertissements=warns + [
                "Bloqué : aucun critère, sous-critère, pondération ou seuil ne peut être créé ou modifié après la "
                "date limite de réception des offres. Seule la méthodologie publiée s'applique."],
        )
    return RuleOut(
        resultat=A_CONFIRMER, etiquette=Etiquette.interne, sources=sources, calculs=calculs, donnees={"ecarts": ecarts},
        avertissements=warns + ["Modification avant ou le jour de la date limite : régularité (additif publié, heure "
                                "limite) à vérifier par une personne habilitée."],
    )


__all__ = ["RuleOut", "RuleUnavailable", "classify_purchase", "check_threshold", "identify_commission",
           "check_quorum", "check_criteria_freeze"]
