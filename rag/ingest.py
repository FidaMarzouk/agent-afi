"""Ingestion du référentiel : manifeste → documents (empreinte) → passages → vecteurs.

Commande : `uv run afi ingest` (après `make up`).
"""

import copy
import hashlib
import json
import re
from datetime import date
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml
from sqlalchemy import delete, inspect
from sqlalchemy.orm import Session

from core.config import ROOT_DIR
from core.models import Chunk, ChunkEmbedding, Document
from rag.chunking import RawChunk, chunk_markdown
from rag.embeddings import Embedder, get_embedder
from rag.official import read_chunks
from rag.text import TS_CONFIG, normalize

CORPUS_DIR = ROOT_DIR / "data" / "corpus"
FORMATS = ("md", "pdf_articles", "faq_json", "chunks_json", "docx_articles", "docx_sections")
RANGS = {"texte_reglementaire": 1, "doctrine_onmp": 2, "faq_onmp": 2, "modele_onmp": 2, "actualite_onmp": 2,
         "interne_afi": 3, "contractuel": 4, "ccag": 4}
MANIFESTE_PRINCIPAL = "manifest.yaml"
MANIFESTE_COLLECTE = "manifest_collecte.yaml"  # généré par scripts/importer_collecte.py
REQUIRED = ("id", "fichier", "type_source", "intitule", "reference", "langue", "version", "statut", "lien",
            "confidentialite")


class ManifestError(ValueError):
    pass


def _d(v: Any) -> date | None:
    return None if v in (None, "", "a_confirmer") else date.fromisoformat(str(v))


def load_manifest(corpus_dir: Path = CORPUS_DIR, nom: str = MANIFESTE_PRINCIPAL) -> list[dict[str, Any]]:
    docs = yaml.safe_load((corpus_dir / nom).read_text(encoding="utf-8"))["documents"]
    for d in docs:
        missing = [k for k in REQUIRED if d.get(k) in (None, "")]
        if missing:
            raise ManifestError(f"{d.get('id')}: champs manquants {missing}")
        if d["type_source"] not in RANGS:
            raise ManifestError(f"{d['id']}: type_source inconnu {d['type_source']}")
        if d.get("format", "md") not in FORMATS:
            raise ManifestError(f"{d['id']}: format inconnu {d.get('format')}")
        if not (corpus_dir / d["fichier"]).exists():
            if d.get("optionnel"):
                d["_absent"] = True  # fichier interne non versionné, absent sur cette machine : ignoré
                continue
            raise ManifestError(f"{d['id']}: fichier absent {d['fichier']}")
    return [d for d in docs if not d.get("_absent")]


def ingest_corpus(session: Session, corpus_dir: Path = CORPUS_DIR, embedder: Embedder | None = None,
                  manifestes: tuple[str, ...] = (MANIFESTE_PRINCIPAL,)) -> dict[str, int]:
    """Indexe les manifestes demandés. `afi ingest --complet` ajoute la collecte (manifest_collecte.yaml)."""
    embedder = embedder or get_embedder()
    has_vectors = inspect(session.get_bind()).has_table("chunk_embeddings")
    stats = {"documents": 0, "passages": 0}
    docs_all = [d for nom in manifestes if (corpus_dir / nom).exists() for d in load_manifest(corpus_dir, nom)]
    for d in docs_all:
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
        chunks = _chunks(path, d.get("format", "md"), d.get("extraction"), empreinte)
        vectors = embedder.embed([c.texte for c in chunks]) if has_vectors and chunks else []
        for i, c in enumerate(chunks):
            cid = f"{d['id']}#{i:03d}"
            session.add(Chunk(
                id=cid, doc_id=d["id"], oeuvre=d.get("oeuvre", d["id"]), type_source=d["type_source"], rang=RANGS[d["type_source"]],
                intitule=d["intitule"], reference=d["reference"], organisme=d.get("organisme"), kind=c.kind,
                article=c.article, page=c.page, langue=d["langue"], ts_config=TS_CONFIG[d["langue"]],
                version=str(d["version"]), date_effet=_d(d.get("date_effet")), date_fin=_d(d.get("date_fin")),
                date_effet_certaine=bool(d.get("date_effet_certaine", True)),
                statut=d["statut"], lien=d["lien"], confidentialite=d["confidentialite"], marche_id=d.get("marche_id"),
                fictif=bool(d.get("fictif")), qa_statut=c.qa_statut, assertions=c.assertions,
                modifications=_doc_notes(d),
                texte=c.texte, texte_norm=normalize(c.texte)))
            if has_vectors:
                session.add(ChunkEmbedding(chunk_id=cid, embedding=vectors[i]))
        stats["documents"] += 1
        stats["passages"] += len(chunks)
    session.flush()
    _link_modifications(session, docs_all)
    session.commit()
    return stats


