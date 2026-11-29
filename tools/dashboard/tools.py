"""Pilotage Direction Générale : indicateurs définis et traçables (compute_kpi), décisions attendues
(list_pending_decisions). Lecture seule ; chaque valeur est accompagnée des éléments qui la composent."""

from collections import defaultdict
from datetime import date, timedelta
from decimal import Decimal
from typing import Any

from pydantic import BaseModel, Field
from sqlalchemy import select

from core.models import DeadlineComputation, HumanRequest, Market, PaymentEvent, PlanItem, Validation
from core.schemas import Etiquette
from security.guard import CallContext, Niveau, ToolRegistry, ToolSpec
from security.permissions import ROLES, _conf_allowed, market_read_filter
from tools.markets.service import search_markets
from tools.rules.tools import repo

DG = ("direction", "orchestrateur")


def _defs() -> dict:
    return repo().get("INDICATEURS-DG").data


def _kpi(code: str, valeur: Any, elements: list, calcul: list[str], perimetre: str, avert: list[str] | None = None) -> dict:
    d = _defs()["indicateurs"][code]
    return {"code": code, "libelle": d["libelle"], "valeur": valeur, "unite": d["unite"], "formule": d["formule"],
            "perimetre": perimetre, "elements": elements, "calcul": calcul, "etiquette_valeur": Etiquette.interne.value,
            "etiquette_definition": Etiquette.recommandation.value, "avertissements": avert or []}


def _latest_deadlines(ctx: CallContext) -> list[DeadlineComputation]:
    stmt = (select(DeadlineComputation).join(Market, Market.id == DeadlineComputation.market_id)
            .where(market_read_filter(ctx.principal)).order_by(DeadlineComputation.id))
    latest: dict[tuple, DeadlineComputation] = {}
    for dc in ctx.session.scalars(stmt):
        latest[(dc.market_id, dc.code_delai)] = dc
    return list(latest.values())


def pending(ctx: CallContext) -> list[dict]:
    p = ctx.principal
    dg = "direction_generale" in p.roles
    visible = {m.id for m in search_markets(ctx.session, p)}
    out = []
    for v in ctx.session.scalars(select(Validation).where(Validation.statut == "en_attente").order_by(Validation.created_at)):
        mine = v.demande_par == p.user_id or set(p.roles) & set(v.roles_validateurs)
        mid = (v.parametres or {}).get("marche_id")
        if mine or (dg and (mid is None or mid in visible)):
            out.append({"type": "validation_N2", "id": v.id, "objet": f"{v.outil} demandé par {v.demande_par}",
                        "marche_id": mid, "qui_decide": ", ".join(v.roles_validateurs),
                        "depuis": v.created_at.date().isoformat() if v.created_at else None,
                        "pour": "action" if set(p.roles) & set(v.roles_validateurs) else "information"})
    for h in ctx.session.scalars(select(HumanRequest).where(HumanRequest.statut == "en_attente").order_by(HumanRequest.id)):
        if h.destinataire_role in p.roles or h.cree_par == p.user_id or (dg and (h.market_id is None or h.market_id in visible)):
            out.append({"type": "demande", "id": h.id, "objet": h.objet, "marche_id": h.market_id, "qui_decide": h.destinataire_role,
                        "depuis": h.created_at.date().isoformat() if h.created_at else None,
                        "pour": "action" if h.destinataire_role in p.roles else "information"})
    return out


class KpiIn(BaseModel):
    date_calcul: date | None = None
    indicateurs: list[str] | None = Field(None, description="Codes K01…K10 (par défaut : tous)")


class KpiOut(BaseModel):
    date_calcul: date
    indicateurs: list[dict[str, Any]]
    statut_definitions: str
    avertissements: list[str]


