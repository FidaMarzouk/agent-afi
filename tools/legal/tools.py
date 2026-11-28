"""Outils juridiques : rag_search, get_article (N1, tous), verify_citations (N1, orchestrateur)."""

from datetime import date
from typing import Any

from pydantic import BaseModel, Field
from sqlalchemy import select

from core.models import Chunk, HumanRequest, RagSearch
from rag.embeddings import get_embedder, get_reranker
from rag.query import get_rewriter
from rag.search import AccessDenied, SearchEngine, SearchOut, get_article, verify_citations
from security.guard import CallContext, Niveau, ToolRefused, ToolRegistry, ToolSpec
from security.permissions import ROLES

TOUS = ("orchestrateur", "passation", "execution", "direction")


class SearchIn(BaseModel):
    question: str = Field(min_length=2)
    date_reference: date | None = Field(None, description="Date des faits : choisit la version applicable")
    marche_id: str | None = None
    types: list[str] | None = None


def _search(ctx: CallContext, inp: SearchIn) -> SearchOut:
    engine = SearchEngine(get_embedder(), get_reranker())
    try:
        out = engine.search(ctx.session, ctx.principal, get_rewriter().rewrite(inp.question),
                            date_reference=inp.date_reference, marche_id=inp.marche_id, types=inp.types)
    except AccessDenied as exc:
        raise ToolRefused(str(exc)) from exc
    rs = RagSearch(user_id=ctx.principal.user_id, question=inp.question, filtres=inp.model_dump(mode="json"),
                   chunk_ids=[p.chunk_id for p in out.passages + out.questions_sans_reponse])
    ctx.session.add(rs)
    ctx.session.flush()
    out.search_id = rs.id
    # contradiction : envoyée en validation, jamais tranchée en silence
    for cf in out.contradictions:
        objet = f"Contradiction entre sources sur « {cf['cle']} »"
        exists = ctx.session.scalars(select(HumanRequest).where(
            HumanRequest.objet == objet, HumanRequest.statut == "en_attente")).first()
        req = exists or HumanRequest(destinataire_role="admin_juridique", objet=objet,
                                     details={"sources": cf["sources"]}, cree_par=ctx.principal.user_id)
        if not exists:
            ctx.session.add(req)
            ctx.session.flush()
        out.actions_proposees.append({"outil": "request_validation", "niveau": "N1", "demande_id": req.id,
                                      "apercu": f"{objet} : à trancher par l'administrateur juridique"})
    return out


class ArticleIn(BaseModel):
    article: str
    reference: str | None = None
    date_reference: date | None = None
    langue: str | None = None


class ArticleOut(BaseModel):
    trouve: bool
    article: str
    date_reference: date
    texte: str | None = None
    source: dict[str, Any] | None = None
    statut: str | None = None
    date_effet: date | None = None
    date_fin: date | None = None
    fictif: bool | None = None
    autres_langues: list[str] = Field(default_factory=list)
    modifications: list[dict[str, Any]] = Field(default_factory=list)
    version_consolidee: dict[str, Any] | None = None
    avertissements: list[str] = Field(default_factory=list)
    message: str | None = None


def _article(ctx: CallContext, inp: ArticleIn) -> dict:
    try:
        return get_article(ctx.session, ctx.principal, inp.article, date_reference=inp.date_reference,
                           reference=inp.reference, langue=inp.langue)
    except AccessDenied as exc:
        raise ToolRefused(str(exc)) from exc


class VerifyIn(BaseModel):
    search_id: int
    reponse: str
    citations: list[dict[str, Any]] = Field(default_factory=list)


class VerifyOut(BaseModel):
    valide: bool
    citations_verifiees: list[dict[str, Any]]
    problemes: list[dict[str, Any]]


def _verify(ctx: CallContext, inp: VerifyIn) -> dict:
    rs = ctx.session.get(RagSearch, inp.search_id)
    if rs is None or rs.user_id != ctx.principal.user_id:
        raise ToolRefused("Recherche inconnue pour cet utilisateur.")
    chunks = list(ctx.session.scalars(select(Chunk).where(Chunk.id.in_(rs.chunk_ids))))
    usable = [c for c in chunks if c.qa_statut != "sans_reponse"]  # une question sans réponse n'est jamais une source
    return verify_citations(usable, inp.reponse, inp.citations)


def register(reg: ToolRegistry) -> None:
    reg.register(ToolSpec("rag_search", "Recherche juridique filtrée, hybride, sourcée et hiérarchisée", SearchIn,
                          SearchOut, Niveau.N1, TOUS, ROLES, _search))
    reg.register(ToolSpec("get_article", "Texte exact d'un article dans la version applicable à une date", ArticleIn,
                          ArticleOut, Niveau.N1, TOUS, ROLES, _article))
    reg.register(ToolSpec("verify_citations", "Contrôle que chaque citation existe dans les passages retrouvés",
                          VerifyIn, VerifyOut, Niveau.N1, ("orchestrateur",), ROLES, _verify))
