"""Embeddings et reranker interchangeables.

- `fake` (tests, sans réseau) : vecteurs de trigrammes hachés ; reranker = recouvrement de jetons.
- `bge` : BAAI/bge-m3 (sentence-transformers) et BAAI/bge-reranker-v2-m3 (CrossEncoder), chargés à la demande
  (`uv sync --extra ml`). Ces modèles sont exécutés LOCALEMENT : aucune donnée ne quitte la machine.
"""

import hashlib
import math
from functools import lru_cache
from typing import Protocol

from core.config import Settings, get_settings
from rag.text import normalize, tokens, tokens_cached


class Embedder(Protocol):
    dim: int

    def embed(self, texts: list[str]) -> list[list[float]]: ...


class Reranker(Protocol):
    def score(self, query: str, passages: list[str]) -> list[float]: ...


class FakeEmbedder:
    def __init__(self, dim: int = 1024):
        self.dim = dim

    def _one(self, text: str) -> list[float]:
        return list(_fake_vector(text, self.dim))

    def embed(self, texts: list[str]) -> list[list[float]]:
        return [self._one(t) for t in texts]


@lru_cache(maxsize=8192)
def _fake_vector(text: str, dim: int) -> tuple[float, ...]:
    """Trigrammes de caractères hachés, normalisés L2 (mis en cache : le corpus réel est réindexé à chaque test)."""
    v = [0.0] * dim
    t = f"  {normalize(text)}  "
    for i in range(len(t) - 2):
        h = int(hashlib.md5(t[i : i + 3].encode("utf-8")).hexdigest()[:8], 16)
        v[h % dim] += 1.0
    n = math.sqrt(sum(x * x for x in v)) or 1.0
    return tuple(x / n for x in v)


class FakeReranker:
    """Part des jetons de la requête présents dans le passage (0 à 1)."""

    def score(self, query: str, passages: list[str]) -> list[float]:
        q = set(tokens(query))
        if not q:
            return [0.0] * len(passages)
        return [len(q & set(tokens_cached(p))) / len(q) for p in passages]


class BGEEmbedder:
    def __init__(self, model: str, dim: int):
        from sentence_transformers import SentenceTransformer

        self.model = SentenceTransformer(model)
        self.dim = dim

    def embed(self, texts: list[str]) -> list[list[float]]:
        return [list(map(float, v)) for v in self.model.encode(texts, normalize_embeddings=True)]


class BGEReranker:
    def __init__(self, model: str):
        from sentence_transformers import CrossEncoder

        self.model = CrossEncoder(model, max_length=512)  # 8192 par défaut : trop lent sur processeur

    def score(self, query: str, passages: list[str]) -> list[float]:
        if not passages:
            return []
        raw = self.model.predict([(query, p) for p in passages])
        return [1 / (1 + math.exp(-float(x))) for x in raw]  # 0..1


@lru_cache
def _bge_embedder(model: str, dim: int) -> BGEEmbedder:
    return BGEEmbedder(model, dim)


@lru_cache
def _bge_reranker(model: str) -> BGEReranker:
    return BGEReranker(model)


def get_embedder(s: Settings | None = None) -> Embedder:
    s = s or get_settings()
    return _bge_embedder(s.embedding_model, s.embedding_dim) if s.embedding_provider == "bge" else FakeEmbedder(s.embedding_dim)


def get_reranker(s: Settings | None = None) -> Reranker:
    s = s or get_settings()
    return _bge_reranker(s.reranker_model) if s.reranker_provider == "bge" else FakeReranker()
