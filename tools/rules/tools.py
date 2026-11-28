"""Enregistrement des outils de règles (tous N1 : analyse sans effet)."""

from datetime import date
from functools import lru_cache
from typing import Any

from pydantic import BaseModel, Field

from security.guard import CallContext, Niveau, ToolRefused, ToolRegistry, ToolSpec
from security.permissions import ROLES
from tools.markets.service import MarketNotFound, get_market
from tools.rules import engine
from tools.rules.engine import RuleOut
from tools.rules.repository import RuleRepository


@lru_cache
def repo() -> RuleRepository:
    return RuleRepository()


class ClassifyIn(BaseModel):
    nature: str | None = None
    secteur: str | None = None
    intitule: str | None = None
    date_reference: date | None = None


class ThresholdIn(BaseModel):
    nature: str | None = None
    secteur: str | None = None
    montant: str | None = Field(None, description="Valeur estimée en DT (texte décimal)")
    base_montant: str | None = Field("TTC", description="TTC obligatoire ; HT => a_confirmer")
    date_reference: date | None = None


class CommissionIn(BaseModel):
    procedure: str | None = Field(None, description="simplifiee | autre (procédure retenue par l'acheteur public)")
    operation: str
    date_reference: date | None = None


class QuorumIn(BaseModel):
    commission: str
    date_convocation: date | None = None
    date_ouverture: date | None = None
    date_limite_offres: date | None = None
    membres_total: int | None = Field(None, ge=1)
    membres_presents: int | None = Field(None, ge=0)
    president_present: bool | None = None


class CriteriaIn(BaseModel):
    marche_id: str
    criteres_proposes: list[dict[str, Any]]
    date_proposition: date


def _criteria(ctx: CallContext, inp: CriteriaIn) -> RuleOut:
    try:
        m = get_market(ctx.session, ctx.principal, inp.marche_id)
    except MarketNotFound as exc:
        raise ToolRefused(str(exc)) from exc
    return engine.check_criteria_freeze((m.contrat or {}).get("methodologie_publiee"), m.date_limite_offres,
                                        inp.criteres_proposes, inp.date_proposition)


def register(reg: ToolRegistry) -> None:
    p, pe = ("passation",), ("passation", "execution")
    reg.register(ToolSpec("classify_purchase", "Nature et secteur de l'achat → catégorie de l'art. 50", ClassifyIn,
                          RuleOut, Niveau.N1, p, ROLES,
                          lambda c, i: engine.classify_purchase(repo(), i.nature, i.secteur, i.intitule, i.date_reference)))
    reg.register(ToolSpec("check_threshold", "Compatibilité d'un montant TTC avec les seuils de l'art. 50",
                          ThresholdIn, RuleOut, Niveau.N1, p, ROLES,
                          lambda c, i: engine.check_threshold(repo(), i.nature, i.secteur, i.montant, i.base_montant,
                                                              i.date_reference)))
    reg.register(ToolSpec("identify_commission", "Commission compétente et fondement, sans fusion des organes",
                          CommissionIn, RuleOut, Niveau.N1, pe, ROLES,
                          lambda c, i: engine.identify_commission(repo(), i.procedure, i.operation, i.date_reference)))
    reg.register(ToolSpec("check_quorum", "Convocation, majorité, président, date de séance", QuorumIn, RuleOut,
                          Niveau.N1, p, ROLES,
                          lambda c, i: engine.check_quorum(repo(), **i.model_dump())))
    reg.register(ToolSpec("check_criteria_freeze", "Aucun critère ajouté ou modifié après la date limite", CriteriaIn,
                          RuleOut, Niveau.N1, p, ROLES, _criteria))
