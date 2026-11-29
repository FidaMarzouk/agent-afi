"""Exécution des marchés : pénalités, décomptes et paiements (suivi), avenants, garanties.

Le code calcule et contrôle ; l'humain décide. Aucun outil ne paie, n'ordonnance, ne restitue une garantie ni ne
décide de poursuivre ou de résilier. Toute formule vient du MARCHÉ (aucune formule par défaut) ; toute règle vient du
texte publié (rules/execution.yaml, rules/penalites_afi.yaml).
"""

from calendar import monthrange
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal
from typing import Any, Literal

from pydantic import BaseModel, Field
from sqlalchemy import select

from core.models import PaymentEvent
from core.schemas import A_CONFIRMER, Etiquette, Source
from security.guard import CallContext, Niveau, ToolRefused, ToolRegistry, ToolSpec
from security.permissions import ROLES
from tools.markets.service import MarketNotFound, get_market
from tools.rules.engine import RuleOut, identify_commission
from tools.rules.tools import repo

EXE = ("execution", "orchestrateur", "direction")
ECRITURE = ("execution", "orchestrateur")
ROLES_ECRITURE = ("service_marches", "direction_technique", "direction_financiere", "acheteur_public")
D3 = Decimal("0.001")


def _m(ctx: CallContext, mid: str):
    try:
        return get_market(ctx.session, ctx.principal, mid)
    except MarketNotFound as exc:
        raise ToolRefused(str(exc)) from exc


def _rules():
    return repo().get("EXECUTION")


def _src(article: str) -> Source:
    r = _rules()
    return Source(texte=r["texte_reference"], article=article, version=r["version_reference"], lien=r["lien_reference"])


def _dec(v: Any) -> Decimal | None:
    try:
        return Decimal(str(v)) if v not in (None, "") else None
    except Exception:
        return None


def _q(v: Decimal) -> Decimal:
    return v.quantize(D3, rounding=ROUND_HALF_UP)


def add_months(d: date, n: int) -> date:
    y, m = divmod(d.month - 1 + n, 12)
    y, m = d.year + y, m + 1
    return date(y, m, min(d.day, monthrange(y, m)[1]))


# ====================================================================== pénalités
class PenIn(BaseModel):
    marche_id: str
    date_achevement: date | None = Field(None, description="Date d'achèvement réelle (réception) ; vide = travaux en cours")
    date_calcul: date | None = None
    montant_final_ht: str | None = Field(None, description="Montant final HT (avenants inclus) pour le plafond ; défaut : assiette")


