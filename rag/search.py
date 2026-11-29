"""Recherche juridique : filtres AVANT la recherche, hybride (mots-clés + vecteurs), fusion RRF, reranking,
hiérarchie des sources, contradictions, questions ONMP sans réponse, suffisance des sources.

Deux chemins d'exécution, mêmes filtres SQL :
- PostgreSQL : plein texte (`arabic` / `french` selon la langue du passage) + pgvector ;
- autre base (tests SQLite) : BM25 et cosinus en Python sur les candidats déjà filtrés.
"""

import math
import re
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import date
from typing import Any

from pydantic import BaseModel, Field
from sqlalchemy import and_, cast, func, inspect, or_, select
from sqlalchemy.orm import Session

from core.config import get_settings
from core.context import Principal
from core.models import Chunk, ChunkEmbedding
from core.schemas import Etiquette, Source
from rag.embeddings import Embedder, Reranker
from rag.query import Query
from rag.text import tokens, tokens_cached, tsquery_terms
from security.permissions import _conf_allowed
from tools.markets.service import search_markets

NATURES = {
    "texte_reglementaire": ("Texte réglementaire", Etiquette.legale),
    "doctrine_onmp": ("Doctrine ONMP/HAICOP : éclairage, pas un texte réglementaire", Etiquette.recommandation),
    "faq_onmp": ("Réponse ONMP : éclairage lié à un cas particulier", Etiquette.recommandation),
    "interne_afi": ("Règle interne AFI, dans les limites des textes supérieurs", Etiquette.interne),
    "contractuel": ("Document contractuel du marché", Etiquette.contractuelle),
    "modele_onmp": ("Modèle officiel HAICOP/ONMP : modèle à adapter, pas une règle", Etiquette.recommandation),
    "actualite_onmp": ("Communiqué / actualité HAICOP-ONMP : information, pas une règle", Etiquette.recommandation),
    "ccag": ("CCAG : applicable selon la nature du marché, ne pas transposer à une autre catégorie", Etiquette.contractuelle),
}
NON_APPLICABLE = ("projet",)
RRF_K = 60
ARTICLE_MENTION = re.compile(r"(?:\barticles?|\bart\.?)\s*(\d+)|(?:الفصل|الفصول|فصل)\s*(\d+)", re.IGNORECASE)


class Passage(BaseModel):
    chunk_id: str
    doc_id: str
    reference: str
    intitule: str
    type_source: str
    rang: int
    nature: str
    etiquette: Etiquette
    article: str | None
    page: int | None
    version: str
    date_effet: date | None
    date_fin: date | None
    statut: str
    lien: str
    langue: str
    texte: str
    score: float = 0.0
    fictif: bool
    qa_statut: str | None = None
    avertissement: str | None = None
    modifications: list[dict[str, Any]] = Field(default_factory=list)
    autres_versions: list[dict[str, Any]] = Field(default_factory=list)

    def source(self) -> Source:
        return Source(texte=self.reference, article=self.article or self.kind_label(), version=self.version,
                      lien=self.lien, page=self.page)

    def kind_label(self) -> str:
        return "section" if self.type_source != "faq_onmp" else "question-réponse"


class SearchOut(BaseModel):
    search_id: int | None = None
    requete: dict[str, Any]
    date_reference: date
    suffisant: bool
    message: str
    passages: list[Passage] = Field(default_factory=list)
    questions_sans_reponse: list[Passage] = Field(default_factory=list)
    contradictions: list[dict[str, Any]] = Field(default_factory=list)
    projets_signales: list[dict[str, Any]] = Field(default_factory=list)
    sources: list[Source] = Field(default_factory=list)
    avertissements: list[str] = Field(default_factory=list)
    actions_proposees: list[dict[str, Any]] = Field(default_factory=list)


