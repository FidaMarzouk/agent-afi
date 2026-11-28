"""Moteur de délais déterministe, affiché pas à pas.

Principes (cahier des charges VI, annexe 2 ; mission §8) :
- un paramètre non écrit dans la source (unité, inclusion du jour initial, report, déclencheur, durée…) vaut
  `a_confirmer` : AUCUNE date n'est alors produite ;
- seule exception : une hypothèse fournie explicitement, et le résultat est marqué
  « hypothèse de démonstration, non juridique » ;
- un délai inactif (D15 sans note DG validée) ne produit aucune échéance ;
- seules les suspensions / prorogations sur pièce validée, connues à la date de calcul, sont prises en compte.
"""

from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import Any

from pydantic import BaseModel, Field

from core.schemas import A_CONFIRMER, Etiquette, Source
from tools.deadlines.calendar import Calendar, OutOfCalendar

HYPOTHESE_LABEL = "hypothèse de démonstration, non juridique"
HYPOTHESE_KEYS = ("duree", "unite", "inclusion_jour_initial", "report_jour_non_ouvrable", "mode_suspension", "declencheur")
UNITES = ("jours_ouvrables", "jours_calendaires")
ETIQUETTES = {"reglementaire": Etiquette.legale, "interne": Etiquette.interne,
              "contractuel": Etiquette.contractuelle, "indicatif": Etiquette.recommandation}


@dataclass
class Trigger:
    date: date
    piece: str
    origine: str  # saisie | completude | contrat


@dataclass
class Adjustment:
    type: str  # suspension | prorogation
    piece: str
    date_piece: date
    date_debut: date | None = None
    date_fin: date | None = None
    jours: int | None = None


@dataclass
class Inputs:
    trigger: Trigger | None = None
    hypothese: dict[str, Any] = field(default_factory=dict)
    duree_fixee: dict[str, Any] | None = None   # D02 / D05 : {valeur, unite, piece}
    contrat_delai: dict[str, Any] | None = None  # D07 : {valeur, unite, source, ...}
    cas_particulier: bool = False                # D11
    adjustments: list[Adjustment] = field(default_factory=list)
    active: bool = True
    activation: dict[str, Any] | None = None
    blocage: str | None = None                   # raison connue d'absence de déclencheur


class DeadlineOut(BaseModel):
    code: str
    intitule: str
    categorie: str
    etiquette: Etiquette
    statut: str  # calcule | hypothese_demonstration | a_confirmer | inactif | en_attente_declencheur | bloque_completude
    echeance: date | None = None
    sens: str
    borne: str
    situation: str | None = None
    date_calcul: date
    source: Source
    declencheur: dict[str, Any] | None = None
    parametres: dict[str, dict[str, Any]] = Field(default_factory=dict)
    etapes: list[str] = Field(default_factory=list)
    ajustements: list[dict[str, Any]] = Field(default_factory=list)
    informations_manquantes: list[str] = Field(default_factory=list)
    avertissements: list[str] = Field(default_factory=list)
    historique: list[dict[str, Any]] = Field(default_factory=list)


def _units_forward(cal: Calendar, start: date, n: int, ouvrables: bool) -> date:
    """n-ième jour (de l'unité) à partir de `start` inclus."""
    if not ouvrables:
        return start + timedelta(days=n - 1)
    d, count = start, 0
    while True:
        if cal.is_working_day(d):
            count += 1
            if count == n:
                return d
        d += timedelta(days=1)


def _units_backward(cal: Calendar, start: date, n: int, ouvrables: bool) -> date:
    """n-ième jour (de l'unité) en remontant à partir de `start` inclus."""
    if not ouvrables:
        return start - timedelta(days=n - 1)
    d, count = start, 0
    while True:
        if cal.is_working_day(d):
            count += 1
            if count == n:
                return d
        d -= timedelta(days=1)


