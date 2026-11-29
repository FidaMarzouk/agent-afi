"""Alertes, escalade et signalement d'une réponse erronée (cahier des charges § VI, annexe 2.5 et § XI).

- compute_alerts (N1) : rappel, imminente, échéance, dépassement, escalade au responsable, information DG ; chaque
  alerte affiche son fondement (délai, calcul, source). Seuils = paramètres internes proposés (rules/alertes.yaml).
- escalate_alert (N1) : dépose une demande dans la file du rôle responsable (dans l'application ; aucun envoi
  externe), sans doublon pour la même alerte.
- report_error (N1) : tout utilisateur signale une réponse erronée ; list_error_reports (N1, administrateur
  juridique) ; resolve_error_report (N2) : correction ou rejet motivé, validé, historique conservé.
"""

from datetime import date
from typing import Any, Literal

from pydantic import BaseModel, Field
from sqlalchemy import select

from core.models import AuditLog, ErrorReport, HumanRequest
from core.schemas import A_CONFIRMER, Etiquette
from security.guard import CallContext, Niveau, ToolRefused, ToolRegistry, ToolSpec
from security.permissions import ROLES
from tools.markets.service import search_markets
from tools.rules.engine import RuleOut
from tools.rules.tools import repo

TOUS = ("orchestrateur", "passation", "execution", "direction")
NIVEAUX = ("depassement", "echeance", "imminente", "rappel")


def _r() -> dict[str, Any]:
    return repo().get("ALERTES")


def _delais() -> dict[str, dict]:
    return {d["id"]: d for d in repo().get("DELAIS")["delais"]}


def _niveau(jours: int, borne: str | None, r: dict) -> str | None:
    n = r["niveaux"]
    if jours < 0:
        return "depassement" if borne in ("maximum", "exact", None) else None
    if jours == 0:
        return "echeance"
    if jours <= n["imminente"]:
        return "imminente"
    if jours <= n["rappel"]:
        return "rappel"
    return None


# ====================================================================== compute_alerts (N1)
class AlertIn(BaseModel):
    date_calcul: date | None = None
    marche_id: str | None = None


def alerts(ctx: CallContext, as_of: date, marche_id: str | None = None) -> list[dict[str, Any]]:
    from tools.dashboard.tools import _latest_deadlines
    from tools.deadlines.tools import ComputeIn, compute_for_market

    r, dl = _r(), _delais()
    resp = r["responsables_par_phase"]
    esc = r["escalade"]
    visibles = {m.id: m for m in search_markets(ctx.session, ctx.principal)}
    items: list[dict[str, Any]] = []
    vus = set()
    for d in _latest_deadlines(ctx):
        if d.echeance and d.market_id in visibles:
            items.append({"marche_id": d.market_id, "code": d.code_delai, "echeance": d.echeance, "borne": d.detail.get("borne"),
                          "statut_calcul": d.statut, "fondement": f"calcul n° {d.id} ({d.detail.get('intitule') or d.code_delai})"})
            vus.add((d.market_id, d.code_delai))
    for m in visibles.values():  # délai contractuel d'exécution (D07), recalculé à la date demandée
        if m.phase == "execution" and (m.id, "D07") not in vus:
            c = compute_for_market(ctx, ComputeIn(code="D07", marche_id=m.id, date_calcul=as_of, enregistrer=False))
            if c.echeance:
                items.append({"marche_id": m.id, "code": "D07", "echeance": c.echeance, "borne": "maximum",
                              "statut_calcul": c.statut, "fondement": "D07 recalculé (marché, ordre de service)"})
    out = []
    for it in items:
        if marche_id and it["marche_id"] != marche_id:
            continue
        jours = (it["echeance"] - as_of).days
        niv = _niveau(jours, it["borne"], r)
        if niv is None:
            continue
        de = dl.get(it["code"], {})
        role = resp.get(de.get("phase"), resp["defaut"])
        escalade = niv == "depassement" and esc["responsable_des"] == "depassement"
        info_dg = niv == "depassement" and -jours >= esc["information_dg_apres_jours"]
        out.append({"niveau": niv, "marche_id": it["marche_id"], "code": it["code"], "intitule": de.get("intitule", it["code"]),
                    "echeance": it["echeance"].isoformat(), "jours_restants": jours, "categorie": de.get("categorie", A_CONFIRMER),
                    "article": de.get("article"), "responsable_role": role, "responsable_nominatif": A_CONFIRMER,
                    "escalade_responsable": escalade, "information_dg": info_dg, "fondement": it["fondement"],
                    "statut_calcul": it["statut_calcul"],
                    "hypothese": it["statut_calcul"] == "hypothese_demonstration"})
    out.sort(key=lambda a: (NIVEAUX.index(a["niveau"]), a["jours_restants"]))
    return out