def to_passage(c: Chunk, score: float = 0.0) -> Passage:
    nature, etiquette = NATURES[c.type_source]
    p = Passage(chunk_id=c.id, doc_id=c.doc_id, reference=c.reference, intitule=c.intitule, type_source=c.type_source,
                rang=c.rang, nature=nature, etiquette=etiquette, article=c.article, page=c.page, version=c.version,
                date_effet=c.date_effet, date_fin=c.date_fin, statut=c.statut, lien=c.lien, langue=c.langue,
                texte=c.texte, score=round(score, 4), fictif=c.fictif, qa_statut=c.qa_statut)
    if c.qa_statut == "sans_reponse":
        p.avertissement = "Question sans réponse officielle : elle ne constitue PAS une position de l'ONMP."
    elif c.qa_statut == "repondue":
        p.avertissement = ("Réponse donnée pour un cas particulier : vérifier que les faits du dossier sont comparables ; "
                           "le texte réglementaire prime.")
    elif c.type_source == "doctrine_onmp":
        p.avertissement = "Éclairage administratif : ne remplace pas le texte réglementaire."
    notes = []
    if c.type_source == "texte_reglementaire" and not c.date_effet_certaine:
        notes.append(f"Date d'effet non certaine (au plus tôt le {c.date_effet}) : à confirmer.")
    for m in c.modifications or []:
        if m["sens"] == "note":
            notes.append(m["note"])
            continue
        if m["sens"] == "modifie_par":
            notes.append(f"Article modifié par {m['reference']}, art. {m['article']} ({m['nature']} ; date d'effet : "
                         f"{m['date_effet']}). Texte consolidé non établi : lire les deux passages.")
        else:
            notes.append(f"Ce passage modifie {m['reference']}, art. {m['article']} ({m['nature']} ; date d'effet : "
                         f"{m['date_effet']}).")
        if m.get("note"):
            notes.append(m["note"])
    if notes:
        p.avertissement = " ".join(filter(None, [p.avertissement] + notes))
    p.modifications = list(c.modifications or [])
    return p


# ====================================================================== filtres (avant toute recherche)
class AccessDenied(PermissionError):
    pass


def prefilter(session: Session, p: Principal, date_ref: date, marche_id: str | None = None,
              types: list[str] | None = None, inclure_projets: bool = False) -> list:
    if not p.roles:
        raise AccessDenied("Aucun droit d'accès au référentiel.")
    readable = [m.id for m in search_markets(session, p)]
    if marche_id is not None and marche_id not in readable:
        raise AccessDenied(f"Marché {marche_id} introuvable ou non autorisé.")
    conds = [
        Chunk.confidentialite.in_(_conf_allowed(p)),
        or_(Chunk.date_effet.is_(None), Chunk.date_effet <= date_ref),
        or_(Chunk.date_fin.is_(None), Chunk.date_fin > date_ref),
        or_(Chunk.marche_id.is_(None), Chunk.marche_id == marche_id) if marche_id
        else or_(Chunk.marche_id.is_(None), Chunk.marche_id.in_(readable or ["__aucun__"])),
    ]
    conds.append(Chunk.statut.in_(NON_APPLICABLE) if inclure_projets else Chunk.statut.notin_(NON_APPLICABLE))
    if not get_settings().rag_corpus_fictif:  # mode réel : textes FICTIFS de démonstration exclus de la recherche
        conds.append(or_(Chunk.fictif.is_(False), Chunk.marche_id.isnot(None)))  # pièces d'un marché FICTIF gardées
    if types:
        conds.append(Chunk.type_source.in_(types))
    return conds


# ====================================================================== classements
def _is_pg(session: Session) -> bool:
    return session.get_bind().dialect.name == "postgresql"