def _penalites(ctx: CallContext, inp: PenIn) -> RuleOut:
    from tools.deadlines.tools import ComputeIn, compute_for_market

    m = _m(ctx, inp.marche_id)
    c = m.contrat or {}
    pen = c.get("penalites") or {}
    src_contrat = Source(texte=pen.get("source", "Cahier des charges du marché"), article="pénalités")
    src_afi = Source(texte="Clause type AFI « غرامات التأخير »", article="pénalités de retard", version="2026-11", lien="interne")
    manque, warns, calculs = [], [], []
    taux, plafond_pct = _dec(pen.get("taux_par_jour")), _dec(pen.get("plafond_pct"))
    assiette_cle = pen.get("assiette")
    assiette = _dec(c.get(assiette_cle)) if assiette_cle else None
    if taux is None:
        manque.append("taux de pénalité par jour fixé au marché (aucune formule par défaut)")
    if assiette is None:
        manque.append("assiette des pénalités (montant du marché indiqué par la clause)")
    if plafond_pct is None:
        manque.append("plafond des pénalités fixé au marché")
    if pen.get("unite_retard") != "jours_calendaires":
        manque.append("unité de décompte du retard (jours calendaires / ouvrables) fixée au marché")
    afi = repo().get("PENALITES-AFI").data
    if assiette_cle and "ht" not in assiette_cle.lower():
        warns.append("La clause type AFI calcule les pénalités sur le montant HORS TVA : l'assiette du marché diffère.")
    as_of = inp.date_calcul or date.today()
    d07 = compute_for_market(ctx, ComputeIn(code="D07", marche_id=m.id, date_calcul=as_of, enregistrer=False))
    if d07.echeance is None:
        manque.append("échéance contractuelle d'exécution (D07) : " + "; ".join(d07.informations_manquantes[:2]))
    if manque:
        return RuleOut(resultat=A_CONFIRMER, etiquette=Etiquette.contractuelle, sources=[src_contrat, src_afi],
                       informations_manquantes=manque, avertissements=warns)
    calculs += [f"Échéance contractuelle (D07, prorogations et suspensions validées incluses) : {d07.echeance.isoformat()}"]
    fin = inp.date_achevement or as_of
    jours = max(0, (fin - d07.echeance).days)
    calculs.append(f"Fin retenue : {fin.isoformat()} ({'achèvement' if inp.date_achevement else 'date de calcul, travaux non achevés'})"
                   f" → retard = {jours} jour(s) calendaire(s)")
    brut = _q(assiette * taux * jours)
    calculs.append(f"Pénalités brutes = {assiette} × {taux} × {jours} = {brut} DT")
    base_plafond = _dec(inp.montant_final_ht) or assiette
    plafond = _q(base_plafond * plafond_pct / 100)
    calculs.append(f"Plafond = {plafond_pct} % × {base_plafond} = {plafond} DT")
    du = min(brut, plafond)
    calculs.append(f"Montant des pénalités = min({brut} ; {plafond}) = {du} DT" + (" (plafond atteint)" if brut > plafond else ""))
    statut = "calcul_provisoire" if not pen.get("valide_par") else "calcule"
    if statut == "calcul_provisoire":
        warns.append("Formule du marché non encore validée par une personne habilitée : calcul provisoire.")
    warns.append("Exonérations et dispositions dérogatoires (ex. décret-loi n° 2020-20) à vérifier ; l'application des "
                 "pénalités est décidée par l'acheteur public.")
    if not inp.date_achevement:
        warns.append("Travaux non achevés : le retard continue de courir.")
    return RuleOut(resultat=statut, etiquette=Etiquette.contractuelle, sources=[src_contrat, src_afi], calculs=calculs,
                   donnees={"echeance_contractuelle": d07.echeance.isoformat(), "jours_retard": jours, "brut": str(brut),
                            "plafond": str(plafond), "penalites": str(du), "plafond_atteint": brut > plafond,
                            "regle_afi_plafond_pct": afi["plafond"]["pourcentage"]},
                   avertissements=warns)


# ====================================================================== décomptes et paiements
ETAPES = ("terme_ou_demande", "livraison", "constatation", "motifs_notifies", "regularisation", "mandatement",
          "ordre_paiement_recu", "paiement")


class PayIn(BaseModel):
    marche_id: str
    decompte: str = Field(min_length=1, max_length=60)
    etape: Literal[ETAPES]  # type: ignore[valid-type]
    date_etape: date
    montant: str | None = None
    piece: str = Field(min_length=3)


class PayOut(BaseModel):
    evenement_id: int
    message: str


def _pay_preview(ctx: CallContext, inp: PayIn) -> dict:
    _m(ctx, inp.marche_id)
    if inp.date_etape > date.today():
        raise ToolRefused("La date de l'étape ne peut pas être dans le futur.")
    return {**inp.model_dump(mode="json"), "note": "Enregistrement d'une étape constatée (suivi) : l'agent ne paie pas."}


def _pay(ctx: CallContext, inp: PayIn) -> dict:
    _pay_preview(ctx, inp)
    e = PaymentEvent(market_id=inp.marche_id, decompte=inp.decompte, etape=inp.etape, date_etape=inp.date_etape,
                     montant=_dec(inp.montant), piece=inp.piece, saisi_par=ctx.principal.user_id)
    ctx.session.add(e)
    ctx.session.flush()
    return {"evenement_id": e.id, "message": f"Étape « {inp.etape} » du décompte {inp.decompte} enregistrée."}


class EtatIn(BaseModel):
    marche_id: str
    date_calcul: date | None = None
    hypothese_unite: Literal["jours_calendaires"] | None = Field(
        None, description="Hypothèse de démonstration, non juridique (l'unité n'est pas écrite dans le texte)")
    batiment_civil_mod: bool = Field(False, description="Bâtiment civil réalisé par un maître d'ouvrage délégué (45 j)")
    taux_tmm_pct: str | None = Field(None, description="TMM publié par la BCT (en %), avec sa date ; pour les intérêts")
    base_jours: Literal[360, 365] | None = Field(None, description="Base de calcul des intérêts (non écrite : hypothèse)")


