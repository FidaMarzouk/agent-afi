"""Analyse des offres : tableau comparatif, contrôles arithmétiques, offres potentiellement anormalement basses,
suivi des plis et des éclaircissements (cahier des charges § VIII, décret 2014-1039 art. 61 à 66).

L'agent ASSISTE la commission : il recalcule, compare et signale. Il n'évalue pas souverainement, n'élimine aucune
offre, ne propose aucune attribution et ne négocie pas (art. 66). Aucun seuil n'est inventé : le seuil d'offre
anormalement basse vient du cahier des charges du marché, sinon il reste « a_confirmer » (rules/offres.yaml).
"""

from datetime import date, datetime
from decimal import ROUND_HALF_UP, Decimal
from statistics import median
from typing import Any

from pydantic import BaseModel, Field
from sqlalchemy import select

from core.models import MarketEvent
from core.schemas import A_CONFIRMER, Etiquette, Source
from security.guard import CallContext, Niveau, ToolRefused, ToolRegistry, ToolSpec
from security.permissions import ROLES
from tools.markets.service import MarketNotFound, get_market
from tools.rules.engine import RuleOut
from tools.rules.tools import repo

PASSATION = ("passation", "orchestrateur")
D3 = Decimal("0.001")
MENTION = "Projet à valider : contrôles préparés pour la commission d'évaluation, qui reste seule responsable de " \
          "l'analyse, des appréciations, du classement et de la proposition (cahier des charges § VIII)."


def _rules() -> dict[str, Any]:
    return repo().get("OFFRES")


def _src(article: str) -> Source:
    r = _rules()
    return Source(texte=r["texte_reference"], article=article, version=r["version_reference"], lien=r["lien_reference"])


def _dec(v: Any) -> Decimal | None:
    if v in (None, "", A_CONFIRMER):
        return None
    if isinstance(v, (int, float, Decimal)):
        return Decimal(str(v))
    from tools.documents.conversation import parse_nombre
    return parse_nombre(str(v))


def _q(v: Decimal) -> Decimal:
    return v.quantize(D3, rounding=ROUND_HALF_UP)


def _pct(a: Decimal, b: Decimal) -> Decimal:
    return ((a - b) / b * 100).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)


def _jour(v: Any) -> date | None:
    if v in (None, ""):
        return None
    if isinstance(v, datetime):
        return v.date()
    if isinstance(v, date):
        return v
    try:
        return datetime.fromisoformat(str(v)).date()
    except ValueError:
        return None


def _market(ctx: CallContext, mid: str):
    try:
        return get_market(ctx.session, ctx.principal, mid)
    except MarketNotFound as exc:
        raise ToolRefused(str(exc)) from exc


# ====================================================================== compare_offers (N1)
class Ligne(BaseModel):
    designation: str = ""
    quantite: Decimal | None = None
    prix_unitaire: Decimal | None = None
    montant_lu: Decimal | None = Field(None, description="montant de la ligne tel qu'écrit dans l'offre")


class OffreIn(BaseModel):
    soumissionnaire: str = Field(min_length=1, max_length=200)
    montant_lu: Decimal | None = Field(None, description="montant total tel qu'écrit dans l'offre (TTC)")
    rabais_pct: Decimal | None = Field(None, ge=0, le=100)
    lignes: list[Ligne] = Field(default_factory=list, max_length=500)
    date_depot: str | None = Field(None, description="date (et heure) de dépôt, AAAA-MM-JJ")
    pieces_fournies: list[str] | None = Field(None, description="pièces présentes ; vide = non renseigné")


class CompareIn(BaseModel):
    marche_id: str | None = None
    offres: list[OffreIn] = Field(default_factory=list, max_length=100,
                                  description="vide = offres enregistrées pour le marché, ou fichier_id")
    fichier_id: int | None = Field(None, description="tableau des offres importé dans la discussion")
    estimation_ttc: Decimal | None = Field(None, description="vide = estimation du marché")
    seuil_ecart_pct: Decimal | None = Field(None, gt=0, lt=100,
                                            description="seuil d'offre basse PUBLIÉ dans le cahier des charges")