def _keyword_ranking(session: Session, conds: list, text: str, limit: int = 30) -> list[str]:
    if _is_pg(session):
        from sqlalchemy import case, literal_column

        terms = tsquery_terms(text)
        if not terms:
            return []
        q = " | ".join(terms)
        # Même expression que les index partiels ix_chunks_fts_ar / ix_chunks_fts_fr (configuration fixe).
        parts, ranks = [], []
        for cfg in ("arabic", "french"):
            tsv = func.to_tsvector(literal_column(f"'{cfg}'"), Chunk.texte_norm)
            tsq = func.to_tsquery(literal_column(f"'{cfg}'"), q)
            parts.append(and_(Chunk.ts_config == cfg, tsv.op("@@")(tsq)))
            ranks.append((Chunk.ts_config == cfg, func.ts_rank(tsv, tsq)))
        stmt = (select(Chunk.id).where(and_(*conds), or_(*parts))
                .order_by(case(*ranks, else_=0).desc()).limit(limit))
        return list(session.scalars(stmt))
    # BM25 en Python sur les candidats filtrés
    rows = session.execute(select(Chunk.id, Chunk.texte).where(and_(*conds))).all()
    docs = {cid: tokens_cached(t) for cid, t in rows}
    q = tokens(text)
    if not docs or not q:
        return []
    n, avg = len(docs), sum(len(d) for d in docs.values()) / len(docs)
    df = Counter(t for d in docs.values() for t in set(d))
    scores = {}
    for cid, d in docs.items():
        tf = Counter(d)
        s = sum(math.log(1 + (n - df[t] + 0.5) / (df[t] + 0.5)) * tf[t] * 2.2 / (tf[t] + 1.2 * (0.25 + 0.75 * len(d) / avg))
                for t in q if t in tf)
        if s > 0:
            scores[cid] = s
    return sorted(scores, key=scores.get, reverse=True)[:limit]


def _vector_ranking(session: Session, conds: list, qvec: list[float], limit: int = 30) -> list[str]:
    if not inspect(session.get_bind()).has_table("chunk_embeddings"):
        return []
    base = select(Chunk.id, ChunkEmbedding.embedding).join(ChunkEmbedding, ChunkEmbedding.chunk_id == Chunk.id).where(and_(*conds))
    if _is_pg(session):
        stmt = base.order_by(ChunkEmbedding.embedding.cosine_distance(qvec)).limit(limit)
        return [r[0] for r in session.execute(stmt)]
    scored = [(cid, sum(a * b for a, b in zip(vec, qvec))) for cid, vec in session.execute(base)]
    return [cid for cid, s in sorted(scored, key=lambda x: x[1], reverse=True)[:limit] if s > 0]


def rrf(rankings: list[list[str]]) -> dict[str, float]:
    fused: dict[str, float] = defaultdict(float)
    for ranking in rankings:
        for i, cid in enumerate(ranking):
            fused[cid] += 1 / (RRF_K + i + 1)
    return fused


# ====================================================================== contradictions
def detect_conflicts(session: Session, conds: list, selected: list[Chunk]) -> list[dict[str, Any]]:
    keys = {k for c in selected for k in (c.assertions or {})}
    if not keys:
        return []
    groups: dict[str, list[Chunk]] = defaultdict(list)
    for c in session.scalars(select(Chunk).where(and_(*conds))):
        for k in (c.assertions or {}):
            if k in keys:
                groups[k].append(c)
    out = []
    for k, chunks in groups.items():
        values = {str(c.assertions[k]) for c in chunks}
        if len(values) < 2:
            continue
        top = min(c.rang for c in chunks)
        top_values = {str(c.assertions[k]) for c in chunks if c.rang == top}
        entries = []
        for c in sorted(chunks, key=lambda c: c.rang):
            v = str(c.assertions[k])
            if c.rang == top and len(top_values) == 1:
                statut = "source_de_rang_superieur"
            elif c.rang == top:
                statut = "contradiction_meme_rang_a_valider"
            elif v not in top_values:
                statut = "non_applicable_contraire_au_texte_superieur"
            else:
                statut = "conforme_au_texte_superieur"
            entries.append({"chunk_id": c.id, "reference": c.reference, "article": c.article, "rang": c.rang,
                            "nature": NATURES[c.type_source][0], "valeur": v, "statut": statut})
        out.append({"cle": k, "sources": entries,
                    "message": f"Contradiction sur « {k} » entre sources : exposée, non tranchée ; validation humaine "
                               "requise (administrateur juridique)."})
    return out