def compute(rule: dict[str, Any], defaults: dict[str, Any], inp: Inputs, cal: Calendar, date_calcul: date,
            texte_reference: str, lien_reference: str, version_reference: str = A_CONFIRMER) -> DeadlineOut:
    r = {**defaults, **rule}
    if r["categorie"] == "interne":
        src = Source(texte=(inp.activation or {}).get("note_reference") or r.get("source_interne", A_CONFIRMER),
                     article="note interne", version=str((inp.activation or {}).get("note_date", A_CONFIRMER)))
    else:
        src = Source(texte=texte_reference, article=str(r.get("article") or A_CONFIRMER), lien=lien_reference,
                     version=version_reference)
    out = DeadlineOut(code=r["id"], intitule=r["intitule"], categorie=r["categorie"],
                      etiquette=ETIQUETTES[r["categorie"]], statut=A_CONFIRMER, sens=r["sens"], borne=r["borne"],
                      date_calcul=date_calcul, source=src)
    if r["categorie"] == "interne":
        out.avertissements.append("Délai INTERNE AFI : ce n'est pas un délai prévu par le décret n° 2014-1039.")
    if r["categorie"] == "reglementaire":
        out.avertissements.append("Règle issue du cahier des charges, en attente de validation juridique (version à vérifier).")
    if cal.fictif:
        out.avertissements.append("Calendrier des jours fériés FICTIF.")

    # ---------------------------------------------------------------- activation
    if not inp.active:
        out.statut = "inactif"
        out.informations_manquantes.append(
            "note de la Direction générale versée et validée (référence, date, point de départ, suspensions, "
            "service responsable) puis activation par l'administrateur juridique")
        out.etapes.append(f"{r['id']} est inactif : aucune échéance n'est produite.")
        return out

    # ---------------------------------------------------------------- paramètres
    used_hyp: list[str] = []
    missing: list[str] = []

    def param(key: str, value: Any, origine: str) -> Any:
        if value == A_CONFIRMER or value is None:
            if key in inp.hypothese:
                used_hyp.append(key)
                out.parametres[key] = {"valeur": inp.hypothese[key], "origine": HYPOTHESE_LABEL}
                return inp.hypothese[key]
            out.parametres[key] = {"valeur": A_CONFIRMER, "origine": origine}
            missing.append(key)
            return None
        out.parametres[key] = {"valeur": value, "origine": origine}
        return value

    origine_src = f"{src.texte}, art. {src.article}" if r["categorie"] != "interne" else src.texte
    duree, unite = r["duree"], r["unite"]
    if duree == "fixee_par_acte":
        if inp.duree_fixee and inp.duree_fixee.get("piece"):
            duree = param("duree", inp.duree_fixee.get("valeur"), f"fixé par l'acte : {inp.duree_fixee['piece']}")
            unite = param("unite", inp.duree_fixee.get("unite", A_CONFIRMER), f"acte : {inp.duree_fixee['piece']}")
        else:
            out.parametres["duree"] = {"valeur": A_CONFIRMER, "origine": "délai fixé par l'acheteur ou la commission"}
            missing.append("duree (délai fixé par l'acheteur public ou la commission, avec la pièce qui le fixe ; "
                           "aucune valeur par défaut)")
            duree = unite = None
    elif duree == "contrat":
        c = inp.contrat_delai or {}
        origine = f"marché : {c.get('source', A_CONFIRMER)}"
        duree = param("duree", c.get("valeur", A_CONFIRMER), origine)
        unite = param("unite", c.get("unite", A_CONFIRMER), origine)
        r["inclusion_jour_initial"] = c.get("inclusion_jour_initial", A_CONFIRMER)
        r["report_jour_non_ouvrable"] = c.get("report_jour_non_ouvrable", A_CONFIRMER)
        origine_src = origine
    else:
        if inp.cas_particulier and r.get("variante"):
            v = r["variante"]
            if v.get("statut") == A_CONFIRMER:
                out.avertissements.append(f"Cas particulier : {v['note']} ; durée {v['duree']} jours à confirmer.")
            else:
                out.avertissements.append(f"Cas particulier retenu : {v['note']} (à justifier par une pièce).")
            duree = param("duree", A_CONFIRMER if v.get("statut") == A_CONFIRMER else v["duree"], origine_src)
        else:
            duree = param("duree", duree, origine_src)
        unite = param("unite", unite, origine_src)
    if unite is not None and unite not in UNITES:
        missing.append(f"unite (valeur non reconnue : {unite})")
        unite = None
    incl = param("inclusion_jour_initial", r["inclusion_jour_initial"], origine_src)
    if unite == "jours_calendaires" and r["sens"] == "apres":
        report = param("report_jour_non_ouvrable", r["report_jour_non_ouvrable"], origine_src)
    else:
        report = False
    if r.get("declencheur") in (A_CONFIRMER, None):
        param("declencheur", A_CONFIRMER, origine_src)
    if any(a.type == "suspension" for a in inp.adjustments):
        mode = param("mode_suspension", r["mode_suspension"], origine_src)
        if mode not in (None, "report_duree"):
            missing.append("mode_suspension (seul « report_duree » est pris en charge)")

    # ---------------------------------------------------------------- conflit de sources (jamais levé par hypothèse)
    if r.get("conflit_texte_publie"):
        out.avertissements.insert(0, "CONFLIT DE SOURCES non tranché : " + r["conflit_texte_publie"])
        missing.append("arbitrage juridique du conflit entre le cahier des charges et le texte publié")

    # ---------------------------------------------------------------- déclencheur
    if inp.trigger is None:
        out.statut = "bloque_completude" if r.get("exige_completude") else "en_attente_declencheur"
        out.informations_manquantes.append(
            inp.blocage or f"déclencheur : {r['declencheur']} (date et pièce « {r['piece']} »)")
        out.informations_manquantes += [f"paramètre à confirmer : {m}" for m in missing]
        return out
    t = inp.trigger
    out.declencheur = {"evenement": r["declencheur"], "date": t.date.isoformat(), "piece": t.piece, "origine": t.origine}
    out.etapes.append(f"Déclencheur : {r['declencheur']} le {t.date.isoformat()} (pièce : {t.piece} ; origine : {t.origine})")

    if missing:
        out.statut = A_CONFIRMER
        out.informations_manquantes += [f"paramètre à confirmer : {m}" for m in missing]
        out.etapes.append("Paramètre(s) non écrit(s) dans la source : aucune échéance n'est produite.")
        return out

    # ---------------------------------------------------------------- calcul
    n, ouvrables = int(duree), unite == "jours_ouvrables"
    lib_u = "jours ouvrables" if ouvrables else "jours calendaires"
    try:
        if r["sens"] == "apres":
            day1 = t.date if incl else t.date + timedelta(days=1)
            out.etapes.append(f"Durée : {n} {lib_u} ; jour du déclencheur {'inclus' if incl else 'exclu'} → "
                              f"décompte à partir du {day1.isoformat()}")
            due = _units_forward(cal, day1, n, ouvrables)
            out.etapes.append(f"Échéance ({n}e jour décompté, en {lib_u}) : {due.isoformat()}")
            if report and not cal.is_working_day(due):
                old = due
                due = _units_forward(cal, due, 1, True)
                out.etapes.append(f"{old.isoformat()} non ouvrable ({cal.why_not_working(old)}) → report au {due.isoformat()}")
            # ajustements connus à la date de calcul
            for a in sorted(inp.adjustments, key=lambda a: a.date_piece):
                if a.date_piece > date_calcul:
                    out.etapes.append(f"{a.type} (pièce du {a.date_piece}) postérieure à la date de calcul : ignorée")
                    continue
                if a.type == "suspension" and a.date_debut and a.date_fin:
                    lo, hi = max(a.date_debut, day1), min(a.date_fin, due)
                    extra = cal.count_days(lo, hi + timedelta(days=1), ouvrables=ouvrables, include_start=True) if lo <= hi else 0
                else:
                    extra = int(a.jours or 0)
                if extra:
                    old = due
                    due = _units_forward(cal, due + timedelta(days=1), extra, ouvrables)
                    out.etapes.append(f"{a.type.capitalize()} ({a.piece}, du {a.date_piece}) : +{extra} {lib_u} → "
                                      f"{old.isoformat()} devient {due.isoformat()}")
                else:
                    out.etapes.append(f"{a.type.capitalize()} ({a.piece}) sans effet sur la période du délai")
                out.ajustements.append({"type": a.type, "piece": a.piece, "date_piece": a.date_piece.isoformat(),
                                        "effet_jours": extra})
        else:  # sens "avant" : date limite pour accomplir l'acte avant la date de référence
            nth = _units_backward(cal, t.date - timedelta(days=1), n, ouvrables)
            due = nth if incl else nth - timedelta(days=1)
            out.etapes.append(f"Au moins {n} {lib_u} avant le {t.date.isoformat()} ; jour de l'acte "
                              f"{'compté' if incl else 'non compté'} → au plus tard le {due.isoformat()}")
    except OutOfCalendar as exc:
        out.statut = A_CONFIRMER
        out.informations_manquantes.append(f"calendrier des jours ouvrables : {exc}")
        return out

    out.echeance = due
    out.statut = "hypothese_demonstration" if used_hyp else "calcule"
    if used_hyp:
        out.avertissements.insert(0, f"Résultat calculé avec une {HYPOTHESE_LABEL} : {', '.join(used_hyp)}.")
    # ---------------------------------------------------------------- situation à la date de calcul
    if r["sens"] == "avant":
        out.situation = "date_limite_passee" if date_calcul > due else "dans_le_delai"
    elif r["borne"] == "minimum":
        out.situation = "delai_minimal_atteint" if date_calcul >= due else "delai_minimal_non_atteint"
    else:
        out.situation = "depassee" if date_calcul > due else ("echeance_aujourdhui" if date_calcul == due else "en_cours")
    out.etapes.append(f"Situation au {date_calcul.isoformat()} : {out.situation}")
    return out
