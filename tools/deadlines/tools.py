"""Outils de délais : calcul (N1), liste des échéances (N1), complétude / suspension / activation (N2)."""

from datetime import date, timedelta
from functools import lru_cache
from typing import Any, Literal

from pydantic import BaseModel, Field, model_validator
from sqlalchemy import select

from core.models import Completeness, DeadlineComputation, Market, RuleActivation, Suspension
from security.guard import CallContext, Niveau, ToolRefused, ToolRegistry, ToolSpec
from security.permissions import ROLES, market_read_filter
from tools.deadlines.calendar import Calendar
from tools.deadlines.engine import HYPOTHESE_KEYS, Adjustment, DeadlineOut, Inputs, Trigger, compute
from tools.markets.service import MarketNotFound, get_market
from tools.rules.repository import RuleRepository

OBJETS_COMPLETUDE = ("dossier_controle", "reglement_definitif", "ordre_paiement", "dossier_evaluation_secretariat")
CHAMPS_CONTRAT = {"D07": "date_ordre_service_commencement", "D13": "date_reception_definitive"}


@lru_cache
def _repo() -> RuleRepository:
    return RuleRepository()


def _rules() -> tuple[dict, dict[str, dict]]:
    data = _repo().get("DELAIS").data
    return data, {d["id"]: d for d in data["delais"]}


def _market(ctx: CallContext, market_id: str) -> Market:
    try:
        return get_market(ctx.session, ctx.principal, market_id)
    except MarketNotFound as exc:
        raise ToolRefused(str(exc)) from exc


def _no_future(d: date, what: str) -> None:
    if d > date.today():
        raise ToolRefused(f"{what} ne peut pas être dans le futur.")


# ====================================================================== compute_deadline (N1)
class DureeFixee(BaseModel):
    valeur: int = Field(ge=1)
    unite: str
    piece: str = Field(min_length=3)


class ComputeIn(BaseModel):
    code: str
    marche_id: str
    date_declencheur: date | None = None
    piece_declencheur: str | None = None
    date_calcul: date | None = Field(None, description="Date à laquelle on se place (calcul rétroactif possible)")
    hypothese: dict[str, Any] = Field(default_factory=dict, description="Hypothèse de démonstration, non juridique")
    duree_fixee: DureeFixee | None = None
    cas_particulier: bool = False
    enregistrer: bool = True

    @model_validator(mode="after")
    def _hyp_keys(self):
        bad = set(self.hypothese) - set(HYPOTHESE_KEYS)
        if bad:
            raise ValueError(f"Clés d'hypothèse non autorisées : {sorted(bad)}")
        return self


def _activation(ctx: CallContext, code: str, as_of: date) -> RuleActivation | None:
    stmt = (select(RuleActivation).where(RuleActivation.code_regle == code, RuleActivation.note_date <= as_of)
            .order_by(RuleActivation.id.desc()))
    return ctx.session.scalars(stmt).first()


def _find_completeness(ctx: CallContext, market_id: str, objet: str, as_of: date) -> Completeness | None:
    stmt = (select(Completeness).where(Completeness.market_id == market_id, Completeness.objet == objet,
                                       Completeness.date_constat <= as_of).order_by(Completeness.id.desc()))
    return ctx.session.scalars(stmt).first()


def compute_for_market(ctx: CallContext, inp: ComputeIn) -> DeadlineOut:
    data, rules = _rules()
    rule = rules.get(inp.code)
    if rule is None:
        raise ToolRefused(f"Délai inconnu : {inp.code} (référentiel : {', '.join(rules)})")
    m = _market(ctx, inp.marche_id)
    as_of = inp.date_calcul or date.today()
    defaults = data["valeurs_par_defaut"]
    x = Inputs(hypothese=dict(inp.hypothese), cas_particulier=inp.cas_particulier,
               duree_fixee=inp.duree_fixee.model_dump() if inp.duree_fixee else None,
               contrat_delai=(m.contrat or {}).get("delai_execution"))

    # activation (D15)
    if not rule.get("actif", defaults.get("actif", True)):
        act = _activation(ctx, inp.code, as_of)
        x.active = act is not None
        if act:
            x.activation = {"note_reference": act.note_reference, "note_date": act.note_date.isoformat(),
                            "point_depart": act.point_depart, "service_responsable": act.service_responsable}

    # déclencheur
    objet = rule.get("exige_completude")
    if objet:
        c = _find_completeness(ctx, m.id, objet, as_of)
        if c:
            x.trigger = Trigger(c.date_constat, f"constat de complétude n°{c.id} ({len(c.pieces)} pièce(s)) par {c.constate_par}",
                                "completude")
        else:
            x.blocage = (f"constat humain daté de complétude « {objet} » avec la liste des pièces (confirm_completeness) : "
                         "un dossier n'est jamais réputé complet automatiquement")
    elif inp.date_declencheur:
        if not inp.piece_declencheur:
            x.blocage = f"pièce justificative du déclencheur ({rule['piece']})"
        else:
            x.trigger = Trigger(inp.date_declencheur, inp.piece_declencheur, "saisie")
    elif inp.code in CHAMPS_CONTRAT and (m.contrat or {}).get(CHAMPS_CONTRAT[inp.code]):
        d = date.fromisoformat(str(m.contrat[CHAMPS_CONTRAT[inp.code]]))
        if d <= as_of:
            x.trigger = Trigger(d, f"fiche marché ({CHAMPS_CONTRAT[inp.code]})", "contrat")

    # ajustements validés
    for s in ctx.session.scalars(select(Suspension).where(Suspension.market_id == m.id, Suspension.code_delai == inp.code)):
        x.adjustments.append(Adjustment(s.type, s.piece, s.date_piece, s.date_debut, s.date_fin, s.jours))

    out = compute(rule, defaults, x, Calendar.load(_repo()), as_of, data["texte_reference"], data["lien_reference"],
                  data.get("version_reference", "a_confirmer"))
    out.avertissements = list(dict.fromkeys(out.avertissements))

    # historique : on conserve tout, un nouveau calcul remplace sans effacer
    prev = ctx.session.scalars(select(DeadlineComputation).where(
        DeadlineComputation.market_id == m.id, DeadlineComputation.code_delai == inp.code)
        .order_by(DeadlineComputation.id)).all()
    out.historique = [{"id": p.id, "date_calcul": p.date_calcul.isoformat(), "statut": p.statut,
                       "echeance": p.echeance.isoformat() if p.echeance else None} for p in prev]
    if inp.enregistrer:
        ctx.session.add(DeadlineComputation(
            market_id=m.id, code_delai=inp.code, statut=out.statut, echeance=out.echeance, date_calcul=as_of,
            detail=out.model_dump(mode="json", exclude={"historique"}), calcule_par=ctx.principal.user_id,
            remplace_id=prev[-1].id if prev else None))
        ctx.session.flush()
    return out