def _compute(ctx: CallContext, inp: AlertIn) -> RuleOut:
    as_of = inp.date_calcul or date.today()
    r = _r()
    al = alerts(ctx, as_of, inp.marche_id)
    dg = "direction_generale" in ctx.principal.roles
    if dg:  # la DG reçoit les dépassements escaladés, et les autres alertes en information
        al = [a for a in al if a["information_dg"]] + [a for a in al if not a["information_dg"]]
    compte = {n: sum(1 for a in al if a["niveau"] == n) for n in NIVEAUX}
    out = RuleOut(resultat=(f"{len(al)} alerte(s) au {as_of} : {compte['depassement']} dépassement(s), {compte['echeance']} "
                            f"échéance(s) du jour, {compte['imminente']} imminente(s), {compte['rappel']} rappel(s)."),
                  etiquette=Etiquette.interne, donnees={"date_calcul": as_of.isoformat(), "alertes": al, "compte": compte})
    n = r["niveaux"]
    out.calculs += [f"jours restants = échéance − {as_of}",
                    f"rappel : ≤ {n['rappel']} j ; imminente : ≤ {n['imminente']} j ; échéance : 0 ; dépassement : < 0 "
                    "(bornes maximum ou exacte)",
                    f"escalade au responsable dès le dépassement ; information DG après {r['escalade']['information_dg_apres_jours']} j"]
    out.avertissements.append("Seuils d'alerte et d'escalade : paramètres internes PROPOSÉS (à valider), pas des délais "
                              "légaux.")
    if any(a["hypothese"] for a in al):
        out.avertissements.append("Certaines échéances reposent sur une hypothèse de démonstration, non juridique.")
    if al:
        out.informations_manquantes.append(f"Responsable nominatif de chaque délai : {A_CONFIRMER} (rôle proposé affiché).")
    return out


# ====================================================================== escalate_alert (N1)
class EscalateIn(BaseModel):
    marche_id: str
    code: str = Field(pattern=r"^D\d{2}$")
    date_calcul: date | None = None
    vers_dg: bool = Field(False, description="informer aussi la Direction générale (si le seuil est atteint)")


def _escalate(ctx: CallContext, inp: EscalateIn) -> dict:
    as_of = inp.date_calcul or date.today()
    a = next((x for x in alerts(ctx, as_of, inp.marche_id) if x["code"] == inp.code), None)
    if a is None or a["niveau"] != "depassement":
        raise ToolRefused(f"Aucun dépassement de {inp.code} pour {inp.marche_id} au {as_of} : pas d'escalade.")
    roles = [a["responsable_role"]]
    if inp.vers_dg:
        if not a["information_dg"]:
            raise ToolRefused(f"Information DG prévue après {_r()['escalade']['information_dg_apres_jours']} jours de "
                              f"dépassement ({-a['jours_restants']} j à ce jour).")
        roles.append("direction_generale")
    cle = f"alerte:{inp.marche_id}:{inp.code}:{a['echeance']}"
    crees, existantes = [], []
    for role in roles:
        dej = ctx.session.scalars(select(HumanRequest).where(HumanRequest.destinataire_role == role,
                                                             HumanRequest.market_id == inp.marche_id)).all()
        if any((h.details or {}).get("cle_alerte") == cle for h in dej):
            existantes.append(role)
            continue
        h = HumanRequest(market_id=inp.marche_id, destinataire_role=role, cree_par=ctx.principal.user_id,
                         objet=f"Dépassement {inp.code} ({a['intitule']}) : échéance {a['echeance']}, "
                               f"{-a['jours_restants']} jour(s) de retard",
                         details={"cle_alerte": cle, "type": "escalade", "alerte": a, "information": role == "direction_generale"})
        ctx.session.add(h)
        ctx.session.flush()
        crees.append({"demande_id": h.id, "role": role})
    return {"alerte": a, "demandes_creees": crees, "deja_escaladee_a": existantes,
            "note": "Demande déposée dans la file du rôle, dans l'application : aucun envoi externe."}


class EscalateOut(BaseModel):
    alerte: dict[str, Any]
    demandes_creees: list[dict[str, Any]]
    deja_escaladee_a: list[str]
    note: str


# ====================================================================== signalements d'erreur
class ReportIn(BaseModel):
    description: str = Field(min_length=5, max_length=4000, description="ce qui est faux et pourquoi")
    question: str = Field("", max_length=8000)
    reponse: str = Field("", max_length=20000, description="réponse jugée erronée")
    correction_proposee: str | None = Field(None, max_length=8000)
    conversation_id: str | None = Field(None, max_length=64)
    audit_ref: int | None = Field(None, description="n° du journal de la réponse, si connu")


class ReportOut(BaseModel):
    signalement_id: int
    statut: str
    note: str


