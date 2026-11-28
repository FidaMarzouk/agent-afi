"""Évaluation du RAG : le bon article figure-t-il parmi les 5 premiers passages réglementaires ?"""

from pathlib import Path

import yaml
from sqlalchemy.orm import Session

from core.context import Principal
from rag.embeddings import get_embedder, get_reranker
from rag.ingest import CORPUS_DIR
from rag.query import LexiconRewriter, detect_language
from rag.search import SearchEngine


def load_questions(path: Path = CORPUS_DIR / "questions_eval.yaml") -> list[dict]:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def evaluate(session: Session, p: Principal, questions: list[dict] | None = None, top: int = 5) -> dict:
    engine = SearchEngine(get_embedder(), get_reranker())
    rewriter = LexiconRewriter()
    rows = []
    for q in questions or load_questions():
        out = engine.search(session, p, rewriter.rewrite(q["question"]))
        articles = [x.article for x in out.passages if x.rang == 1][:top]
        rows.append({"id": q["id"], "langue_attendue": q["langue"], "langue_detectee": detect_language(q["question"]),
                     "attendu": q["article_attendu"], "obtenus": articles, "ok": q["article_attendu"] in articles})
    hits = sum(r["ok"] for r in rows)
    return {"total": len(rows), "reussis": hits, "taux": hits / len(rows) if rows else 0.0, "details": rows}