class EtatOut(BaseModel):
    marche_id: str
    statut: str
    decomptes: list[dict[str, Any]]
    sources: list[Source]
    informations_manquantes: list[str]
    avertissements: list[str]


def _etat(ctx: CallContext, inp: EtatIn) -> dict:
    m = _m(ctx, inp.marche_id)
    as_of = inp.date_calcul or date.today()
    travaux = m.nature == "travaux"
    rows = list(ctx.session.scalars(select(PaymentEvent).where(PaymentEvent.market_id == m.id, PaymentEvent.date_etape <= as_of)
                                    .order_by(PaymentEvent.date_etape, PaymentEvent.id)))
    by: dict[str, dict[str, PaymentEvent]] = {}
    for e in rows:
        by.setdefault(e.decompte, {})[e.etape] = e
    delai_mandat = 45 if inp.batiment_civil_mod else 30
    controles = [  # (étape de départ, étape attendue, délai max, article, intitulé)
        ("terme_ou_demande" if travaux else "livraison", "constatation", 8 if travaux else 15, "101", "constatation"),
        ("constatation", "motifs_notifies", 15, "102", "notification des motifs (si refus)"),
        ("regularisation" , "mandatement", delai_mandat, "103", "mandatement après régularisation"),
        ("constatation", "mandatement", delai_mandat, "103", "mandatement"),
        ("ordre_paiement_recu", "paiement", 15, "103", "paiement"),
    ]
    out, manque, warns = [], [], []
    unite_ok = inp.hypothese_unite == "jours_calendaires"
    if not unite_ok:
        manque.append("unité des délais de paiement (calendaires / ouvrables) non écrite dans le texte : fournir une hypothèse")
    for ref, steps in sorted(by.items()):
        lignes = []
        for dep, att, maxi, art, lib in controles:
            if dep not in steps or (att == "motifs_notifies" and att not in steps):
                continue
            if dep == "constatation" and att == "mandatement" and "regularisation" in steps:
                continue  # le délai repart de la régularisation
            d0 = steps[dep].date_etape
            fin = steps[att].date_etape if att in steps else as_of
            ecoules = (fin - d0).days
            l = {"controle": lib, "article": art, "depart": d0.isoformat(), "fin": fin.isoformat(),
                 "termine": att in steps, "jours_ecoules": ecoules, "delai_max": maxi}
            if unite_ok:
                retard = max(0, ecoules - maxi)
                l["retard_jours"] = retard
                l["etat"] = ("dans le délai" if retard == 0 else "en retard") + ("" if att in steps else " (en cours)")
                montant = steps.get("constatation").montant if "constatation" in steps else None
                if retard and inp.taux_tmm_pct and inp.base_jours and montant is not None and art in ("101", "102", "103") \
                        and lib != "paiement":
                    interets = _q(montant * _dec(inp.taux_tmm_pct) / 100 * retard / inp.base_jours)
                    l["interets_moratoires"] = {"montant": str(interets), "calcul":
                        f"{montant} × {inp.taux_tmm_pct} % × {retard} / {inp.base_jours}"}
            else:
                l["etat"] = A_CONFIRMER
            lignes.append(l)
        out.append({"decompte": ref, "etapes": {k: v.date_etape.isoformat() for k, v in steps.items()},
                    "montant_constate": str(steps["constatation"].montant) if "constatation" in steps and steps["constatation"].montant is not None else None,
                    "controles": lignes})
    if unite_ok:
        warns.append("Délais comptés en jours calendaires : hypothèse de démonstration, non juridique.")
    if any(any("interets_moratoires" in l for l in d["controles"]) for d in out):
        warns.append("Intérêts moratoires indicatifs : taux TMM et base de calcul fournis par l'utilisateur ; ils sont dus de plein droit, leur liquidation relève du comptable.")
    elif not (inp.taux_tmm_pct and inp.base_jours):
        manque.append("pour les intérêts moratoires : TMM publié par la BCT et base de calcul (360 / 365 jours)")
    warns.append("Suivi seulement : l'agent ne constate, ne mandate ni ne paie.")
    return {"marche_id": m.id, "statut": "suivi" if unite_ok else A_CONFIRMER, "decomptes": out,
            "sources": [_src("101"), _src("102"), _src("103")], "informations_manquantes": manque, "avertissements": warns}