_ALIAS = {"soumissionnaire": ("soumissionnaire", "candidat", "entreprise", "bureau", "fournisseur", "titulaire"),
          "designation": ("designation", "désignation", "article", "prestation", "libelle", "libellé", "poste"),
          "quantite": ("quantite", "quantité", "qte", "qté", "qty"),
          "prix_unitaire": ("prix_unitaire", "prix unitaire", "pu", "p.u", "prix"),
          "montant": ("montant", "total", "montant_lu", "offre", "montant ttc", "prix total"),
          "rabais": ("rabais", "remise", "rabais_pct"),
          "date_depot": ("date_depot", "date de dépôt", "depot", "dépôt", "date")}


def _offres_du_fichier(ctx: CallContext, fichier_id: int) -> list[OffreIn]:
    from tools.documents.conversation import _fichier

    f = _fichier(ctx, fichier_id)
    if not f.tableaux:
        raise ToolRefused("Ce fichier ne contient aucun tableau d'offres.")
    t = f.tableaux[0]
    head = [str(h).strip().lower() for h in t["entetes"]]

    def col(k: str) -> int | None:
        return next((i for i, h in enumerate(head) if h in _ALIAS[k]), None)

    c = {k: col(k) for k in _ALIAS}
    if c["soumissionnaire"] is None:
        raise ToolRefused(f"Colonne du soumissionnaire introuvable (colonnes : {', '.join(t['entetes'])}).")
    par: dict[str, OffreIn] = {}

    def v(r: list, k: str) -> Any:
        i = c[k]
        return r[i] if i is not None and i < len(r) else None

    for r in t["lignes"]:
        nom = str(v(r, "soumissionnaire") or "").strip()
        if not nom:
            continue
        o = par.setdefault(nom, OffreIn(soumissionnaire=nom))
        if c["quantite"] is not None and c["prix_unitaire"] is not None:
            o.lignes.append(Ligne(designation=str(v(r, "designation") or ""), quantite=_dec(v(r, "quantite")),
                                  prix_unitaire=_dec(v(r, "prix_unitaire")), montant_lu=_dec(v(r, "montant"))))
        elif (m := _dec(v(r, "montant"))) is not None:
            o.montant_lu = (o.montant_lu or Decimal(0)) + m
        if (rb := _dec(v(r, "rabais"))) is not None:
            o.rabais_pct = rb
        if v(r, "date_depot"):
            o.date_depot = str(v(r, "date_depot"))
    return list(par.values())


def _analyse(o: OffreIn, tol: Decimal, limite: date | None, exigees: list[str]) -> dict[str, Any]:
    erreurs, calculs = [], []
    brut = None
    if o.lignes:
        brut = Decimal(0)
        for i, li in enumerate(o.lignes, 1):
            if li.quantite is None or li.prix_unitaire is None:
                erreurs.append(f"ligne {i} « {li.designation} » : quantité ou prix unitaire manquant ({A_CONFIRMER})")
                brut += li.montant_lu or Decimal(0)
                continue
            m = _q(li.quantite * li.prix_unitaire)
            brut += m
            if li.montant_lu is not None and abs(m - li.montant_lu) > tol:
                erreurs.append(f"ligne {i} « {li.designation} » : {li.quantite} × {li.prix_unitaire} = {m} DT, "
                               f"écrit {li.montant_lu} DT (écart {_q(li.montant_lu - m)} DT)")
        calculs.append(f"{o.soumissionnaire} : somme recalculée des lignes = {_q(brut)} DT")
    elif o.montant_lu is not None:
        brut = o.montant_lu
    net = None
    if brut is not None:
        net = _q(brut * (1 - (o.rabais_pct or 0) / Decimal(100)))
        if o.rabais_pct:
            calculs.append(f"{o.soumissionnaire} : rabais {o.rabais_pct} % → {_q(brut)} × (1 − {o.rabais_pct}/100) = {net} DT")
        if o.lignes and o.montant_lu is not None and abs(net - o.montant_lu) > tol:
            erreurs.append(f"total : recalculé {net} DT, écrit {o.montant_lu} DT (écart {_q(o.montant_lu - net)} DT)")
    depot = _jour(o.date_depot)
    hors_delai = bool(limite and depot and depot > limite)
    manquantes = [p for p in exigees if o.pieces_fournies is not None
                  and p.lower() not in {x.lower() for x in o.pieces_fournies}]
    return {"soumissionnaire": o.soumissionnaire, "montant_lu": str(o.montant_lu) if o.montant_lu is not None else None,
            "montant_recalcule": str(net) if net is not None else A_CONFIRMER, "_net": net,
            "rabais_pct": str(o.rabais_pct) if o.rabais_pct else None, "erreurs_calcul": erreurs,
            "date_depot": depot.isoformat() if depot else None, "hors_delai": hors_delai,
            "pieces_manquantes": manquantes,
            "pieces_non_renseignees": bool(exigees) and o.pieces_fournies is None, "_calculs": calculs}