# ====================================================================== list_deadlines (N1)
class ListIn(BaseModel):
    date_calcul: date | None = None
    horizon_jours: int = Field(5, ge=0, le=365, description="Paramètre d'alerte INDICATIF (pas un délai légal)")
    marche_id: str | None = None


class ListOut(BaseModel):
    date_calcul: date
    horizon_jours: int
    depassees: list[dict[str, Any]]
    proches: list[dict[str, Any]]
    autres: list[dict[str, Any]]
    sans_echeance: list[dict[str, Any]]
    avertissements: list[str]


def list_deadlines(ctx: CallContext, inp: ListIn) -> dict:
    as_of = inp.date_calcul or date.today()
    stmt = (select(DeadlineComputation).join(Market, Market.id == DeadlineComputation.market_id)
            .where(market_read_filter(ctx.principal), DeadlineComputation.date_calcul <= as_of)
            .order_by(DeadlineComputation.id))
    if inp.marche_id:
        stmt = stmt.where(DeadlineComputation.market_id == inp.marche_id)
    latest: dict[tuple[str, str], DeadlineComputation] = {}
    for dc in ctx.session.scalars(stmt):
        latest[(dc.market_id, dc.code_delai)] = dc
    res: dict[str, list] = {"depassees": [], "proches": [], "autres": [], "sans_echeance": []}
    for (mid, code), dc in sorted(latest.items()):
        item = {"marche_id": mid, "code": code, "intitule": dc.detail.get("intitule"), "statut": dc.statut,
                "echeance": dc.echeance.isoformat() if dc.echeance else None, "calcul_id": dc.id,
                "borne": dc.detail.get("borne"), "etiquette": dc.detail.get("etiquette")}
        if dc.echeance is None:
            res["sans_echeance"].append(item)
        elif dc.echeance < as_of and dc.detail.get("borne") in ("maximum", "exact"):
            res["depassees"].append(item)
        elif as_of <= dc.echeance <= as_of + timedelta(days=inp.horizon_jours):
            res["proches"].append(item)
        else:
            res["autres"].append(item)
    warns = [f"Horizon d'alerte de {inp.horizon_jours} jours : paramètre interne indicatif, pas un délai légal."]
    if any(i["statut"] == "hypothese_demonstration" for v in res.values() for i in v):
        warns.append("Certaines échéances reposent sur une hypothèse de démonstration, non juridique.")
    return {"date_calcul": as_of, "horizon_jours": inp.horizon_jours, **res, "avertissements": warns}


# ====================================================================== confirm_completeness (N2)
class CompletenessIn(BaseModel):
    marche_id: str
    objet: Literal["dossier_controle", "reglement_definitif", "ordre_paiement", "dossier_evaluation_secretariat"]
    date_constat: date
    pieces: list[str] = Field(min_length=1)


class IdOut(BaseModel):
    id: int
    message: str


def _completeness_preview(ctx: CallContext, inp: CompletenessIn) -> dict:
    _market(ctx, inp.marche_id)
    _no_future(inp.date_constat, "La date du constat")
    return {**inp.model_dump(mode="json"), "constate_par": ctx.principal.user_id,
            "effet": "Ce constat déclenche les délais qui exigent un dossier complet (D06, D12, D14, D15)."}