# ====================================================================== pipeline
@dataclass
class SearchEngine:
    embedder: Embedder
    reranker: Reranker
    k: int = 8
    k_legal: int = 5
    min_score: float = 0.3

    def search(self, session: Session, p: Principal, q: Query, *, date_reference: date | None = None,
               marche_id: str | None = None, types: list[str] | None = None) -> SearchOut:
        date_ref = date_reference or date.today()
        conds = prefilter(session, p, date_ref, marche_id, types)
        # Fusion par variante (mots-clés + vecteurs), puis fusion globale. Chaque variante (langue) garantit ses
        # meilleurs candidats : sinon la langue majoritaire du corpus évince l'autre (constaté sur le corpus réel).
        per_variant: list[dict[str, float]] = []
        lists: list[list[str]] = []
        for text, _lang in q.variantes:
            kw = _keyword_ranking(session, conds, text, limit=40)
            vec = _vector_ranking(session, conds, self.embedder.embed([text])[0], limit=40)
            lists += [kw, vec]
            per_variant.append(rrf([kw, vec]))
        fused: dict[str, float] = defaultdict(float)
        for pv in per_variant:
            for cid, v in pv.items():
                fused[cid] += v
        meta = {cid: (o, a) for cid, o, a in session.execute(
            select(Chunk.id, Chunk.oeuvre, Chunk.article).where(Chunk.id.in_(list(fused))))}
        # Candidats : chaque liste (mots-clés / vecteurs, par variante de langue) garantit ses 10 meilleurs, les
        # versions d'un même article d'une même œuvre ne comptant qu'une fois ; complété par la fusion globale.
        candidates: list[str] = []
        taken: set = set()

        def take(cid: str) -> bool:
            """Ajoute le candidat ; renvoie True s'il occupe une nouvelle place (autre version : gardée, sans place)."""
            o, a = meta[cid]
            key = (o, a) if a else (cid,)
            candidates.append(cid)
            if key in taken:
                return False
            taken.add(key)
            return True

        for ranking in lists:
            n = 0
            for cid in ranking:
                if n >= 10:
                    break
                if cid not in candidates and take(cid):
                    n += 1
        # Même place réservée à la règle interne AFI dès les candidats (voir l'étape 2 ci-dessous).
        internes = set(session.scalars(select(Chunk.id).where(Chunk.id.in_(list(fused)), Chunk.type_source == "interne_afi")))
        for ranking in lists:
            cid = next((c for c in ranking if c in internes), None)
            if cid and cid not in candidates:
                take(cid)
        for cid in sorted(fused, key=fused.get, reverse=True):
            if len(taken) >= 40:
                break
            if cid not in candidates:
                take(cid)
        chunks = {c.id: c for c in session.scalars(select(Chunk).where(Chunk.id.in_(candidates)))}
        top_fused = max((fused[c] for c in candidates), default=1.0) or 1.0
        # Une reformulation pèse selon la part de la question qu'elle couvre : une variante d'un mot ne doit pas
        # donner 100 % de recouvrement (constaté : « أجل » faisait remonter toute la FAQ).
        n_orig = max(1, len(set(tokens(q.original))))
        weights = [1.0] + [min(1.0, len(set(tokens(t))) / n_orig) for t, _ in q.variantes[1:]]
        scored = []
        textes = [chunks[cid].texte for cid in candidates]
        # un seul appel par variante (BGE sur processeur : 1 appel par passage coûtait ~160 s par question)
        par_variante = [[w * x for x in self.reranker.score(text, textes)] for w, (text, _) in zip(weights, q.variantes)]
        for i, cid in enumerate(candidates):
            c = chunks[cid]
            s = max(v[i] for v in par_variante)
            if s >= self.min_score:
                # score final : reranking, départagé par la fusion (évite les ex æquo des longs articles)
                scored.append((c, round(0.7 * s + 0.3 * fused[cid] / top_fused, 4)))
        scored.sort(key=lambda x: x[1], reverse=True)
        # 1. Une seule version par (œuvre, article) : la mieux classée ; les autres versions sont jointes à part.
        #    Version principale = le texte publié (JORT), la version consolidée informative étant jointe ;
        #    le groupe prend le meilleur score de ses versions.
        groups: dict[tuple, list[tuple[Chunk, float]]] = {}
        for c, sc in scored:
            groups.setdefault((c.oeuvre, c.article) if c.article else (c.id,), []).append((c, sc))
        unique: list[tuple[Chunk, float]] = []
        self._autres_versions: dict[str, list[str]] = defaultdict(list)
        for members in groups.values():
            best = max(sc for _, sc in members)
            primary = min(members, key=lambda m: ("consolid" in m[0].version.lower(), -m[1]))[0]
            self._autres_versions[primary.id] = [c.id for c, _ in members if c.id != primary.id]
            unique.append((primary, best))
        unique.sort(key=lambda x: x[1], reverse=True)
        # 2. Hiérarchie : jusqu'à `k_legal` places pour les textes réglementaires, le reste pour les autres sources.
        legal = [x for x in unique if x[0].rang == 1][: self.k_legal]
        # Une place réservée à la règle interne AFI pertinente : sinon la doctrine ONMP, plus abondante, l'évince
        # à score égal (constaté : la clause de pénalités AFI absente pour « pénalités de retard »).
        interne = [x for x in unique if x[0].type_source == "interne_afi"][:1]
        others = interne + [x for x in unique if x[0].rang != 1 and x not in interne][: max(0, self.k - len(legal) - len(interne))]
        selected = sorted(legal + others, key=lambda x: x[1], reverse=True)

        out = SearchOut(requete={"original": q.original, "langue": q.langue, "variantes": q.variantes},
                        date_reference=date_ref, suffisant=False, message="")
        conflicts = detect_conflicts(session, conds, [c for c, _ in selected])
        excluded = {e["chunk_id"] for cf in conflicts for e in cf["sources"]
                    if e["statut"] in ("non_applicable_contraire_au_texte_superieur", "contradiction_meme_rang_a_valider")}
        out.contradictions = conflicts
        for c, s in sorted(selected, key=lambda x: (x[0].rang, -x[1])):
            passage = to_passage(c, s)
            if c.qa_statut == "sans_reponse":
                out.questions_sans_reponse.append(passage)
            elif c.id in excluded:
                continue
            else:
                others = self._autres_versions.get(c.id, [])
                if others:
                    passage.autres_versions = [{"chunk_id": o, "version": chunks[o].version} for o in others]
                out.passages.append(passage)
        out.sources = [p_.source() for p_ in out.passages]

        # projets de texte : signalés, JAMAIS appliqués
        proj_conds = prefilter(session, p, date_ref, marche_id, types, inclure_projets=True)
        proj = [c for c in session.scalars(select(Chunk).where(and_(*proj_conds)))
                if self.reranker.score(q.variantes[-1][0], [c.texte])[0] >= self.min_score
                or self.reranker.score(q.original, [c.texte])[0] >= self.min_score]
        out.projets_signales = [{"reference": c.reference, "article": c.article, "statut": c.statut,
                                 "message": "Projet de texte : signalé pour information, jamais appliqué."} for c in proj]

        legal = [x for x in out.passages if x.rang == 1]
        out.suffisant = bool(legal)
        if out.suffisant:
            out.message = f"{len(out.passages)} passage(s) retenu(s), dont {len(legal)} de texte réglementaire."
        else:
            out.message = ("Source insuffisante : aucun texte réglementaire pertinent n'a été trouvé. "
                           "Aucune réponse juridique ne peut être donnée sans texte, article et version.")
        if any(x.fictif for x in out.passages + out.questions_sans_reponse):
            out.avertissements.append("Sources FICTIVES (corpus de démonstration) : ne pas utiliser comme référence juridique.")
        if legal:
            out.avertissements.append("Version à vérifier sur le texte publié au JORT : " +
                                      ", ".join(sorted({f"{x.reference} ({x.version})" for x in legal})))
        if conflicts:
            out.avertissements.append("Contradiction entre sources détectée : la source de rang inférieur n'est pas "
                                      "présentée comme applicable ; validation humaine demandée.")
        return out


