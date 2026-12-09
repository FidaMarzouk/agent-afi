"""Réponses courtes aux questions fréquentes.

- Questions juridiques courantes (délai de publication, quorum, convocation, retenue de garantie, cautionnement,
  délais de paiement, seuils de la procédure simplifiée) : la valeur est LUE dans rules/*.yaml (données versionnées,
  article, version et lien du texte publié) ; le code ne cite jamais une valeur absente du référentiel.
- « Quels marchés sont en cours / en passation / en exécution ? » : liste lue en base (outil search_markets),
  selon les droits de l'utilisateur, 5 lignes au plus.
Même chemin pour le français, l'anglais, l'arabe et le tunisien.
"""

from __future__ import annotations

import re
from functools import lru_cache
from typing import Any

from core.schemas import A_CONFIRMER, Etiquette, Source
from tools.rules.repository import RuleRepository, RuleUnavailable

from agents.orchestrator import cadre

MAX_LISTE = 5


@lru_cache(maxsize=1)
def _repo() -> RuleRepository:
    return RuleRepository()


def _regle(rule_id: str):
    try:
        return _repo().get(rule_id)
    except RuleUnavailable:
        return None


def _source(r, article: str) -> Source:
    src = r.get("source") or {}
    return Source(texte=src.get("texte") or r.get("texte_reference") or A_CONFIRMER, article=article,
                  version=src.get("version") or r.get("version_reference") or A_CONFIRMER,
                  lien=src.get("lien") or r.get("lien_reference") or A_CONFIRMER)


def _delai(rule_id: str) -> dict[str, Any] | None:
    r = _regle("DELAIS")
    return next((d for d in (r.get("delais") or []) if d.get("id") == rule_id), None) if r else None


def _jours(d: dict, lang: str) -> str:
    """« 30 jours » ; l'unité non écrite dans le texte reste signalée (a_confirmer)."""
    unite = d.get("unite")
    mot = {"fr": "jours", "en": "days", "ar": "يوما"}[lang]
    if unite == "jours_ouvrables":
        mot = {"fr": "jours ouvrables", "en": "working days", "ar": "أيام عمل"}[lang]
    return f"{d['duree']} {mot}"


# --------------------------------------------------------------------------- questions juridiques fréquentes
_Q = {
    "publication": re.compile(
        r"(d[ée]lai|delay|period|time|minimum|combien de jours|how (many|long)|أجل|مدة|آجال|9add?ech|qadd?ech|قداش)"
        r".{0,80}(publi|advertis|نشر|إعلان)|publi\w*.{0,60}(date limite|remise des offres|r[ée]ception des offres|deadline)", re.I),
    "quorum": re.compile(r"quorum|نصاب|nisab|ni[sṣ]ab", re.I),
    "convocation": re.compile(r"convoc|convening|notice to (the )?members|استدعاء|دعوة الأعضاء", re.I),
    "restitution": re.compile(r"(restitu|lib[ée]r|mainlev|release|return|refund|إرجاع|استرجاع|رفع).{0,60}"
                              r"(retenue|caution|garantie|guarantee|bond|retention|الضمان|الحجز)|"
                              r"(retenue|caution|garantie|guarantee|bond|retention|الضمان|الحجز).{0,60}"
                              r"(restitu|lib[ée]r|mainlev|release|return|refund|إرجاع|استرجاع|رفع)", re.I),
    "retenue": re.compile(r"retenue de garantie|retention (money|of guarantee)|guarantee retention|الحجز بعنوان الضمان|حجز الضمان", re.I),
    "cautionnement": re.compile(r"cautionnement d[ée]finitif|caution d[ée]finitive|performance (bond|guarantee)|الضمان النهائي", re.I),
    "paiement": re.compile(r"(d[ée]lai|delay|time limit|how long|combien de (jours|temps)|أجل|آجال|مدة|9add?ech|qadd?ech|قداش)"
                           r".{0,80}(pai|pay|mandat|d[ée]compte|خلاص|دفع|الدفع|صرف)|"
                           r"(pai|pay|mandat|d[ée]compte|خلاص|دفع).{0,60}(d[ée]lai|delay|deadline|time limit|due|أجل|آجال)", re.I),
    "seuils": re.compile(r"seuil|threshold|fourchette|plafond de la proc|عتب|سقف|الحد", re.I),
}
_PROC = re.compile(r"simplifi|appel d.offres|open tender|tender|procedure|proc[ée]dure|إجراء|مبسط|طلب العروض", re.I)
_SIMPLIFIEE = re.compile(r"achats? sp[ée]cifique|simplifi|مبسط|الشراءات", re.I)

