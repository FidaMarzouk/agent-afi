"""Suivi des étapes humaines d'un marché (lecture seule) : l'agent constate, rapproche aux pièces, signale ce qui manque.

- suivi_controle (BF10) : transmissions aux commissions, dossiers incomplets, réserves, avis (art. 72, délai D06).
- suivi_contractualisation (BF11) : approbation, signature, notification, cautionnement définitif.
Sources : événements enregistrés (log_event, N2, avec pièce), décisions humaines (record_decision), constats de
complétude, et données FICTIVES du marché (contrat.suivi). Aucune étape n'est faite par l'agent.
"""

from datetime import date, timedelta
from typing import Any

from pydantic import BaseModel
from sqlalchemy import select

from core.models import Completeness, Decision, MarketEvent
from core.schemas import A_CONFIRMER, Etiquette, Source
from security.guard import CallContext, Niveau, ToolRefused, ToolRegistry, ToolSpec
from security.permissions import ROLES
from tools.markets.service import MarketNotFound, get_market
from tools.rules.engine import RuleOut
from tools.rules.tools import repo

AGENTS = ("passation", "execution", "direction", "orchestrateur")
CONTROLE = ("transmission_controle", "dossier_incomplet", "complement_transmis", "reserves", "levee_reserves", "avis_controle")
CONTRAT = ("approbation", "signature", "notification", "cautionnement_definitif")


def _src(article: str) -> Source:
    r = repo().get("DELAIS")
    return Source(texte=r["texte_reference"], article=article, version=r["version_reference"], lien=r["lien_reference"])


def _etapes(ctx: CallContext, mid: str, types: tuple[str, ...]) -> tuple[Any, list[dict]]:
    try:
        m = get_market(ctx.session, ctx.principal, mid)
    except MarketNotFound as exc:
        raise ToolRefused(str(exc)) from exc
    fx = "marché (FICTIF)" if m.fictif else "marché"
    rows = [dict(x, source=fx) for x in (m.contrat or {}).get("suivi", []) if x.get("type") in types]
    for e in ctx.session.scalars(select(MarketEvent).where(MarketEvent.market_id == mid, MarketEvent.type.in_(types))):
        rows.append({"type": e.type, "date": e.date_evenement.isoformat(), "piece": e.piece, **(e.details or {}),
                     "source": f"événement {e.id} saisi par {e.saisi_par}"})
    for d in ctx.session.scalars(select(Decision).where(Decision.market_id == mid, Decision.type_decision.in_(types))):
        rows.append({"type": d.type_decision, "date": d.date_decision.isoformat(), "piece": d.preuve_reference,
                     "auteur": d.auteur_id, "source": f"décision {d.id} enregistrée par {d.enregistre_par}"})
    rows.sort(key=lambda x: str(x.get("date")))
    for x in rows:
        if not x.get("piece"):
            x["alerte"] = "pièce justificative absente"
    return m, rows


class SuiviIn(BaseModel):
    marche_id: str
    date_calcul: date | None = None