# ====================================================================== avenants
class AvIn(BaseModel):
    marche_id: str
    variation_montant: str | None = Field(None, description="Cumul des augmentations (+) ou diminutions (-) en DT")
    changement_nature: bool = False
    modification_delai: bool = False
    modification_clauses: bool = False
    limite_cahier_pct: str | None = Field(None, description="Limite de variation fixée par le cahier des charges, si elle existe")


def _avenant(ctx: CallContext, inp: AvIn) -> RuleOut:
    m = _m(ctx, inp.marche_id)
    r = _rules()["avenants"]
    c = m.contrat or {}
    initial = _dec(c.get("montant_marche_ttc")) or _dec(m.montant_estime_ttc)
    limite = _dec(inp.limite_cahier_pct) or _dec(c.get("limite_variation_pct")) or Decimal(r["limite_variation_masse_defaut_pct"])
    src_lim = "cahier des charges" if (inp.limite_cahier_pct or c.get("limite_variation_pct")) else "défaut de l'art. 84 (20 %)"
    calculs, manque, warns, sources = [], [], [], []
    exigences = []
    pct = None
    if inp.variation_montant is not None:
        var = _dec(inp.variation_montant)
        if initial is None or var is None:
            manque.append("montant initial du marché et montant de la variation")
        else:
            pct = _q(var / initial * 100)
            calculs.append(f"Variation = {var} / {initial} = {pct} % (limite : {limite} %, {src_lim})")
            sources.append(_src("84"))
            if abs(pct) > limite:
                exigences.append("projet d'avenant soumis à l'AVIS PRÉALABLE de la commission de contrôle compétente (art. 85)")
                sources.append(_src("85"))
                if pct > 0:
                    warns.append(f"Augmentation au-delà de la limite : le titulaire peut demander la résiliation sans indemnité, "
                                 f"par écrit, dans les {r['delai_demande_resiliation_titulaire_jours']} jours (art. 84).")
                else:
                    warns.append("Diminution au-delà de la limite : le titulaire peut demander la résiliation ou une indemnité (art. 84).")
            else:
                calculs.append("Variation dans la limite : pas de réclamation possible du titulaire (art. 84)")
    if inp.changement_nature:
        exigences.append("changement de nature des prestations : projet d'avenant, avis préalable de la commission de contrôle (art. 85)")
        sources.append(_src("85"))
    if inp.modification_delai:
        exigences.append("modification du délai d'exécution : avenant après avis de la commission de contrôle (art. 83)")
        sources.append(_src("83"))
    if inp.modification_clauses:
        exigences.append("modification de clauses : avenant écrit signé après approbation de la commission de contrôle (art. 87)")
        sources.append(_src("87"))
    if not (inp.variation_montant or inp.changement_nature or inp.modification_delai or inp.modification_clauses):
        manque.append("nature de la modification envisagée (variation de montant, nature, délai, clauses)")
    proc = "simplifiee" if m.procedure == "simplifiee" else ("autre" if m.procedure else None)
    com = identify_commission(repo(), proc, "avenant")
    organe = com.donnees.get("denomination", A_CONFIRMER)
    if m.procedure == "simplifiee" and exigences:  # seulement si un avenant est effectivement nécessaire
        exigences.append(f"examen de l'avenant par la {organe} (art. 51)")
    warns.append("Contrôle d'aide : la décision de poursuivre, d'avenanter ou de résilier appartient à l'acheteur public.")
    resultat = A_CONFIRMER if manque and not exigences else ("avenant_requis" if exigences else "pas_d_avenant_requis")
    return RuleOut(resultat=resultat, etiquette=Etiquette.legale, sources=list({s.article: s for s in sources}.values()),
                   calculs=calculs, donnees={"variation_pct": str(pct) if pct is not None else None, "limite_pct": str(limite),
                                             "exigences": exigences, "organe_examen_simplifiee": organe if m.procedure == "simplifiee" else None},
                   informations_manquantes=manque, avertissements=warns)


# ====================================================================== garanties
class GarIn(BaseModel):
    marche_id: str
    date_reception_provisoire: date | None = None
    date_reception_definitive: date | None = None
    date_fin_garantie: date | None = None
    manquement_notifie: bool = Field(False, description="Le titulaire a été avisé par écrit d'engagements non honorés")
    date_calcul: date | None = None


