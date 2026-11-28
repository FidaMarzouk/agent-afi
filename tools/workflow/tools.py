"""Outils de workflow : demande à une personne habilitée (N1), enregistrement d'une décision humaine (N2)."""

from datetime import date
from functools import lru_cache
from typing import Any

import yaml
from pydantic import BaseModel, Field

from core.config import ROOT_DIR
from core.models import Decision, HumanRequest, User
from security.guard import CallContext, Niveau, ToolRefused, ToolRegistry, ToolSpec
from security.permissions import ROLES
from security.reserved import RESERVED_ACTIONS
from tools.markets.service import MarketNotFound, get_market


@lru_cache
def habilitations() -> dict:
    return yaml.safe_load((ROOT_DIR / "rules" / "habilitations_decisions.yaml").read_text(encoding="utf-8"))


# ---------------------------------------------------------------- request_validation (N1)
class RequestIn(BaseModel):
    destinataire_role: str
    objet: str = Field(min_length=3)
    marche_id: str | None = None
    details: dict[str, Any] = Field(default_factory=dict)


class RequestOut(BaseModel):
    demande_id: int
    destinataire_role: str
    statut: str


def _request(ctx: CallContext, inp: RequestIn) -> dict:
    if inp.destinataire_role not in ROLES:
        raise ToolRefused(f"Rôle destinataire inconnu : {inp.destinataire_role}")
    if inp.marche_id:
        try:
            get_market(ctx.session, ctx.principal, inp.marche_id)
        except MarketNotFound as exc:
            raise ToolRefused(str(exc)) from exc
    r = HumanRequest(market_id=inp.marche_id, destinataire_role=inp.destinataire_role, objet=inp.objet,
                     details=inp.details, cree_par=ctx.principal.user_id)
    ctx.session.add(r)
    ctx.session.flush()
    return {"demande_id": r.id, "destinataire_role": r.destinataire_role, "statut": r.statut}


# ---------------------------------------------------------------- record_decision (N2)
class DecisionIn(BaseModel):
    marche_id: str
    type_decision: str
    auteur_id: str = Field(description="Utilisateur humain auteur de la décision")
    date_decision: date
    preuve_reference: str = Field(min_length=3, description="Référence de la pièce prouvant la décision")
    preuve_empreinte: str | None = None


class DecisionOut(BaseModel):
    decision_id: int
    avertissements: list[str]


def _check_decision(ctx: CallContext, inp: DecisionIn) -> list[str]:
    if inp.type_decision not in RESERVED_ACTIONS:
        raise ToolRefused(f"Type de décision inconnu : {inp.type_decision}")
    try:
        get_market(ctx.session, ctx.principal, inp.marche_id)
    except MarketNotFound as exc:
        raise ToolRefused(str(exc)) from exc
    auteur = ctx.session.get(User, inp.auteur_id)
    roles_ok = habilitations()["auteurs_habilites"].get(inp.type_decision, [])
    if auteur is None or not set(auteur.roles) & set(roles_ok):
        raise ToolRefused(
            f"L'auteur indiqué n'est pas habilité pour « {inp.type_decision} » (rôles attendus : {roles_ok})."
        )
    if inp.date_decision > date.today():
        raise ToolRefused("Une décision ne peut pas être datée dans le futur.")
    warn = []
    if habilitations().get("fictif"):
        warn.append("Habilitations FICTIVES, en attente de validation (circuits AFI non fournis).")
    return warn


def _decision_preview(ctx: CallContext, inp: DecisionIn) -> dict:
    warn = _check_decision(ctx, inp)
    return {**inp.model_dump(mode="json"), "avertissements": warn,
            "note": "Enregistrement d'une décision HUMAINE déjà prise ; l'agent ne décide pas."}


def _record(ctx: CallContext, inp: DecisionIn) -> dict:
    warn = _check_decision(ctx, inp)
    d = Decision(market_id=inp.marche_id, type_decision=inp.type_decision, auteur_id=inp.auteur_id,
                 date_decision=inp.date_decision, preuve_reference=inp.preuve_reference,
                 preuve_empreinte=inp.preuve_empreinte, enregistre_par=ctx.principal.user_id)
    ctx.session.add(d)
    ctx.session.flush()
    return {"decision_id": d.id, "avertissements": warn}


def register(reg: ToolRegistry) -> None:
    reg.register(ToolSpec("request_validation", "Adresser une demande à une personne habilitée", RequestIn,
                          RequestOut, Niveau.N1, ("orchestrateur", "passation", "execution"), ROLES, _request))
    reg.register(ToolSpec("record_decision", "Enregistrer une décision humaine, son auteur habilité et sa preuve",
                          DecisionIn, DecisionOut, Niveau.N2, ("passation", "execution"),
                          ("service_marches", "secretariat_permanent", "acheteur_public"), _record,
                          preview=_decision_preview, validator_roles=("service_marches", "acheteur_public")))
