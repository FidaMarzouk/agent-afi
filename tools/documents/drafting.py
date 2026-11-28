"""Rédaction de projets de documents (PV, rapport). Toujours « Projet à valider ».

Le code assemble les FAITS du système ; ce qui n'est pas connu reste un champ à compléter ; aucune décision
(attribution, élimination, avis) n'est jamais rédigée à la place des organes compétents.
"""

from datetime import date
from typing import Any

import yaml
from pydantic import BaseModel, Field

from core.config import ROOT_DIR
from core.schemas import MENTION_PROJET

A_COMPLETER = "[à compléter par la personne habilitée]"
RESERVE = "[réservé à l'organe compétent : l'agent ne formule ni attribution, ni élimination, ni avis]"


class Table(BaseModel):
    entetes: list[str]
    lignes: list[list[str]]


class Section(BaseModel):
    titre: str
    paragraphes: list[str] = Field(default_factory=list)
    tableau: Table | None = None


class DraftDocument(BaseModel):
    type: str
    titre: str
    mention: str = MENTION_PROJET
    marche_id: str | None = None
    date_generation: date
    sections: list[Section]
    sources: list[dict[str, Any]] = Field(default_factory=list)
    avertissements: list[str] = Field(default_factory=list)


def _template(name: str) -> dict:
    return yaml.safe_load((ROOT_DIR / "templates" / f"{name}.yaml").read_text(encoding="utf-8"))


def _ident(m: dict) -> list[str]:
    return [f"Marché : {m['id']}", f"Objet : {m['objet']}",
            f"Nature : {m.get('nature') or A_COMPLETER} ; secteur : {m.get('secteur') or A_COMPLETER}",
            f"Valeur estimée TTC : {m.get('montant_estime_ttc') or A_COMPLETER} DT",
            f"Procédure (décidée par l'acheteur public) : {m.get('procedure') or A_COMPLETER}"]


def draft_minutes(m: dict, commission: dict | None, seance: dict) -> DraftDocument:
    t = _template("pv_ouverture")
    presents = seance.get("membres_presents") or []
    offres = seance.get("offres") or []
    sections = []
    for s in t["sections"]:
        sec = Section(titre=s["titre"])
        c = s["code"]
        if c == "identification":
            sec.paragraphes = _ident(m)
        elif c == "commission":
            sec.paragraphes = [f"Dénomination : {commission['denomination']}" if commission else f"Dénomination : {A_COMPLETER}",
                               f"Fondement : {commission.get('fondement', A_COMPLETER)}" if commission else f"Fondement : {A_COMPLETER}"]
        elif c == "seance":
            sec.paragraphes = [f"Date et heure de la séance : {seance.get('date_seance') or A_COMPLETER}",
                               f"Date limite de réception des offres : {m.get('date_limite_offres') or A_COMPLETER}",
                               f"Convocation envoyée le : {seance.get('date_convocation') or A_COMPLETER}"]
        elif c == "presents":
            sec.tableau = Table(entetes=["Nom / qualité", "Présent"],
                                lignes=[[p, "oui"] for p in presents] or [[A_COMPLETER, A_COMPLETER]])
        elif c == "offres":
            sec.tableau = Table(entetes=["N°", "Soumissionnaire", "Date et heure de dépôt", "Mode (physique / TUNEPS)", "Observations"],
                                lignes=[[str(i + 1), o.get("soumissionnaire") or A_COMPLETER, o.get("depot") or A_COMPLETER,
                                         o.get("mode") or A_COMPLETER, o.get("observations") or ""] for i, o in enumerate(offres)]
                                or [["1", A_COMPLETER, A_COMPLETER, A_COMPLETER, ""]])
        elif c == "observations":
            sec.paragraphes = [A_COMPLETER, "Pièces manquantes éventuelles et délai accordé (art. 60) : " + A_COMPLETER]
        elif c == "signatures":
            sec.paragraphes = ["Le présent projet n'a aucune valeur tant qu'il n'est pas arrêté et signé par les membres "
                               "habilités.", "Signatures : " + A_COMPLETER]
        sections.append(sec)
    return DraftDocument(type="pv_ouverture", titre=t["titre"], marche_id=m["id"], date_generation=date.today(),
                         sections=sections, sources=[commission["source"]] if commission and commission.get("source") else [],
                         avertissements=["Modèle de PV FICTIF : à remplacer par le modèle AFI validé."])


def draft_report(m: dict, objet: str, faits: list[str], controles: list[str], echeances: list[str],
                 sources: list[dict]) -> DraftDocument:
    t = _template("rapport_suivi")
    content = {"identification": _ident(m), "faits": faits or [A_COMPLETER], "controles": controles or ["Aucune anomalie relevée par les contrôles automatiques (à confirmer)."],
               "echeances": echeances or [A_COMPLETER], "proposition": [RESERVE],
               "sources": [f"{s.get('texte')} - art. {s.get('article')} - version {s.get('version')} - {s.get('lien')}" for s in sources] or ["Aucune source juridique citée."]}
    sections = [Section(titre=s["titre"], paragraphes=content[s["code"]]) for s in t["sections"]]
    return DraftDocument(type="rapport", titre=f"{t['titre']} : {objet}", marche_id=m["id"], date_generation=date.today(),
                         sections=sections, sources=sources,
                         avertissements=["Modèle de rapport FICTIF : à remplacer par le modèle AFI validé.",
                                         "Le rapport final est établi, arrêté et signé par les membres habilités."])