_TX = {
    "publication": {
        "fr": "Au moins **{d} jours** entre la publication de l'avis et la date limite de réception des offres ; **{u} jours** en cas d'urgence dûment justifiée.",
        "en": "At least **{d} days** between publication of the notice and the deadline for receiving offers; **{u} days** in a duly justified emergency.",
        "ar": "**{d} يوما** على الأقل بين نشر الإعلان والتاريخ الأقصى لقبول العروض، و**{u} يوما** في حالة التأكد المبرر.",
    },
    "quorum_58": {
        "fr": "La commission d'ouverture des offres siège valablement en présence de **la majorité de ses membres, dont le président**. Les membres sont convoqués au moins **{c}** avant la séance.",
        "en": "The bid-opening committee can sit with **a majority of its members, including the chair**. Members are convened at least **{c}** before the session.",
        "ar": "تنعقد لجنة فتح العروض بصفة صحيحة بحضور **أغلبية أعضائها من بينهم الرئيس**، ويُستدعى الأعضاء **{c}** على الأقل قبل الجلسة.",
    },
    "quorum_51": {
        "fr": "La commission d'achats spécifique (procédure simplifiée) compte **au moins {n} membres, dont le président**, et ne peut se réunir qu'en **présence de tous ses membres**.",
        "en": "The specific purchasing committee (simplified procedure) has **at least {n} members, including the chair**, and can only meet with **all its members present**.",
        "ar": "تتكون لجنة الشراءات الخاصة (الإجراءات المبسطة) من **{n} أعضاء على الأقل من بينهم الرئيس**، ولا تجتمع إلا **بحضور جميع أعضائها**.",
    },
    "convocation": {
        "fr": "Les membres de la commission d'ouverture des offres sont convoqués au moins **{c}** avant la date d'ouverture.",
        "en": "Members of the bid-opening committee are convened at least **{c}** before the opening date.",
        "ar": "يُستدعى أعضاء لجنة فتح العروض **{c}** على الأقل قبل تاريخ الفتح.",
    },
    "retenue": {
        "fr": "La retenue de garantie est plafonnée à **{a} %** du montant des acomptes, et à **{b} %** cumulée avec le cautionnement définitif.",
        "en": "The guarantee retention is capped at **{a}%** of the instalments, and at **{b}%** combined with the performance bond.",
        "ar": "لا يتجاوز الحجز بعنوان الضمان **{a}%** من مبلغ الأقساط، و**{b}%** باحتساب الضمان النهائي.",
    },
    "restitution": {
        "fr": "La retenue de garantie est restituée **{m} mois** après la {x}, si le titulaire a rempli toutes ses obligations.",
        "en": "The guarantee retention is returned **{m} months** after final acceptance or the end of the warranty period, if the contractor has met all obligations.",
        "ar": "يُرجع الحجز بعنوان الضمان بعد **{m} أشهر** من القبول النهائي أو انقضاء أجل الضمان، إذا وفى صاحب الصفقة بجميع التزاماته.",
    },
    "cautionnement": {
        "fr": "Le cautionnement définitif est de **{a} %** du montant du marché (avenants compris) ; **{b} %** lorsqu'un délai de garantie est prévu sans retenue de garantie.",
        "en": "The performance bond is **{a}%** of the contract amount (amendments included); **{b}%** when a warranty period applies without guarantee retention.",
        "ar": "يبلغ الضمان النهائي **{a}%** من مبلغ الصفقة (باحتساب الملاحق)، و**{b}%** إذا نُص على أجل ضمان دون حجز بعنوان الضمان.",
    },
    "paiement": {
        "fr": "Mandatement dans **{m}** à compter de la constatation des droits ; paiement par le comptable dans **{p}** après réception de l'ordre de paiement complet. Au-delà, des intérêts moratoires sont dus.",
        "en": "Payment order issued within **{m}** of the certification of the amount due; payment by the public accountant within **{p}** of receiving the complete payment order. Late-payment interest is due beyond that.",
        "ar": "يتم الإذن بالدفع في أجل **{m}** من معاينة الحقوق، ويتم الخلاص من المحاسب العمومي في أجل **{p}** من تسلم الإذن بالدفع كاملا. وبعد ذلك تُستحق فوائض التأخير.",
    },
    "seuils_titre": {
        "fr": "Procédure simplifiée possible (art. 50), en valeur estimée TTC :",
        "en": "Simplified procedure allowed (art. 50), estimated value incl. VAT:",
        "ar": "يمكن اعتماد الإجراءات المبسطة (الفصل 50)، بالقيمة التقديرية باحتساب الأداءات:",
    },
    "seuils_fin": {
        "fr": "Au-dessus de ces plafonds, la procédure simplifiée ne s'applique pas.",
        "en": "Above these ceilings, the simplified procedure does not apply.",
        "ar": "فوق هذه السقوف لا تنطبق الإجراءات المبسطة.",
    },
    "unite": {
        "fr": "Unité (jours calendaires ou ouvrables) non précisée par le texte : à confirmer.",
        "en": "Unit (calendar or working days) not specified by the text: to be confirmed.",
        "ar": "نوع الأيام (تقويمية أو أيام عمل) غير محدد في النص: يتعين التأكيد.",
    },
}