def compute_kpis(ctx: CallContext, inp: KpiIn) -> dict:
    from tools.deadlines.tools import ComputeIn, compute_for_market
    from tools.execution.tools import PenIn, _penalites

    as_of = inp.date_calcul or date.today()
    want = set(inp.indicateurs or _defs()["indicateurs"])
    markets = search_markets(ctx.session, ctx.principal)
    per = f"{len(markets)} marché(s) visibles par {ctx.principal.user_id}"
    out = []
    if {"K01", "K02"} & want:
        by = defaultdict(list)
        for m in markets:
            by[m.phase].append(m)
        if "K01" in want:
            out.append(_kpi("K01", {ph: len(ms) for ph, ms in sorted(by.items())},
                            [{"phase": ph, "marches": [m.id for m in ms]} for ph, ms in sorted(by.items())],
                            [f"{ph} : {len(ms)}" for ph, ms in sorted(by.items())], per))
        if "K02" in want:
            vals = {ph: str(sum((m.montant_estime_ttc or Decimal(0)) for m in ms)) for ph, ms in sorted(by.items())}
            out.append(_kpi("K02", vals, [{"marche_id": m.id, "phase": m.phase, "montant": str(m.montant_estime_ttc)} for m in markets],
                            [f"{ph} : {' + '.join(str(m.montant_estime_ttc) for m in ms)} = {vals[ph]}" for ph, ms in sorted(by.items())],
                            per, ["Montants estimés TTC (données FICTIVES de démonstration)."]))
    if {"K03", "K04"} & want:
        dl = _latest_deadlines(ctx)
        horizon = _defs()["horizon_echeances_proches_jours"]
        dep = [d for d in dl if d.echeance and d.echeance < as_of and d.detail.get("borne") in ("maximum", "exact")]
        pro = [d for d in dl if d.echeance and as_of <= d.echeance <= as_of + timedelta(days=horizon)]
        row = lambda d: {"marche_id": d.market_id, "delai": d.code_delai, "echeance": d.echeance.isoformat(),  # noqa: E731
                         "statut_calcul": d.statut, "calcul_id": d.id}
        hyp = ["Certaines échéances reposent sur une hypothèse de démonstration (non juridique)."] \
            if any(d.statut == "hypothese_demonstration" for d in dep + pro) else []
        if "K03" in want:
            out.append(_kpi("K03", len(dep), [row(d) for d in dep], [f"{len(dl)} échéance(s) suivie(s), {len(dep)} dépassée(s) au {as_of}"], per, hyp))
        if "K04" in want:
            out.append(_kpi("K04", len(pro), [row(d) for d in pro], [f"horizon indicatif : {horizon} jours"], per, hyp))
    late, pens = [], []
    if {"K05", "K06"} & want:
        for m in markets:
            if m.phase != "execution":
                continue
            d07 = compute_for_market(ctx, ComputeIn(code="D07", marche_id=m.id, date_calcul=as_of, enregistrer=False))
            if d07.echeance and d07.echeance < as_of:
                late.append({"marche_id": m.id, "echeance": d07.echeance.isoformat(), "jours_retard": (as_of - d07.echeance).days})
                pr = _penalites(ctx, PenIn(marche_id=m.id, date_calcul=as_of))
                if pr.donnees.get("penalites"):
                    pens.append({"marche_id": m.id, "penalites": pr.donnees["penalites"], "statut": pr.resultat})
        if "K05" in want:
            out.append(_kpi("K05", len(late), late, [f"{x['marche_id']} : {x['jours_retard']} j après le {x['echeance']}" for x in late], per))
        if "K06" in want:
            tot = sum(Decimal(x["penalites"]) for x in pens)
            out.append(_kpi("K06", str(tot), pens, [" + ".join(x["penalites"] for x in pens) + f" = {tot}" if pens else "aucune"], per,
                            ["Pénalités provisoires : leur application est décidée par l'acheteur public."] if pens else []))
    if "K07" in want:
        ids = {m.id for m in markets}
        evs = defaultdict(dict)
        for e in ctx.session.scalars(select(PaymentEvent).where(PaymentEvent.date_etape <= as_of).order_by(PaymentEvent.id)):
            if e.market_id in ids:
                evs[(e.market_id, e.decompte)][e.etape] = e.date_etape
        durees = []
        for (mid, dp), st in sorted(evs.items()):
            dep = st.get("regularisation") or st.get("constatation")
            if dep and "mandatement" in st:
                durees.append({"marche_id": mid, "decompte": dp, "jours": (st["mandatement"] - dep).days})
        moy = round(sum(x["jours"] for x in durees) / len(durees), 1) if durees else None
        out.append(_kpi("K07", moy, durees, [f"moyenne de {[x['jours'] for x in durees]}"] if durees else ["aucun décompte mandaté"], per,
                        ["Jours calendaires écoulés (fait) ; la qualification de retard dépend de l'unité légale, non écrite."]))
    if "K08" in want:
        pdg = pending(ctx)
        out.append(_kpi("K08", len(pdg), pdg, [f"{sum(x['type'] == 'validation_N2' for x in pdg)} validation(s), "
                                               f"{sum(x['type'] == 'demande' for x in pdg)} demande(s)"], f"éléments visibles par {ctx.principal.user_id}"))
    if {"K09", "K10"} & want:
        if "interne" not in _conf_allowed(ctx.principal):
            out.append({"code": "K09-K10", "libelle": "Plan prévisionnel", "valeur": None, "avertissements":
                        ["Plan prévisionnel interne : non accessible avec votre niveau de confidentialité."]})
        else:
            items = list(ctx.session.scalars(select(PlanItem).order_by(PlanItem.id)))
            if "K09" in want:
                tot = sum((i.cout_estime_kdt or Decimal(0)) for i in items)
                out.append(_kpi("K09", str(tot), [{"id": i.id, "cout_kdt": str(i.cout_estime_kdt)} for i in items],
                                [f"{len(items)} ligne(s), total {tot} kDT"], "plan prévisionnel importé (données internes)",
                                [f"{sum(1 for i in items if i.anomalies)} ligne(s) avec anomalies de saisie."] if items else []))
            if "K10" in want:
                m0 = f"{as_of.year}-{as_of.month:02d}"
                nxt = date(as_of.year + (as_of.month == 12), as_of.month % 12 + 1, 1)
                m1 = f"{nxt.year}-{nxt.month:02d}"
                sel = [i for i in items if ((i.jalons or {}).get("annonce") or {}).get("mois") in (m0, m1)]
                out.append(_kpi("K10", len(sel), [{"id": i.id, "objet": i.objet[:80], "publication": i.jalons["annonce"]["mois"]} for i in sel],
                                [f"mois retenus : {m0}, {m1}"], "plan prévisionnel importé (données internes)"))
    return {"date_calcul": as_of, "indicateurs": out, "statut_definitions": "définitions proposées, à valider par la DG",
            "avertissements": ["Valeurs = faits calculés sur la base ; définitions = proposition (étiquette recommandation).",
                               "Chaque indicateur liste les éléments qui le composent (traçabilité)."]}


class PendIn(BaseModel):
    pass


class PendOut(BaseModel):
    elements: list[dict[str, Any]]
    a_traiter_par_moi: int
    pour_information: int
    avertissements: list[str]


def _pending(ctx: CallContext, inp: PendIn) -> dict:
    items = pending(ctx)
    return {"elements": items, "a_traiter_par_moi": sum(x["pour"] == "action" for x in items),
            "pour_information": sum(x["pour"] == "information" for x in items),
            "avertissements": ["L'agent liste les décisions attendues ; il ne décide ni ne valide à la place des personnes habilitées."]}


def register(reg: ToolRegistry) -> None:
    reg.register(ToolSpec("compute_kpi", "Indicateurs de pilotage définis et traçables (marchés par phase, échéances, "
                          "retards, pénalités, délais de mandatement, décisions attendues, plan prévisionnel)",
                          KpiIn, KpiOut, Niveau.N1, DG, ROLES, compute_kpis))
    reg.register(ToolSpec("list_pending_decisions", "Décisions et validations attendues (à traiter / pour information)",
                          PendIn, PendOut, Niveau.N1, DG, ROLES, _pending))