def _compare(ctx: CallContext, inp: CompareIn) -> RuleOut:
    r = _rules()
    art = r["articles"]
    tol = Decimal(str(r["tolerance_arithmetique"]))
    contrat: dict[str, Any] = {}
    limite = None
    estimation = inp.estimation_ttc
    m = None
    if inp.marche_id:
        m = _market(ctx, inp.marche_id)
        contrat = m.contrat or {}
        limite = m.date_limite_offres
        estimation = estimation or m.montant_estime_ttc
    if inp.offres:
        offres = inp.offres
    elif inp.fichier_id is not None:
        offres = _offres_du_fichier(ctx, inp.fichier_id)
    else:
        offres = [OffreIn.model_validate(x) for x in contrat.get("offres_recues", [])]
    if not offres:
        raise ToolRefused("Aucune offre à comparer : fournir les offres, un fichier importé ou un marché avec offres "
                          "enregistrées.")

    out = RuleOut(resultat="", etiquette=Etiquette.interne, sources=[_src(art["evaluation"])])
    metho = contrat.get("methodologie_publiee") or {}
    exigees = list(metho.get("pieces_exigees") or [])

    # Seuil d'offre anormalement basse : publié dans le cahier des charges, jamais créé après la date limite (§ VIII).
    seuil, seuil_src = None, None
    pub = metho.get("seuil_offre_basse") or {}
    if _dec(pub.get("ecart_estimation_pct")) is not None:
        seuil, seuil_src = _dec(pub["ecart_estimation_pct"]), pub.get("source", A_CONFIRMER)
    if inp.seuil_ecart_pct is not None:
        if limite and date.today() > limite and seuil != inp.seuil_ecart_pct:
            out.avertissements.append(f"Seuil de {inp.seuil_ecart_pct} % ignoré : un seuil non publié dans le cahier "
                                      "des charges ne peut pas être créé après la date limite de réception des offres.")
        elif seuil is None:
            seuil, seuil_src = inp.seuil_ecart_pct, "fourni par l'utilisateur (à rattacher au cahier des charges)"

    lignes = [_analyse(o, tol, limite, exigees) for o in offres]
    for x in lignes:
        out.calculs += x.pop("_calculs")
    retenues = [x for x in lignes if not x["hors_delai"] and x["_net"] is not None]
    med = median([x["_net"] for x in retenues]) if retenues else None
    for x in lignes:
        n = x["_net"]
        x["ecart_estimation_pct"] = str(_pct(n, Decimal(str(estimation)))) if n is not None and estimation else A_CONFIRMER
        x["ecart_mediane_pct"] = str(_pct(n, med)) if n is not None and med else A_CONFIRMER
        x["signalements"] = []
        if x["erreurs_calcul"]:
            x["signalements"].append(f"erreurs de calcul ou matérielles : correction proposée à la commission (art. {art['evaluation']})")
        if x["hors_delai"]:
            x["signalements"].append(f"parvenue après la date limite ({limite}) : à constater par la commission "
                                     f"d'ouverture (art. {art['offres_hors_delai']})")
        if x["pieces_manquantes"]:
            x["signalements"].append("pièces manquantes : " + ", ".join(x["pieces_manquantes"]))
        if seuil is not None and n is not None and estimation and _pct(n, Decimal(str(estimation))) <= -seuil:
            x["signalements"].append(f"potentiellement anormalement basse (écart {x['ecart_estimation_pct']} % ≤ −{seuil} %) : "
                                     f"demande écrite de précisions à envisager par l'acheteur public (art. {art['anormalement_basse']}) ; "
                                     "aucune élimination par l'agent")
    ordre = sorted(retenues, key=lambda x: x["_net"])
    for i, x in enumerate(ordre, 1):
        x["ordre_financier"] = i
    for x in lignes:
        x.pop("_net")
        x.setdefault("ordre_financier", None)

    if estimation:
        out.calculs.append(f"Écart à l'estimation = (montant recalculé − {_q(Decimal(str(estimation)))}) / estimation × 100")
    if any(x["hors_delai"] for x in lignes):
        out.sources.append(_src(art["offres_hors_delai"]))
    if seuil is None:
        out.informations_manquantes.append("Seuil d'offre anormalement basse : le décret n'en fixe aucun (art. 65) ; "
                                           f"seuil du cahier des charges {A_CONFIRMER}. Écarts affichés, aucun signalement.")
    else:
        out.sources.append(_src(art["anormalement_basse"]))
        out.calculs.append(f"Seuil de signalement : écart ≤ −{seuil} % de l'estimation (source : {seuil_src})")
    if not estimation:
        out.informations_manquantes.append(f"Estimation du marché : {A_CONFIRMER}")
    if exigees and any(x["pieces_non_renseignees"] for x in lignes):
        out.informations_manquantes.append("Pièces fournies non renseignées pour certaines offres.")
    crit = metho.get("criteres") or []
    if any(c.get("ponderation") for c in crit) and len(crit) > 1:
        out.avertissements.append("Méthodologie publiée avec pondération qualité / coût (art. 63) : l'ordre des montants "
                                  "n'est PAS le classement ; la note technique relève de la commission.")
        out.sources.append(_src(art["methodologie"]))
    out.avertissements.append(f"L'acheteur public n'est pas habilité à négocier les prix (art. {art['negociation']}).")
    out.avertissements.append(MENTION)
    n_err = sum(1 for x in lignes if x["erreurs_calcul"])
    n_bas = sum(1 for x in lignes if any("anormalement" in s for s in x["signalements"]))
    n_tard = sum(1 for x in lignes if x["hors_delai"])
    moins = ordre[0] if ordre else None
    out.resultat = (f"{len(lignes)} offre(s) comparée(s) : {n_err} avec erreur(s) de calcul, {n_bas} potentiellement "
                    f"anormalement basse(s), {n_tard} hors délai."
                    + (f" Montant corrigé le plus bas : {moins['soumissionnaire']} ({moins['montant_recalcule']} DT)." if moins else ""))
    out.donnees = {"marche_id": inp.marche_id, "estimation_ttc": str(estimation) if estimation else A_CONFIRMER,
                   "seuil_ecart_pct": str(seuil) if seuil is not None else A_CONFIRMER, "offres": lignes,
                   "ordre_financier": [x["soumissionnaire"] for x in ordre],
                   "note": "ordre croissant des montants corrigés proposés (art. 63, 1re étape), arrêté par la commission"}
    return out