_CATEG = {
    "travaux": {"fr": "Travaux", "en": "Works", "ar": "الأشغال"},
    "etudes_fournitures_tic": {"fr": "Études, fournitures et services TIC", "en": "IT studies, supplies and services", "ar": "الدراسات والتزود بالمواد والخدمات في مجال الإعلامية"},
    "fournitures_services_autres": {"fr": "Fournitures et services (autres secteurs)", "en": "Supplies and services (other sectors)", "ar": "التزود بالمواد والخدمات (قطاعات أخرى)"},
    "etudes_autres": {"fr": "Études (autres secteurs)", "en": "Studies (other sectors)", "ar": "الدراسات (قطاعات أخرى)"},
}


def court(texte: str | None, n: int = 60) -> str:
    """Intitulé court, coupé à un mot entier."""
    t = (texte or "").split(" : ")[0].strip()
    return t if len(t) <= n else t[:n].rsplit(" ", 1)[0].rstrip(",;( ") + "…"


def _dt(v: Any) -> str:
    return f"{int(v):,}".replace(",", " ")


def _sujet(low: str, ctx: dict) -> str | None:
    if _Q["publication"].search(low):
        return "publication"
    if _Q["quorum"].search(low):
        return "quorum"
    if _Q["convocation"].search(low) and re.search(r"commission|committee|لجنة|membres|members", low):
        return "convocation"
    if _Q["restitution"].search(low) and not re.search(r"cautionnement|caution d|bond|الضمان النهائي", low):
        return "restitution"
    if _Q["retenue"].search(low):
        return "retenue"
    if _Q["cautionnement"].search(low):
        return "cautionnement"
    if _Q["paiement"].search(low):
        return "paiement"
    if _Q["seuils"].search(low) and _PROC.search(low) and ctx.get("montant") is None:
        return "seuils"
    return None


