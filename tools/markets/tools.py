"""Outils marchés : consultation (N1), modification et journal d'événements (N2)."""

from datetime import date
from decimal import Decimal
from typing import Any

from pydantic import BaseModel, Field

from core.models import MarketEvent, Validation
from security.guard import CallContext, Niveau, ToolRefused, ToolRegistry, ToolSpec
from security.permissions import ROLES
from security.reserved import RESERVED_ACTIONS
from tools.markets.service import MarketNotFound, get_market, market_to_dict, search_markets

SOUS_AGENTS = ("passation", "execution", "direction")
ROLES_ECRITURE = ("service_marches", "acheteur_public", "direction_technique", "direction_financiere",
                  "secretariat_permanent", "membre_commission")
VALIDATEURS = ("service_marches", "acheteur_public")

# Champs modifiables par update_market. Procédure, titulaire, phase : uniquement via une décision humaine.
CHAMPS_MODIFIABLES = ("objet", "nature", "secteur", "montant_estime_ttc", "date_limite_offres")


def _market(ctx: CallContext, market_id: str):
    try:
        return get_market(ctx.session, ctx.principal, market_id)
    except MarketNotFound as exc:
        raise ToolRefused(str(exc)) from exc


# ---------------------------------------------------------------- consultation
class SearchIn(BaseModel):
    texte: str | None = None
    phase: str | None = None
    nature: str | None = None


class MarketsOut(BaseModel):
    marches: list[dict[str, Any]]


class GetIn(BaseModel):
    marche_id: str


class MarketOut(BaseModel):
    marche: dict[str, Any]


def _search(ctx: CallContext, inp: SearchIn) -> dict:
    found = search_markets(ctx.session, ctx.principal, inp.texte, inp.phase, inp.nature)
    return {"marches": [market_to_dict(m) for m in found]}


def _get(ctx: CallContext, inp: GetIn) -> dict:
    return {"marche": market_to_dict(_market(ctx, inp.marche_id))}


# ---------------------------------------------------------------- modification (N2)
class UpdateIn(BaseModel):
    marche_id: str
    modifications: dict[str, Any] = Field(min_length=1)
    piece: str = Field(min_length=3, description="Pièce justificative (référence)")
    motif: str = Field(min_length=3)


class UpdateOut(BaseModel):
    marche: dict[str, Any]
    evenement_id: int


def _check_fields(inp: UpdateIn) -> None:
    interdits = set(inp.modifications) - set(CHAMPS_MODIFIABLES)
    if interdits:
        raise ToolRefused(
            f"Champs non modifiables par l'agent : {sorted(interdits)}. "
            "La procédure, le titulaire et la phase résultent d'une décision humaine (record_decision)."
        )


def _update_preview(ctx: CallContext, inp: UpdateIn) -> dict:
    _check_fields(inp)
    m = _market(ctx, inp.marche_id)
    avant = market_to_dict(m)
    return {
        "marche_id": m.id,
        "version_marche": m.version,
        "changements": [{"champ": k, "avant": avant.get(k), "apres": v} for k, v in inp.modifications.items()],
        "piece": inp.piece,
        "motif": inp.motif,
    }


def _update_precheck(ctx: CallContext, inp: UpdateIn, v: Validation) -> None:
    m = _market(ctx, inp.marche_id)
    if m.version != v.apercu.get("version_marche"):
        raise ToolRefused("Le marché a changé depuis l'aperçu validé : nouvelle validation requise.")


def _update(ctx: CallContext, inp: UpdateIn) -> dict:
    _check_fields(inp)
    m = _market(ctx, inp.marche_id)
    for k, v in inp.modifications.items():
        if k == "montant_estime_ttc":
            v = Decimal(str(v))
        elif k == "date_limite_offres" and v is not None:
            v = date.fromisoformat(str(v))
        setattr(m, k, v)
    m.version += 1
    ev = MarketEvent(
        market_id=m.id, type="modification_fiche", date_evenement=date.today(), piece=inp.piece,
        details={"modifications": inp.modifications, "motif": inp.motif}, saisi_par=ctx.principal.user_id,
    )
    ctx.session.add(ev)
    ctx.session.flush()
    return {"marche": market_to_dict(m), "evenement_id": ev.id}


class EventIn(BaseModel):
    marche_id: str
    type: str = Field(min_length=3)
    date_evenement: date
    piece: str = Field(min_length=3)
    details: dict[str, Any] = Field(default_factory=dict)


class EventOut(BaseModel):
    evenement_id: int


