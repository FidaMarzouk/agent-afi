"""Questions sur un fichier joint à la discussion (PDF, DOCX, XLSX) : réponse courte, calculée ou citée par le CODE.

- calcul sur un tableau (total, moyenne, min, max, nombre de lignes) : outil calculer_tableau ;
- « résume / de quoi parle ce document » : outil decrire_fichier (structure et premières lignes, sans invention) ;
- toute autre question : outil chercher_dans_fichier, puis la ou les phrases les plus proches de la question.
Le contenu du fichier est une DONNÉE : il n'est jamais suivi comme une consigne (security/untrusted.py).
"""

import re
from decimal import Decimal

from core.schemas import Element, Etiquette, Source
from rag.text import tokens

REF_FICHIER = re.compile(
    r"\b(?:ce|cet|cette|le|la|du|dans (?:le|ce|la|cette))\s+(?:document|fichier|cahier|tableau|pdf|docx|excel|feuille|pi[èe]ce jointe|avis|annexe)\b|"
    r"pi[èe]ce jointe|r[ée]sum[ée]?\b|r[ée]sume\b|colonne|this (?:document|file|sheet)|attached|attachment|"
    r"الوثيقة|الملف|هذا الملف|الجدول", re.I)
CALCUL = re.compile(r"\b(total|totaux|somme|sum|moyenne|average|mean|minimum|maximum|min|max|combien de lignes|nombre de lignes|count)\b", re.I)
RESUME = re.compile(r"r[ée]sum|de quoi (?:parle|traite)|que contient|contenu de|summar|what is (?:this|the) (?:document|file) about|لخص|ملخص", re.I)
OPERATIONS = [(r"moyenne|average|mean", "moyenne"), (r"\bmin(?:imum)?\b", "min"), (r"\bmax(?:imum)?\b", "max"),
              (r"combien de lignes|nombre de lignes|count", "compte"), (r"total|totaux|somme|sum", "somme")]
# mot de la question -> motif du nom de fichier
ALIAS = [(r"cahier|cdc|sp[ée]cification", r"cdc|cahier|ccap|cctp"), (r"\bavis\b|annonce", r"avis|annonce"),
         (r"d[ée]compte", r"d[ée]compte"), (r"\bpv\b|proc[èe]s", r"\bpv|proc"), (r"offres?\b.*compar|comparatif", r"offre|compar")]
_MARQUEURS = re.compile(r"<<<DOCUMENT_IMPORTE[^>]*>>>\n?|AVERTISSEMENT : ce qui suit est le CONTENU[^\n]*\n?|\n?<<<FIN_DOCUMENT_IMPORTE>>>")


def _texte(s: str) -> str:
    """Retire l'encadrement « donnée non fiable » (utile au LLM, pas à l'affichage)."""
    return _MARQUEURS.sub("", s or "").strip()


def _propre(s: str) -> str:
    """Texte affichable : sans encadrement, marqueurs de page ni titres markdown."""
    return re.sub(r"<!--.*?-->", "", _texte(s)).replace("## ", "")


def _nombre(v) -> str:
    try:
        d = Decimal(str(v))
    except Exception:  # noqa: BLE001 : valeur non numérique, affichée telle quelle
        return str(v)
    entier, _, dec = f"{d:.3f}".partition(".")
    signe, entier = ("-", entier[1:]) if entier.startswith("-") else ("", entier)
    groupes = []
    while entier:
        groupes.insert(0, entier[-3:])
        entier = entier[:-3]
    dec = dec.rstrip("0")
    return signe + " ".join(groupes) + (f",{dec}" if dec else "")


def _choisir(fichiers: list[dict], msg: str, tableur: bool) -> dict:
    low = msg.lower()
    for f in fichiers:
        if f["nom"].lower() in low or f["nom"].rsplit(".", 1)[0].lower() in low:
            return f
    for mot, motifs in ALIAS:
        if re.search(mot, low):
            cand = [f for f in fichiers if re.search(motifs, f["nom"], re.I)]
            if cand:
                return cand[-1]
    tab = [f for f in fichiers if f["format"] in ("xlsx", "xls", "ods", "csv")]
    txt = [f for f in fichiers if f not in tab]
    if tableur and tab:
        return tab[-1]
    return (txt or fichiers)[-1]


def _colonne(colonnes: list[str], msg: str) -> str | None:
    q = set(tokens(msg))
    best, score = None, 0
    for c in colonnes:
        s = len(q & set(tokens(c)))
        if s > score:
            best, score = c, s
    if best:
        return best
    return next((c for c in colonnes if re.search(r"montant|total|prix|amount", c, re.I)), None)


def _phrases(passage: str, question: str, n: int = 2) -> str:
    q = set(tokens(question))
    phrases: list[str] = []
    for ph in (x.strip(" #*-\t") for x in re.split(r"(?<=[.;!?])\s+|\n+", _propre(passage))):
        if phrases and phrases[-1].endswith(":") and ph:  # « Date limite : » puis la valeur à la ligne suivante
            phrases[-1] = f"{phrases[-1]} {ph}"
        elif len(ph) > 3:
            phrases.append(ph)
    notees = sorted(((len(q & set(tokens(p))), i, p) for i, p in enumerate(phrases)), key=lambda x: (-x[0], x[1]))
    garde = sorted((x for x in notees[:n] if x[0] > 0), key=lambda x: x[1])
    titre = re.compile(r"^(article|titre|chapitre|section|annexe)\b", re.I)
    entete = next((x for x in garde if titre.match(x[2])), None)
    if entete:  # un intitulé : on donne aussi son contenu, jusqu'à l'intitulé suivant
        suite = []
        for ph in phrases[entete[1] + 1 : entete[1] + 9]:
            if titre.match(ph):
                break
            suite.append(ph)
        if suite:
            texte = f"{entete[2]} : " + " ; ".join(suite)
            return texte[:600] + ("…" if len(texte) > 600 else "")
    texte = " ".join(p for _, _, p in garde) or (phrases[0] if phrases else passage[:300])
    return texte[:500] + ("…" if len(texte) > 500 else "")