def regle(out, msg: str, ctx: dict, lang: str) -> bool:
    """Question juridique fréquente : réponse courte tirée du référentiel versionné. False si non reconnue."""
    low = msg.lower()
    sujet = _sujet(low, ctx)
    if not sujet:
        return False
    kl = cadre.k(lang)
    texte = None
    sources: list[Source] = []
    if sujet == "publication":
        d, r = _delai("D03"), _regle("DELAIS")
        if d and isinstance(d.get("duree"), int):
            u = (d.get("variante") or {}).get("duree", A_CONFIRMER)
            texte = _TX["publication"][kl].format(d=d["duree"], u=u)
            sources.append(_source(r, d["article"]))
    elif sujet in ("quorum", "convocation"):
        r = _regle("QUORUM")
        if r:
            regles = r.get("regles") or {}
            d04 = _delai("D04")
            c = _jours(d04, kl) if d04 and isinstance(d04.get("duree"), int) else A_CONFIRMER
            if sujet == "quorum" and _SIMPLIFIEE.search(low):
                cas = regles.get("commission_achats_specifique") or {}
                texte = _TX["quorum_51"][kl].format(n=(cas.get("quorum") or {}).get("membres_min", A_CONFIRMER))
                sources.append(_source(r, cas.get("article", "51")))
                if cas.get("ecart_cahier"):
                    out.avertissements.append(cas["ecart_cahier"])
            else:
                cas = regles.get("commission_ouverture") or {}
                texte = _TX["quorum_58" if sujet == "quorum" else "convocation"][kl].format(c=c)
                sources.append(_source(r, cas.get("article", "58")))
    elif sujet in ("retenue", "cautionnement", "restitution"):
        r = _regle("EXECUTION")
        g = (r.get("garanties") or {}) if r else {}
        if sujet == "retenue" and (x := g.get("retenue_garantie")):
            texte = _TX["retenue"][kl].format(a=x["plafond_acomptes_pct"], b=x["plafond_cumul_avec_cautionnement_pct"])
            sources.append(_source(r, x["article"]))
        elif sujet == "cautionnement" and (x := g.get("cautionnement_definitif")):
            texte = _TX["cautionnement"][kl].format(a=x["plafond_sans_delai_garantie_pct"],
                                                    b=x["plafond_avec_delai_garantie_sans_retenue_pct"])
            sources.append(_source(r, x["article"]))
        elif sujet == "restitution" and (x := g.get("restitution")) and (ret := x.get("retenue")):
            texte = _TX["restitution"][kl].format(m=ret["mois"], x=ret["a_compter_de"])
            sources.append(_source(r, x.get("article_retenue", A_CONFIRMER)))
    elif sujet == "paiement":
        d11, d12, r = _delai("D11"), _delai("D12"), _regle("DELAIS")
        if d11 and d12 and isinstance(d11.get("duree"), int) and isinstance(d12.get("duree"), int):
            texte = _TX["paiement"][kl].format(m=_jours(d11, kl), p=_jours(d12, kl))
            sources.append(_source(r, d11["article"]))
            if d11.get("unite") == A_CONFIRMER:
                out.informations_manquantes.append(_TX["unite"][kl])
            if v := d11.get("variante"):
                out.avertissements.append(f"{v['duree']} jours : {v['note']}")
    elif sujet == "seuils":
        r = _regle("SEUILS-ART50")
        if r:
            cats = r.get("categories") or []
            nature = ctx.get("nature")
            if nature:
                cats = [c for c in cats if nature in (c.get("natures") or [])] or cats
            lignes = [f"- {_CATEG.get(c['code'], {}).get(kl, c['libelle'])} : {_dt(c['min_ttc'])} – {_dt(c['max_ttc'])} DT"
                      for c in cats]
            texte = "\n".join([_TX["seuils_titre"][kl], *lignes, _TX["seuils_fin"][kl]])
            sources.append(_source(r, (r.get("source") or {}).get("article", "50")))
            out.avertissements += r.get("avertissements") or []
    if not texte:
        return False  # valeur absente du référentiel : la recherche documentaire prend le relais
    out.intention, out.agent, out.etiquette = f"regle_{sujet}", "orchestrateur", Etiquette.legale
    out.reponse = texte
    out.sources += sources
    return True


# --------------------------------------------------------------------------- listes de marchés
_LISTE = re.compile(
    r"(quels?|quelles?|liste|lister|combien|which|what|list|show|how many|ما هي|شنو|شنية|اشنوة|قداش|9add?ech|chnou|chnia|ena)"
    r".{0,40}(march[ée]s|contracts?|tenders?|صفقات|الصفقات|العقود|marchet)", re.I)
_EN_COURS = re.compile(r"en cours|actifs?|ouverts?|ongoing|in progress|active|current|جارية|الجارية|قاعدة|9a3d", re.I)
_PASSATION = re.compile(r"passation|attribu|consultation|appel d.offres en cours|award|procurement stage|tendering|إبرام|الإبرام", re.I)
_EXECUTION = re.compile(r"ex[ée]cution|chantiers?|travaux en cours|under way|being executed|تنفيذ|التنفيذ", re.I)
PHASES = {"programmation": {"fr": "programmation", "en": "planning", "ar": "البرمجة"},
          "preparation": {"fr": "préparation", "en": "preparation", "ar": "الإعداد"},
          "publication": {"fr": "publication", "en": "publication", "ar": "النشر"},
          "ouverture": {"fr": "ouverture des plis", "en": "bid opening", "ar": "فتح العروض"},
          "evaluation": {"fr": "évaluation des offres", "en": "bid evaluation", "ar": "تقييم العروض"},
          "execution": {"fr": "exécution", "en": "execution", "ar": "التنفيذ"},
          "reglement_definitif": {"fr": "règlement définitif", "en": "final settlement", "ar": "الخلاص النهائي"}}