def _completeness(ctx: CallContext, inp: CompletenessIn) -> dict:
    _completeness_preview(ctx, inp)
    c = Completeness(market_id=inp.marche_id, objet=inp.objet, date_constat=inp.date_constat, pieces=inp.pieces,
                     constate_par=ctx.principal.user_id)
    ctx.session.add(c)
    ctx.session.flush()
    return {"id": c.id, "message": f"Complétude « {inp.objet} » constatée le {inp.date_constat} ({len(inp.pieces)} pièces)."}


# ====================================================================== apply_suspension (N2)
class SuspensionIn(BaseModel):
    marche_id: str
    code_delai: str
    type: Literal["suspension", "prorogation"]
    date_debut: date | None = None
    date_fin: date | None = None
    jours: int | None = Field(None, ge=1)
    piece: str = Field(min_length=3)
    date_piece: date

    @model_validator(mode="after")
    def _shape(self):
        if self.type == "suspension" and not (self.date_debut and self.date_fin and self.date_debut <= self.date_fin):
            raise ValueError("Une suspension exige date_debut <= date_fin.")
        if self.type == "prorogation" and not self.jours:
            raise ValueError("Une prorogation exige un nombre de jours.")
        return self


def _suspension_preview(ctx: CallContext, inp: SuspensionIn) -> dict:
    _market(ctx, inp.marche_id)
    if inp.code_delai not in _rules()[1]:
        raise ToolRefused(f"Délai inconnu : {inp.code_delai}")
    _no_future(inp.date_piece, "La date de la pièce")
    return inp.model_dump(mode="json")


def _suspension(ctx: CallContext, inp: SuspensionIn) -> dict:
    _suspension_preview(ctx, inp)
    s = Suspension(market_id=inp.marche_id, code_delai=inp.code_delai, type=inp.type, date_debut=inp.date_debut,
                   date_fin=inp.date_fin, jours=inp.jours, piece=inp.piece, date_piece=inp.date_piece,
                   saisi_par=ctx.principal.user_id)
    ctx.session.add(s)
    ctx.session.flush()
    return {"id": s.id, "message": f"{inp.type.capitalize()} enregistrée pour {inp.code_delai} (pièce : {inp.piece})."}


# ====================================================================== activate_rule (N2, administrateur juridique)
class ActivateIn(BaseModel):
    code_regle: str
    note_reference: str = Field(min_length=3)
    note_date: date
    point_depart: str = Field(min_length=3)
    service_responsable: str = Field(min_length=2)
    suspensions: str = Field(min_length=3, description="Suspensions prévues par la note, ou « aucune » explicitement")


def _activate_preview(ctx: CallContext, inp: ActivateIn) -> dict:
    rule = _rules()[1].get(inp.code_regle)
    if rule is None or rule.get("actif", True):
        raise ToolRefused(f"{inp.code_regle} n'est pas une règle interne en attente d'activation.")
    _no_future(inp.note_date, "La date de la note")
    return {**inp.model_dump(mode="json"), "intitule": rule["intitule"],
            "avertissement": "Délai INTERNE AFI : il ne sera jamais présenté comme un délai légal."}


def _activate(ctx: CallContext, inp: ActivateIn) -> dict:
    _activate_preview(ctx, inp)
    a = RuleActivation(**inp.model_dump(), active_par=ctx.principal.user_id)
    ctx.session.add(a)
    ctx.session.flush()
    return {"id": a.id, "message": f"{inp.code_regle} activé sur la base de la note {inp.note_reference}."}


def register(reg: ToolRegistry) -> None:
    pe, tous = ("passation", "execution"), ("passation", "execution", "direction")
    reg.register(ToolSpec("compute_deadline", "Calcul d'une échéance détaillé pas à pas", ComputeIn, DeadlineOut,
                          Niveau.N1, pe, ROLES, compute_for_market))
    reg.register(ToolSpec("list_deadlines", "Échéances proches et dépassées des marchés autorisés", ListIn, ListOut,
                          Niveau.N1, tous, ROLES, list_deadlines))
    reg.register(ToolSpec("confirm_completeness", "Constat humain daté de complétude d'un dossier, avec ses pièces",
                          CompletenessIn, IdOut, Niveau.N2, pe,
                          ("service_marches", "secretariat_permanent", "membre_commission", "direction_financiere"),
                          _completeness, preview=_completeness_preview,
                          validator_roles=("service_marches", "secretariat_permanent", "direction_financiere")))
    reg.register(ToolSpec("apply_suspension", "Suspension ou prorogation d'un délai sur pièce datée", SuspensionIn,
                          IdOut, Niveau.N2, pe, ("service_marches", "acheteur_public", "direction_technique"),
                          _suspension, preview=_suspension_preview,
                          validator_roles=("service_marches", "acheteur_public")))
    reg.register(ToolSpec("activate_rule", "Activation d'un délai interne sur note DG validée", ActivateIn, IdOut,
                          Niveau.N2, ("orchestrateur", "passation", "execution"), ("admin_juridique",), _activate,
                          preview=_activate_preview, validator_roles=("admin_juridique",)))