# ====================================================================== track_offers (N1)
class TrackIn(BaseModel):
    marche_id: str


def _track(ctx: CallContext, inp: TrackIn) -> RuleOut:
    r = _rules()
    m = _market(ctx, inp.marche_id)
    contrat = m.contrat or {}
    limite = m.date_limite_offres
    types = set(r["evenements_suivi"])
    evs = ctx.session.scalars(select(MarketEvent).where(MarketEvent.market_id == m.id, MarketEvent.type.in_(types))
                              .order_by(MarketEvent.date_evenement)).all()
    plis = [{"soumissionnaire": o.get("soumissionnaire"), "date_depot": str(o.get("date_depot") or A_CONFIRMER),
             "source": "marché (FICTIF)" if m.fictif else "marché"} for o in contrat.get("offres_recues", [])]
    plis += [{"soumissionnaire": e.details.get("soumissionnaire", A_CONFIRMER), "date_depot": e.date_evenement.isoformat(),
              "source": f"événement {e.id} (pièce : {e.piece})"} for e in evs if e.type == "pli_recu"]
    for p in plis:
        d = _jour(p["date_depot"])
        p["dans_les_delais"] = (d <= limite) if d and limite else A_CONFIRMER
    demandes = [dict(x, source="marché (FICTIF)" if m.fictif else "marché") for x in contrat.get("eclaircissements", [])]
    reponses = {}
    for e in evs:
        if e.type in ("demande_eclaircissement", "demande_precisions_offre"):
            demandes.append({"id": e.details.get("ref") or f"E{e.id}", "type": e.type, "date_demande": e.date_evenement.isoformat(),
                             "candidat": e.details.get("soumissionnaire") or e.details.get("candidat"),
                             "objet": e.details.get("objet", ""), "date_reponse": None, "source": f"événement {e.id}"})
        elif e.type in ("reponse_eclaircissement", "reponse_precisions_offre") and e.details.get("ref"):
            reponses[e.details["ref"]] = e.date_evenement.isoformat()
    today = date.today()
    for d in demandes:
        d["date_reponse"] = d.get("date_reponse") or reponses.get(d.get("id"))
        d["statut"] = "repondue" if d["date_reponse"] else "en_attente"
        if not d["date_reponse"] and (dd := _jour(d.get("date_demande"))):
            d["jours_attente"] = (today - dd).days
    out = RuleOut(resultat="", etiquette=Etiquette.interne,
                  sources=[_src(r["articles"]["pv_ouverture"]), _src(r["articles"]["evaluation"])])
    tard = [p for p in plis if p["dans_les_delais"] is False]
    attente = [d for d in demandes if d["statut"] == "en_attente"]
    if tard:
        out.sources.append(_src(r["articles"]["offres_hors_delai"]))
        out.avertissements.append(f"{len(tard)} pli(s) parvenu(s) après la date limite du {limite} : à constater par la "
                                  "commission d'ouverture (art. 62).")
    for d in attente:
        out.avertissements.append(f"Demande {d.get('id')} ({d.get('candidat') or 'candidats'}) sans réponse depuis "
                                  f"{d.get('jours_attente', A_CONFIRMER)} jour(s) : « {d.get('objet', '')} ».")
    if not limite:
        out.informations_manquantes.append(f"Date limite de réception des offres : {A_CONFIRMER}")
    out.resultat = (f"{len(plis)} pli(s) reçu(s) (dont {len(tard)} hors délai) ; {len(demandes)} demande(s) "
                    f"d'éclaircissement ou de précisions, {len(attente)} en attente de réponse.")
    out.donnees = {"marche_id": m.id, "date_limite_offres": limite.isoformat() if limite else A_CONFIRMER,
                   "plis": plis, "demandes": demandes,
                   "enregistrer": "log_event (N2, pièce obligatoire), types : " + ", ".join(r["evenements_suivi"])}
    out.calculs.append(f"Pli dans les délais si date de dépôt ≤ {limite or A_CONFIRMER}")
    return out


def register(reg: ToolRegistry) -> None:
    reg.register(ToolSpec("compare_offers", "Tableau comparatif des offres pour la commission : contrôles arithmétiques, "
                          "écarts à l'estimation, offres potentiellement anormalement basses, pièces manquantes, plis hors "
                          "délai (art. 61 à 66) ; ne juge ni n'élimine", CompareIn, RuleOut, Niveau.N1, PASSATION, ROLES,
                          _compare))
    reg.register(ToolSpec("track_offers", "Suivi des plis reçus et des demandes d'éclaircissement ou de précisions "
                          "(réponses attendues, plis hors délai)", TrackIn, RuleOut, Niveau.N1,
                          PASSATION + ("direction",), ROLES, _track))