CLOS = {"clos", "cloture", "resilie", "archive"}
_LTX = {
    "aucun": {"fr": "Aucun marché {q} parmi ceux que vous pouvez consulter.", "en": "No contract {q} among those you can view.",
              "ar": "لا توجد صفقة {q} ضمن الصفقات التي يمكنك الاطلاع عليها."},
    "titre": {"fr": "**{n} marché(s) {q}**", "en": "**{n} contract(s) {q}**", "ar": "**{n} صفقة {q}**"},
    "autres": {"fr": "… et {n} autre(s) : demandez « liste complète » ou ouvrez Marchés.",
               "en": "… and {n} more: ask for the “full list” or open Contracts.",
               "ar": "… و{n} أخرى: اطلب « القائمة الكاملة » أو افتح الصفقات."},
    "en_cours": {"fr": "en cours", "en": "in progress", "ar": "جارية"},
    "passation": {"fr": "en passation", "en": "in the procurement stage", "ar": "في مرحلة الإبرام"},
    "execution": {"fr": "en exécution", "en": "under execution", "ar": "في طور التنفيذ"},
    "reglement": {"fr": "en règlement définitif", "en": "in final settlement", "ar": "في مرحلة الخلاص النهائي"},
}


def liste_marches(engine, session, p, out, msg: str, ctx: dict, lang: str) -> bool:
    low = msg.lower()
    if ctx.get("marche_id") or not _LISTE.search(low):
        return False
    if _PASSATION.search(low):
        groupe = "passation"
    elif _EXECUTION.search(low):
        groupe = "execution"
    elif _EN_COURS.search(low):
        groupe = "en_cours"
    else:
        return False
    kl = cadre.k(lang)
    r = engine.passation.call(session, p, out, "search_markets", {})
    if r.statut != "ok":
        out.reponse = r.message
        return True
    tous = [m for m in r.donnees["marches"] if (m.get("phase") or "") not in CLOS]
    if groupe == "execution":
        choix = [m for m in tous if m["phase"] == "execution"]
    elif groupe == "passation":
        choix = [m for m in tous if m["phase"] not in ("execution", "reglement_definitif")]
    else:
        choix = tous
    q = _LTX[groupe][kl]
    out.intention, out.agent, out.etiquette = f"liste_marches_{groupe}", "passation", Etiquette.interne
    if not choix:
        out.reponse = _LTX["aucun"][kl].format(q=q)
        return True
    complet = bool(re.search(r"compl[èe]te|toute|tous|full|all|كامل|الكل", low))
    choix.sort(key=lambda m: -float(m.get("montant_estime_ttc") or 0))
    montre = choix if complet else choix[:MAX_LISTE]
    titre = _LTX["titre"][kl].format(n=len(choix), q=q)
    if groupe == "en_cours":
        compte: dict[str, int] = {}
        for m in choix:
            g = m["phase"] if m["phase"] in ("execution", "reglement_definitif") else "passation"
            compte[g] = compte.get(g, 0) + 1
        noms = {"passation": _LTX["passation"][kl], "execution": _LTX["execution"][kl],
                "reglement_definitif": _LTX["reglement"][kl]}
        titre += " : " + ", ".join(f"{compte[g]} {noms[g]}" for g in ("execution", "passation", "reglement_definitif") if g in compte)
    lignes = [titre]
    for m in montre:
        objet = court(m.get("objet"), 70)
        phase = PHASES.get(m["phase"], {}).get(kl, m["phase"])
        lignes.append(f"- **{m['id']}** · {objet} ({phase})")
    if len(choix) > len(montre):
        lignes.append(_LTX["autres"][kl].format(n=len(choix) - len(montre)))
    out.reponse = "\n".join(lignes)
    return True