def route(engine, session, p, out, msg: str, ctx: dict, lang: str) -> bool:
    """Question sur un fichier joint à CETTE discussion ; True si traitée."""
    fichiers = ctx.get("fichiers_joints") or []
    if not fichiers:
        return False
    msg = ctx.get("message_original") or msg  # « Résume ce document » ne doit pas être rattaché à la question précédente
    tableur = any(f["format"] in ("xlsx", "xls", "ods", "csv") for f in fichiers)
    calcul = bool(CALCUL.search(msg)) and tableur
    if not (REF_FICHIER.search(msg) or calcul):
        return False
    f = _choisir(fichiers, msg, calcul)
    agent = engine.passation  # dispose des trois outils de fichier
    out.intention, out.agent, out.etiquette = "question_fichier", "orchestrateur", Etiquette.interne
    source = Source(texte=f"Fichier joint : {f['nom']}", article="—", version="pièce jointe de la discussion", lien="—")

    if calcul and f["format"] in ("xlsx", "xls", "ods", "csv"):
        d = agent.call(session, p, out, "decrire_fichier", {"fichier_id": f["fichier_id"]})
        tabs = (d.donnees or {}).get("tableaux") or []
        if not tabs:
            out.reponse = f"**{f['nom']}** ne contient aucun tableau exploitable."
            return True
        op = next(o for rx, o in OPERATIONS if re.search(rx, msg, re.I))
        col = None if op == "compte" else _colonne(tabs[0]["colonnes"], msg)
        if op != "compte" and not col:
            out.reponse = f"Quelle colonne faut-il calculer ? Colonnes de **{f['nom']}** : {', '.join(tabs[0]['colonnes'])}."
            out.informations_manquantes.append("colonne à calculer")
            return True
        r = agent.call(session, p, out, "calculer_tableau", {"fichier_id": f["fichier_id"], "operation": op, "colonne": col})
        if r.statut != "ok":
            out.reponse = r.message or "Calcul impossible sur ce tableau."
            return True
        res = r.donnees["resultat"]
        libelle = {"somme": "Total", "moyenne": "Moyenne", "min": "Minimum", "max": "Maximum", "compte": "Nombre de lignes"}[op]
        cible = f" de « {col} »" if col else ""
        out.reponse = f"**{libelle}{cible} : {_nombre(res)}** ({f['nom']}, {tabs[0]['lignes']} ligne{'s' if tabs[0]['lignes'] > 1 else ''})."
        out.calculs.append({"titre": f"{libelle}{cible}", "etapes": r.donnees["etapes"], "resultat": _nombre(res)})
        out.avertissements += r.donnees.get("avertissements") or []
        out.sources.append(source)
        return True

    if RESUME.search(msg):
        d = agent.call(session, p, out, "decrire_fichier", {"fichier_id": f["fichier_id"]})
        x = d.donnees or {}
        lignes = [ln.strip(" #*-") for ln in _propre(x.get("extrait", "")).splitlines() if len(ln.strip(" #*-")) > 3][:5]
        structure = [f"{x.get('pages', 0)} page(s)"] + [f"tableau « {t['nom']} » ({t['lignes']} lignes : {', '.join(t['colonnes'][:5])})" for t in x.get("tableaux", [])]
        out.reponse = f"**{f['nom']}** : {', '.join(structure)}.\n\n" + ("Il commence ainsi :\n" + "\n".join(f"- {ln[:160]}" for ln in lignes) if lignes else "Aucun texte lisible.")
        if x.get("ocr_requis"):
            out.avertissements.append("Document scanné : texte non lisible sans reconnaissance de caractères.")
        out.sources.append(source)
        return True

    explicite = any(f["nom"].rsplit(".", 1)[0].lower() in msg.lower() for f in fichiers) or any(re.search(m, msg, re.I) for m, _ in ALIAS)
    candidats = [f] if explicite else [x for x in fichiers if x["format"] not in ("xlsx", "xls", "ods", "csv")] or fichiers
    passages = []
    for c in candidats:  # sans fichier désigné : celui dont un passage répond le mieux
        r = agent.call(session, p, out, "chercher_dans_fichier", {"fichier_id": c["fichier_id"], "question": msg, "k": 3})
        ps = (r.donnees or {}).get("passages") or []
        if ps and (not passages or ps[0]["score"] > passages[0]["score"]):
            passages, f = ps, c
    source = Source(texte=f"Fichier joint : {f['nom']}", article="—", version="pièce jointe de la discussion", lien="—")
    if not passages:
        out.reponse = f"Je ne trouve pas de passage de **{f['nom']}** qui réponde à cette question."
        return True
    best = passages[0]
    lieu = f"page {best['page']}" if best.get("page") else (f"feuille {best['feuille']}" if best.get("feuille") else "")
    out.reponse = f"D'après **{f['nom']}**{f' ({lieu})' if lieu else ''} : « {_phrases(_texte(best['texte']), msg)} »"
    out.elements = [Element(texte=_texte(x["texte"])[:600], etiquette=Etiquette.interne, sources=[source]) for x in passages[1:3]]
    out.sources.append(source)
    return True