def _controle(ctx: CallContext, inp: SuiviIn) -> RuleOut:
    as_of = inp.date_calcul or date.today()
    m, ev = _etapes(ctx, inp.marche_id, CONTROLE)
    out = RuleOut(resultat="", etiquette=Etiquette.interne, sources=[_src("72")], donnees={"marche_id": m.id, "chronologie": ev})
    last = lambda t: next((x for x in reversed(ev) if x["type"] == t), None)  # noqa: E731
    trans, avis = last("transmission_controle"), last("avis_controle")
    res, lev = [x for x in ev if x["type"] == "reserves"], [x for x in ev if x["type"] == "levee_reserves"]
    inc, comp = last("dossier_incomplet"), last("complement_transmis")
    comp_db = ctx.session.scalars(select(Completeness).where(Completeness.market_id == m.id,
                                                             Completeness.objet == "dossier_controle")).first()
    complet = comp_db.date_constat.isoformat() if comp_db else (comp or {}).get("date") if inc else (trans or {}).get("date")
    etat = "non transmis" if not trans else "avis rendu" if avis else "incomplet" if inc and not comp else "en attente d'avis"
    out.donnees.update({"etat": etat, "dossier_complet_le": complet or A_CONFIRMER,
                        "reserves_ouvertes": max(0, len(res) - len(lev)), "avis": (avis or {}).get("sens", A_CONFIRMER) if avis else None})
    if trans and not avis and complet:
        ech = date.fromisoformat(complet) + timedelta(days=20)
        out.donnees["echeance_avis"] = ech.isoformat()
        out.calculs.append(f"D06 (art. 72) : dossier complet le {complet} + 20 jours = {ech} (unité de jours : {A_CONFIRMER})")
        if as_of > ech:
            out.avertissements.append(f"Avis attendu depuis le {ech} : délai de l'art. 72 dépassé.")
    if not comp_db and trans:
        out.informations_manquantes.append("Constat humain de complétude (confirm_completeness) : date de départ du délai "
                                           "d'avis à confirmer.")
    if out.donnees["reserves_ouvertes"]:
        out.avertissements.append(f"{out.donnees['reserves_ouvertes']} réserve(s) non levée(s).")
    out.resultat = f"Dossier {m.id} à la commission de contrôle : {etat} ({len(ev)} étape(s) tracée(s))."
    return out


def _contrat(ctx: CallContext, inp: SuiviIn) -> RuleOut:
    m, ev = _etapes(ctx, inp.marche_id, CONTRAT)
    out = RuleOut(resultat="", etiquette=Etiquette.interne, donnees={"marche_id": m.id, "chronologie": ev})
    lib = {"approbation": "approbation par l'autorité habilitée", "signature": "signature du marché",
           "notification": "notification au titulaire", "cautionnement_definitif": "cautionnement définitif constitué"}
    etapes = []
    for t in CONTRAT:
        x = next((e for e in reversed(ev) if e["type"] == t), None)
        etapes.append({"etape": t, "libelle": lib[t], "faite": bool(x), "date": (x or {}).get("date"),
                       "piece": (x or {}).get("piece"), "source": (x or {}).get("source")})
    out.donnees["etapes"] = etapes
    manquent = [e["libelle"] for e in etapes if not e["faite"]]
    sans_piece = [e["libelle"] for e in etapes if e["faite"] and not e["piece"]]
    dates = [(e["etape"], e["date"]) for e in etapes if e["date"]]
    for (a, da), (b, db) in zip(dates, dates[1:]):
        if str(db) < str(da):
            out.avertissements.append(f"Ordre incohérent : {b} ({db}) avant {a} ({da}).")
    if sans_piece:
        out.avertissements.append("Étape(s) sans pièce justificative : " + ", ".join(sans_piece))
    gar = (m.contrat or {}).get("garanties") or {}
    if gar and not next(e for e in etapes if e["etape"] == "cautionnement_definitif")["faite"]:
        out.informations_manquantes.append("Cautionnement définitif prévu au marché : pièce de constitution à fournir "
                                           "(check_guarantee pour le montant).")
    out.avertissements.append("Ces étapes sont accomplies par les personnes habilitées : l'agent les constate seulement.")
    out.resultat = (f"Marché {m.id} : {len(etapes) - len(manquent)}/{len(etapes)} étape(s) faite(s)"
                    + (f" ; manque : {', '.join(manquent)}." if manquent else " ; toutes rapprochées."))
    return out


def register(reg: ToolRegistry) -> None:
    reg.register(ToolSpec("suivi_controle", "Suivi d'un dossier à la commission de contrôle : transmissions, dossier "
                          "incomplet, réserves, avis et délai de l'art. 72 (lecture)", SuiviIn, RuleOut, Niveau.N1,
                          AGENTS, ROLES, _controle))
    reg.register(ToolSpec("suivi_contractualisation", "Suivi de l'approbation, de la signature, de la notification et du "
                          "cautionnement définitif, rapprochés aux pièces (lecture)", SuiviIn, RuleOut, Niveau.N1,
                          AGENTS, ROLES, _contrat))