# --------------------------------------------------------------------------- « Où en est le marché X ? »
_ETX = {
    "fr": {"phase": "**{id}** · {objet} : **{phase}**.", "avance": "Avancement **{a} %** pour {t} % du délai écoulé ({e}).",
           "en_avance": "en avance de {x} points", "en_retard": "en retard de {x} points", "a_jour": "dans les temps",
           "fin": "Fin prévue le {d}.", "dl": "Date limite des offres : {d}.", "dep": "⚠ {n} échéance(s) dépassée(s) : {c}.",
           "pro": "{n} échéance(s) proche(s) : {c}.", "montant": "Montant estimé : {m} DT TTC."},
    "en": {"phase": "**{id}** · {objet}: **{phase}**.", "avance": "Progress **{a}%** for {t}% of the time elapsed ({e}).",
           "en_avance": "{x} points ahead", "en_retard": "{x} points behind", "a_jour": "on schedule",
           "fin": "Planned end: {d}.", "dl": "Bid deadline: {d}.", "dep": "⚠ {n} overdue deadline(s): {c}.",
           "pro": "{n} upcoming deadline(s): {c}.", "montant": "Estimated amount: {m} DT incl. VAT."},
    "ar": {"phase": "**{id}** · {objet}: **{phase}**.", "avance": "نسبة الإنجاز **{a}%** مقابل {t}% من الأجل المنقضي ({e}).",
           "en_avance": "تقدم بـ {x} نقطة", "en_retard": "تأخر بـ {x} نقطة", "a_jour": "في الآجال",
           "fin": "تاريخ الانتهاء المتوقع: {d}.", "dl": "آخر أجل لقبول العروض: {d}.", "dep": "⚠ {n} آجال متجاوزة: {c}.",
           "pro": "{n} آجال قريبة: {c}.", "montant": "المبلغ التقديري: {m} د باحتساب الأداءات."},
}


def _n(v) -> str:
    try:
        x = float(v)
    except (TypeError, ValueError):
        return str(v)
    return (f"{x:,.1f}".rstrip("0").rstrip(".")).replace(",", " ").replace(".", ",")


def _date(v) -> str:
    s = str(v or "")
    return f"{s[8:10]}/{s[5:7]}/{s[:4]}" if re.match(r"\d{4}-\d\d-\d\d", s) else s


def etat_marche(engine, session, p, out, marche_id: str, lang: str) -> None:
    """Résumé lisible d'un marché : phase, avancement, échéances. Le tableau des champs reste sur « en détail »."""
    kl = cadre.k(lang)
    tx = _ETX[kl]
    out.intention, out.agent, out.etiquette = "consultation_marche", "passation", Etiquette.interne
    r = engine.passation.call(session, p, out, "get_market", {"marche_id": marche_id})
    if r.statut != "ok":
        out.reponse = r.message
        return
    m = r.donnees["marche"]
    objet = court(m.get("objet"), 80)
    lignes = [tx["phase"].format(id=m["id"], objet=objet, phase=PHASES.get(m.get("phase"), {}).get(kl, m.get("phase") or A_CONFIRMER))]
    if m.get("phase") == "execution":
        out.agent = "execution"
        rp = engine.execution.call(session, p, out, "list_physical_progress", {"marche_id": m["id"]})
        pts = (((rp.donnees or {}).get("evolution") or {}).get("points") or []) if rp.statut == "ok" else []
        if pts and pts[-1].get("temps_ecoule_pct") is not None:
            x = pts[-1]
            e = float(x.get("ecart_avancement_temps_pct_points") or 0)
            etat = tx["a_jour"] if abs(e) < 1 else tx["en_avance" if e > 0 else "en_retard"].format(x=_n(abs(e)))
            lignes.append(tx["avance"].format(a=_n(x["avancement_pct"]), t=_n(x["temps_ecoule_pct"]), e=etat))
            if x.get("d07_echeance") and float(x.get("temps_ecoule_pct") or 0) < 100:
                lignes.append(tx["fin"].format(d=_date(x["d07_echeance"])))
    elif m.get("date_limite_offres") and m.get("phase") in ("publication", "preparation"):
        lignes.append(tx["dl"].format(d=_date(m["date_limite_offres"])))
    ra = engine.execution.call(session, p, out, "compute_alerts", {"marche_id": m["id"]})
    alertes = ra.donnees["donnees"]["alertes"] if ra.statut == "ok" else []
    dep = [a for a in alertes if a["niveau"] == "depassement"]
    pro = [a for a in alertes if a["niveau"] in ("echeance", "imminente")]
    if dep:
        lignes.append(tx["dep"].format(n=len(dep), c="; ".join(f"{a['intitule'][:50]} ({_date(a['echeance'])})" for a in dep[:2])))
    if pro:
        lignes.append(tx["pro"].format(n=len(pro), c="; ".join(f"{a['intitule'][:50]} ({_date(a['echeance'])})" for a in pro[:2])))
    if m.get("montant_estime_ttc"):
        lignes.append(tx["montant"].format(m=f"{float(m['montant_estime_ttc']):,.0f}".replace(",", " ")))
    out.reponse = lignes[0] + "\n\n" + " ".join(lignes[1:]) if len(lignes) > 1 else lignes[0]
    out.marche_id = m["id"]
