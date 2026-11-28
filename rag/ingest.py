"""Ingestion du référentiel : manifeste → documents (empreinte) → passages → vecteurs.

Commande : `uv run afi ingest` (après `make up`).
"""

import hashlib
from datetime import date
from pathlib import Path
from typing import Any

import yaml
from sqlalchemy import delete, inspect
from sqlalchemy.orm import Session

from core.config import ROOT_DIR
from core.models import Chunk, ChunkEmbedding, Document
from rag.chunking import chunk_markdown
from rag.embeddings import Embedder, get_embedder
from rag.text import TS_CONFIG, normalize

CORPUS_DIR = ROOT_DIR / "data" / "corpus"
RANGS = {"texte_reglementaire": 1, "doctrine_onmp": 2, "faq_onmp": 2, "interne_afi": 3, "contractuel": 4}
REQUIRED = ("id", "fichier", "type_source", "intitule", "reference", "langue", "version", "statut", "lien",
            "confidentialite")


class ManifestError(ValueError):
    pass


def _d(v: Any) -> date | None:
    return None if v in (None, "", "a_confirmer") else date.fromisoformat(str(v))


def load_manifest(corpus_dir: Path = CORPUS_DIR) -> list[dict[str, Any]]:
    docs = yaml.safe_load((corpus_dir / "manifest.yaml").read_text(encoding="utf-8"))["documents"]
    for d in docs:
        missing = [k for k in REQUIRED if d.get(k) in (None, "")]
        if missing:
            raise ManifestError(f"{d.get('id')}: champs manquants {missing}")
        if d["type_source"] not in RANGS:
            raise ManifestError(f"{d['id']}: type_source inconnu {d['type_source']}")
        if not (corpus_dir / d["fichier"]).exists():
            raise ManifestError(f"{d['id']}: fichier absent {d['fichier']}")
    return docs


def ingest_corpus(session: Session, corpus_dir: Path = CORPUS_DIR, embedder: Embedder | None = None) -> dict[str, int]:
    embedder = embedder or get_embedder()
    has_vectors = inspect(session.get_bind()).has_table("chunk_embeddings")
    stats = {"documents": 0, "passages": 0}
    for d in load_manifest(corpus_dir):
        path = corpus_dir / d["fichier"]
        raw = path.read_bytes()
        empreinte = hashlib.sha256(raw).hexdigest()
        old_ids = [c.id for c in session.query(Chunk.id).filter(Chunk.doc_id == d["id"])]
        if old_ids:
            if has_vectors:
                session.execute(delete(ChunkEmbedding).where(ChunkEmbedding.chunk_id.in_(old_ids)))
            session.execute(delete(Chunk).where(Chunk.doc_id == d["id"]))
        session.merge(Document(id=d["id"], fichier=d["fichier"], empreinte=empreinte, meta=d))
        session.flush()
        chunks = chunk_markdown(raw.decode("utf-8"))
        vectors = embedder.embed([c.texte for c in chunks]) if has_vectors and chunks else []
        for i, c in enumerate(chunks):
            cid = f"{d['id']}#{i:03d}"
            session.add(Chunk(
                id=cid, doc_id=d["id"], type_source=d["type_source"], rang=RANGS[d["type_source"]],
                intitule=d["intitule"], reference=d["reference"], organisme=d.get("organisme"), kind=c.kind,
                article=c.article, page=c.page, langue=d["langue"], ts_config=TS_CONFIG[d["langue"]],
                version=str(d["version"]), date_effet=_d(d.get("date_effet")), date_fin=_d(d.get("date_fin")),
                statut=d["statut"], lien=d["lien"], confidentialite=d["confidentialite"], marche_id=d.get("marche_id"),
                fictif=bool(d.get("fictif")), qa_statut=c.qa_statut, assertions=c.assertions, texte=c.texte,
                texte_norm=normalize(c.texte)))
            if has_vectors:
                session.add(ChunkEmbedding(chunk_id=cid, embedding=vectors[i]))
        stats["documents"] += 1
        stats["passages"] += len(chunks)
    session.commit()
    return stats