def _garanties(ctx: CallContext, inp: GarIn) -> RuleOut:
    m = _m(ctx, inp.marche_id)
    g = (m.contrat or {}).get("garanties") or {}
    r = _rules()["garanties"]
    calculs, manque, warns = [], [], []
    caut = _dec(g.get("cautionnement_definitif_pct"))
    retenue = _dec(g.get("retenue_garantie_pct"))
    delai_g = g.get("delai_garantie_mois")
    if caut is None:
        manque.append("taux du cautionnement définitif fixé par le cahier des charges")
    else:
        plafond = Decimal(r["cautionnement_definitif"]["plafond_sans_delai_garantie_pct"] if not delai_g
                          else r["cautionnement_definitif"]["plafond_avec_delai_garantie_sans_retenue_pct"])
        if delai_g and retenue:
            plafond = None
        if plafond is not None:
            ok = caut <= plafond
            calculs.append(f"Cautionnement {caut} % ≤ plafond {plafond} % (art. 105) : {'conforme' if ok else 'NON CONFORME'}")
            if not ok:
                warns.append("Taux de cautionnement supérieur au plafond de l'art. 105.")
    if retenue is not None:
        calculs.append(f"Retenue {retenue} % ≤ 10 % des acomptes ; cumul {caut or 0} + {retenue} ≤ 15 % (art. 110) : "
                       f"{'conforme' if retenue <= 10 and (caut or 0) + retenue <= 15 else 'NON CONFORME'}")
    rest = r["restitution"]
    if retenue:
        regle, base = rest["avec_retenue_garantie"], inp.date_reception_provisoire or inp.date_reception_definitive
    elif delai_g:
        regle, base = rest["avec_delai_garantie_sans_retenue"], inp.date_fin_garantie or inp.date_reception_definitive
    else:
        regle, base = rest["sans_delai_garantie"], inp.date_reception_definitive or inp.date_reception_provisoire
    resultat = A_CONFIRMER
    donnees: dict[str, Any] = {"regle_restitution": regle}
    if base is None:
        manque.append(f"date de départ de la restitution : {regle['a_compter_de']}")
    else:
        echeance = add_months(base, regle["mois"])
        donnees["restituable_a_partir_du"] = echeance.isoformat()
        calculs.append(f"Restitution du cautionnement : {base.isoformat()} + {regle['mois']} mois = {echeance.isoformat()} (art. 108)")
        as_of = inp.date_calcul or date.today()
        if inp.manquement_notifie:
            resultat = "bloquee_mainlevee_requise"
            warns.append("Manquement notifié : restitution uniquement par mainlevée délivrée par l'acheteur public (art. 108).")
        else:
            resultat = "restituable" if as_of >= echeance else "pas_encore_restituable"
    warns.append("L'agent ne restitue aucune garantie : il prépare le dossier ; la mainlevée relève de l'acheteur public "
                 "et la caution doit être informée par écrit.")
    return RuleOut(resultat=resultat, etiquette=Etiquette.legale, sources=[_src("105"), _src("108"), _src("110"), _src("111")],
                   calculs=calculs, donnees=donnees, informations_manquantes=manque, avertissements=warns)


def register(reg: ToolRegistry) -> None:
    reg.register(ToolSpec("compute_penalties", "Pénalités de retard selon la formule du marché (assiette, taux, plafond), "
                          "détail pas à pas", PenIn, RuleOut, Niveau.N1, EXE, ROLES, _penalites))
    reg.register(ToolSpec("track_payments", "Enregistrer une étape d'un décompte (constatation, mandatement, paiement…) "
                          "avec sa pièce : suivi seulement", PayIn, PayOut, Niveau.N2, ECRITURE, ROLES_ECRITURE, _pay,
                          preview=_pay_preview, validator_roles=("service_marches", "direction_financiere")))
    reg.register(ToolSpec("suivi_delais_decomptes", "Délais de constatation, mandatement et paiement des décomptes (art. 101 à 103), "
                          "retards et intérêts moratoires indicatifs", EtatIn, EtatOut, Niveau.N1, EXE, ROLES, _etat))
    reg.register(ToolSpec("check_amendment", "Variation dans la masse, changement de nature, délai : avenant et avis "
                          "préalable requis (art. 83 à 87)", AvIn, RuleOut, Niveau.N1, EXE, ROLES, _avenant))
    reg.register(ToolSpec("check_guarantee", "Cautionnement et retenue de garantie : plafonds et date de restitution "
                          "(art. 105 à 111)", GarIn, RuleOut, Niveau.N1, EXE, ROLES, _garanties))