def _doc_notes(d: dict[str, Any]) -> list[dict[str, Any]]:
    notes = []
    if d.get("note"):
        notes.append({"sens": "note", "note": d["note"]})
    if d.get("metadonnees_auto") and d.get("statut") == "non_confirme":
        notes.append({"sens": "note", "note": "Statut de vigueur et date d'effet non vérifiés (métadonnées automatiques de la collecte)."})
    if d.get("reparation"):
        notes.append({"sens": "note", "note": f"Texte reconstitué automatiquement ({d['reparation']}) : vérifier sur l'original."})
    if d.get("qualite_extraction") == "degrade":
        notes.append({"sens": "note", "note": "Qualité d'extraction dégradée (mots coupés) : vérifier sur l'original."})
    return notes


@lru_cache(maxsize=512)
def _cached(path: str, fmt: str, extraction: str, empreinte: str):
    if fmt == "md":
        return tuple(chunk_markdown(Path(path).read_text(encoding="utf-8")))
    if fmt == "chunks_json":
        return tuple(RawChunk(**c) for c in json.loads(Path(path).read_text(encoding="utf-8"))["chunks"])
    return tuple(read_chunks(Path(path), fmt, json.loads(extraction) if extraction else None))


CONTROLE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ufffd]")


def clean_text(text: str) -> str:
    """Retire les caractères de contrôle et de remplacement (invisibles, issus des PDF)."""
    return CONTROLE.sub("", text)


def _chunks(path: Path, fmt: str, extraction: dict | None, empreinte: str) -> list:
    """Lecture mise en cache par empreinte (un PDF du JORT de 40 pages n'est relu que s'il change).
    Nettoyage central (caractères de contrôle) et suppression des passages répétés dans un même document."""
    out, seen = [], set()
    for c in _cached(str(path), fmt, json.dumps(extraction or {}, sort_keys=True), empreinte):
        c = copy.copy(c)
        c.texte = clean_text(c.texte)
        key = re.sub(r"\W+", "", c.texte.lower())
        if key in seen:
            continue
        seen.add(key)
        out.append(c)
    return out


def _link_modifications(session: Session, docs: list[dict[str, Any]]) -> None:
    """Relie un texte modificatif aux articles qu'il modifie (déclarés dans le manifeste, jamais déduits).

    Le texte consolidé n'est PAS reconstitué : l'article d'origine reste affiché avec l'avertissement
    « modifié par … » et le passage modificatif est présenté à côté.
    """
    refs = {d["id"]: d for d in docs}
    for d in docs:
        for mod in d.get("modifications", []) or []:
            base = refs.get(mod["texte_modifie"])
            if base is None:
                raise ManifestError(f"{d['id']}: texte modifié inconnu {mod['texte_modifie']}")
            amending = session.query(Chunk).filter(Chunk.doc_id == d["id"], Chunk.article == str(mod["par_article"])).all()
            targets = session.query(Chunk).filter(Chunk.doc_id == base["id"], Chunk.article == str(mod["article"])).all()
            if not amending or not targets:
                raise ManifestError(f"{d['id']}: article {mod['par_article']} ou article modifié {mod['article']} introuvable")
            info = {"nature": mod["nature"], "date_effet": mod.get("date_effet", "a_confirmer"), "note": mod.get("note")}
            for t in targets:
                t.modifications = t.modifications + [{**info, "sens": "modifie_par", "reference": d["reference"],
                                                      "article": str(mod["par_article"]), "chunk_id": amending[0].id}]
            for a in amending:
                a.modifications = a.modifications + [{**info, "sens": "modifie", "reference": base["reference"],
                                                      "article": str(mod["article"]), "chunk_id": targets[0].id}]