def _report(ctx: CallContext, inp: ReportIn) -> dict:
    if inp.audit_ref is not None and ctx.session.get(AuditLog, inp.audit_ref) is None:
        raise ToolRefused(f"Entrée de journal {inp.audit_ref} introuvable.")
    e = ErrorReport(signale_par=ctx.principal.user_id, conversation_id=inp.conversation_id, question=inp.question,
                    reponse=inp.reponse, description=inp.description, correction_proposee=inp.correction_proposee,
                    audit_ref=inp.audit_ref,
                    historique=[{"date": date.today().isoformat(), "par": ctx.principal.user_id, "action": "signalement",
                                 "texte": inp.description}])
    ctx.session.add(e)
    ctx.session.flush()
    return {"signalement_id": e.id, "statut": e.statut,
            "note": "Signalement enregistré ; il sera examiné par un administrateur juridique. La réponse d'origine "
                    "reste conservée."}


class ListReportsIn(BaseModel):
    statut: Literal["ouvert", "corrige", "rejete"] | None = None


class ListReportsOut(BaseModel):
    signalements: list[dict[str, Any]]


def _view(e: ErrorReport) -> dict:
    return {"id": e.id, "signale_par": e.signale_par, "statut": e.statut, "description": e.description,
            "question": e.question[:500], "reponse": e.reponse[:1000], "correction_proposee": e.correction_proposee,
            "audit_ref": e.audit_ref, "historique": e.historique, "date": e.created_at.date().isoformat() if e.created_at else None}


def _list_reports(ctx: CallContext, inp: ListReportsIn) -> dict:
    stmt = select(ErrorReport).order_by(ErrorReport.id.desc())
    if inp.statut:
        stmt = stmt.where(ErrorReport.statut == inp.statut)
    if "admin_juridique" not in ctx.principal.roles:  # chacun voit ses propres signalements
        stmt = stmt.where(ErrorReport.signale_par == ctx.principal.user_id)
    return {"signalements": [_view(e) for e in ctx.session.scalars(stmt.limit(200))]}


class ResolveIn(BaseModel):
    signalement_id: int
    decision: Literal["corrige", "rejete"]
    motif: str = Field(min_length=5, max_length=4000)
    correction: str | None = Field(None, max_length=8000, description="texte corrigé de la réponse (si corrigé)")


class ResolveOut(BaseModel):
    signalement_id: int
    statut: str


def _get_open(ctx: CallContext, inp: ResolveIn) -> ErrorReport:
    e = ctx.session.get(ErrorReport, inp.signalement_id)
    if e is None:
        raise ToolRefused(f"Signalement {inp.signalement_id} introuvable.")
    if e.statut != "ouvert":
        raise ToolRefused(f"Signalement {e.id} déjà traité ({e.statut}).")
    if inp.decision == "corrige" and not (inp.correction or e.correction_proposee):
        raise ToolRefused("Une correction doit être fournie pour clore le signalement comme « corrigé ».")
    return e


def _resolve_preview(ctx: CallContext, inp: ResolveIn) -> dict:
    e = _get_open(ctx, inp)
    return {"signalement": e.id, "decision": inp.decision, "motif": inp.motif,
            "correction": inp.correction or e.correction_proposee, "reponse_initiale": e.reponse[:500]}


def _resolve(ctx: CallContext, inp: ResolveIn) -> dict:
    e = _get_open(ctx, inp)
    e.statut = inp.decision
    if inp.correction:
        e.correction_proposee = inp.correction
    e.historique = [*e.historique, {"date": date.today().isoformat(), "par": ctx.principal.user_id,
                                    "action": inp.decision, "texte": inp.motif, "correction": inp.correction}]
    ctx.session.flush()
    return {"signalement_id": e.id, "statut": e.statut}


def register(reg: ToolRegistry) -> None:
    reg.register(ToolSpec("compute_alerts", "Alertes sur les échéances : rappel, imminente, échéance, dépassement, "
                          "escalade au responsable et information DG, avec fondement", AlertIn, RuleOut, Niveau.N1,
                          TOUS, ROLES, _compute))
    reg.register(ToolSpec("escalate_alert", "Escalader un dépassement au rôle responsable (et à la DG si prévu) : demande "
                          "dans l'application, sans doublon", EscalateIn, EscalateOut, Niveau.N1,
                          ("orchestrateur", "passation", "execution"), ROLES, _escalate))
    reg.register(ToolSpec("report_error", "Signaler une réponse erronée de l'assistant (conservée avec son historique)",
                          ReportIn, ReportOut, Niveau.N1, TOUS, ROLES, _report))
    reg.register(ToolSpec("list_error_reports", "Signalements de réponses erronées (tous pour l'administrateur juridique, "
                          "les siens sinon)", ListReportsIn, ListReportsOut, Niveau.N1, TOUS, ROLES, _list_reports))
    reg.register(ToolSpec("resolve_error_report", "Clore un signalement : correction ou rejet motivé (validation humaine)",
                          ResolveIn, ResolveOut, Niveau.N2, ("orchestrateur",), ("admin_juridique",), _resolve,
                          preview=_resolve_preview, validator_roles=("admin_juridique",)))