# ====================================================================== article exact
def get_article(session: Session, p: Principal, article: str, *, date_reference: date | None = None,
                reference: str | None = None, langue: str | None = None) -> dict[str, Any]:
    date_ref = date_reference or date.today()
    conds = prefilter(session, p, date_ref, types=["texte_reglementaire"] if reference is None else None)
    stmt = select(Chunk).where(and_(*conds), Chunk.kind == "article", Chunk.article == str(article))
    if reference:
        stmt = stmt.where(or_(Chunk.reference.ilike(f"%{reference}%"), Chunk.doc_id == reference))
    chunks = list(session.scalars(stmt.order_by(Chunk.doc_id, Chunk.id)))
    langues = {c.langue for c in chunks}
    if langue:
        chunks = [c for c in chunks if c.langue == langue] or chunks
    if not chunks:
        return {"trouve": False, "article": str(article), "date_reference": date_ref,
                "message": "Article introuvable dans le référentiel applicable à cette date : aucun texte n'est reconstitué."}
    by_doc: dict[str, list[Chunk]] = defaultdict(list)
    for c in chunks:
        by_doc[c.doc_id].append(c)
    # Priorité au texte publié au JORT ; la version consolidée (informative) est donnée en complément.
    def rank(d: str) -> tuple:
        c = by_doc[d][0]
        return (c.langue != (langue or "fr"), "consolid" in c.version.lower(), d)
    ordered = sorted(by_doc, key=rank)
    doc_id = ordered[0]
    parts = by_doc[doc_id]
    first = parts[0]
    consolidated = next((by_doc[d] for d in ordered[1:] if "consolid" in by_doc[d][0].version.lower()), None)
    return {"trouve": True, "article": str(article), "date_reference": date_ref, "texte": "\n".join(c.texte for c in parts),
            "source": Source(texte=first.reference, article=str(article), version=first.version, lien=first.lien,
                             page=first.page).model_dump(),
            "statut": first.statut, "date_effet": first.date_effet, "date_fin": first.date_fin, "fictif": first.fictif,
            "autres_langues": sorted(langues - {first.langue}),
            "version_consolidee": ({"texte": "\n".join(c.texte for c in consolidated), "version": consolidated[0].version,
                                    "avertissement": "Version consolidée informative : seul le texte publié au JORT fait foi."}
                                   if consolidated else None),
            "modifications": [{**m, "texte_modificatif": (session.get(Chunk, m["chunk_id"]).texte if m.get("chunk_id") else None)}
                              for m in (first.modifications or [])],
            "avertissements": (["Texte FICTIF de démonstration."] if first.fictif else []) +
                              (["Article modifié : le texte affiché est la version d'origine ; voir « modifications » "
                                "(texte consolidé non établi)."] if first.modifications else []) +
                              ["Version à vérifier sur le texte publié au JORT."]}


# ====================================================================== vérification des citations
def verify_citations(passages: list[Chunk], reponse: str, citations: list[dict[str, Any]]) -> dict[str, Any]:
    problemes, ok = [], []
    for cit in citations:
        art, ver = str(cit.get("article", "")), str(cit.get("version", ""))
        ref = str(cit.get("texte", ""))
        match = [c for c in passages if (c.article or "") == art and c.version == ver
                 and (not ref or ref.lower() in c.reference.lower() or ref == c.doc_id)]
        (ok if match else problemes).append(
            {**cit, "verdict": "trouvee" if match else "absente des passages retrouves"})
    cited_articles = {c.article for c in passages if c.article}
    for m in ARTICLE_MENTION.finditer(reponse):
        n = m.group(1) or m.group(2)
        if n not in cited_articles:
            problemes.append({"mention": m.group(0), "verdict": "article mentionné dans la réponse sans passage source"})
    if not citations and not problemes:
        problemes.append({"verdict": "aucune citation fournie"})
    return {"valide": not problemes, "citations_verifiees": ok, "problemes": problemes}