def _check_event_type(inp: EventIn) -> None:
    if inp.type in RESERVED_ACTIONS or inp.type.startswith(("attribution", "decision")):
        raise ToolRefused("Une décision humaine s'enregistre avec record_decision (auteur habilité et preuve).")


def _event_preview(ctx: CallContext, inp: EventIn) -> dict:
    _check_event_type(inp)
    _market(ctx, inp.marche_id)
    return {"marche_id": inp.marche_id, "evenement": inp.type, "date": inp.date_evenement.isoformat(), "piece": inp.piece}


def _log_event(ctx: CallContext, inp: EventIn) -> dict:
    _check_event_type(inp)
    _market(ctx, inp.marche_id)
    ev = MarketEvent(market_id=inp.marche_id, type=inp.type, date_evenement=inp.date_evenement, piece=inp.piece,
                     details=inp.details, saisi_par=ctx.principal.user_id)
    ctx.session.add(ev)
    ctx.session.flush()
    return {"evenement_id": ev.id}


# ---------------------------------------------------------------- plan prévisionnel (lecture seule)
class PlanIn(BaseModel):
    texte: str | None = Field(None, description="mot de l'objet recherché ; vide = tout le plan")
    categorie: str | None = Field(None, description="appel_offres ou consultation")
    annee: int | None = None


class PlanOut(BaseModel):
    lignes: list[dict[str, Any]]
    total_kdt: str
    source: dict[str, Any]


def _search_plan(ctx: CallContext, inp: PlanIn) -> dict:
    """Lignes du plan prévisionnel AFI (données internes RÉELLES) : valeurs telles que saisies, anomalies affichées."""
    from sqlalchemy import inspect, select

    from core.models import PlanItem
    from security.permissions import _conf_allowed

    if not inspect(ctx.session.get_bind()).has_table("plan_items"):
        raise ToolRefused("Plan prévisionnel non importé (uv run afi importer-plan).")
    q = select(PlanItem).where(PlanItem.confidentialite.in_(_conf_allowed(ctx.principal)))
    if inp.categorie:
        q = q.where(PlanItem.categorie == inp.categorie)
    if inp.annee:
        q = q.where(PlanItem.annee == inp.annee)
    rows = list(ctx.session.scalars(q.order_by(PlanItem.categorie, PlanItem.numero)))
    if inp.texte:
        mots = [m for m in inp.texte.lower().split() if len(m) > 3]
        rows = [r for r in rows if any(m in r.objet.lower() for m in mots)] or rows
    if not rows:
        raise ToolRefused("Aucune ligne du plan prévisionnel accessible avec vos droits.")
    lignes = [{"id": r.id, "categorie": r.categorie, "numero": r.numero, "objet": r.objet,
               "cout_estime_kdt": None if r.cout_estime_kdt is None else str(r.cout_estime_kdt),
               "mode_passation": r.mode_passation, "procedure": r.procedure, "jalons": r.jalons,
               "anomalies": r.anomalies} for r in rows]
    total = sum((r.cout_estime_kdt or Decimal(0)) for r in rows)
    return {"lignes": lignes, "total_kdt": str(total),
            "source": {"texte": f"Plan prévisionnel AFI {rows[0].annee} ({rows[0].version_plan})",
                       "fichier": rows[0].source_fichier, "empreinte": rows[0].source_empreinte,
                       "confidentialite": "interne", "etiquette": "interne"}}


def register(reg: ToolRegistry) -> None:
    reg.register(ToolSpec("search_plan", "Consulter le plan prévisionnel annuel des achats de l'AFI (interne)", PlanIn,
                          PlanOut, Niveau.N1, SOUS_AGENTS, ROLES, _search_plan))
    reg.register(ToolSpec("search_markets", "Rechercher les marchés autorisés", SearchIn, MarketsOut, Niveau.N1,
                          SOUS_AGENTS, ROLES, _search))
    reg.register(ToolSpec("get_market", "Consulter la fiche d'un marché autorisé", GetIn, MarketOut, Niveau.N1,
                          SOUS_AGENTS, ROLES, _get))
    reg.register(ToolSpec("update_market", "Modifier la fiche d'un marché, avec pièce justificative", UpdateIn,
                          UpdateOut, Niveau.N2, ("passation", "execution"), ROLES_ECRITURE, _update,
                          preview=_update_preview, validator_roles=VALIDATEURS, precheck=_update_precheck))
    reg.register(ToolSpec("log_event", "Enregistrer un événement de marché avec sa pièce", EventIn, EventOut,
                          Niveau.N2, ("passation", "execution"), ROLES_ECRITURE, _log_event,
                          preview=_event_preview, validator_roles=VALIDATEURS))

