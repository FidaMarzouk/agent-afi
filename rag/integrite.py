"""Contrôles d'intégrité de la base (référentiel documentaire et plan prévisionnel).

`verifier(session)` renvoie un rapport : chaque contrôle a un niveau (`erreur` = la base est incohérente,
`avertissement` = à surveiller) et la liste des éléments concernés. Les tests exigent zéro erreur.
Usage : `uv run afi verifier-base`.
"""

import re
from collections import Counter, defaultdict
from dataclasses import dataclass, field

from sqlalchemy import func, inspect, select
from sqlalchemy.orm import Session

from core.models import Chunk, ChunkEmbedding, Document, PlanItem
from rag.ingest import RANGS
from rag.search import NATURES
from security.permissions import ROLES  # noqa: F401  (import de cohérence : module de droits chargé)

STATUTS = {"en_vigueur", "modifie", "abroge", "remplace", "projet", "non_confirme"}
LANGUES = {"fr", "ar"}
CONFIDENTIALITES = {"public", "interne", "confidentiel"}
MIN_TEXTE = 40


@dataclass
class Controle:
    nom: str
    niveau: str  # erreur | avertissement
    elements: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.elements


@dataclass
class Rapport:
    controles: list[Controle]
    statistiques: dict

    @property
    def erreurs(self) -> list[Controle]:
        return [c for c in self.controles if c.niveau == "erreur" and not c.ok]

    @property
    def avertissements(self) -> list[Controle]:
        return [c for c in self.controles if c.niveau == "avertissement" and not c.ok]


def verifier(session: Session) -> Rapport:
    ctrl: list[Controle] = []

    def add(nom: str, niveau: str, elements) -> None:
        ctrl.append(Controle(nom, niveau, sorted(set(elements))))

    chunks = list(session.scalars(select(Chunk)))
    docs = {d.id: d for d in session.scalars(select(Document))}

    # ---------------------------------------------------------------- structure
    add("passage rattaché à un document inexistant", "erreur", [c.id for c in chunks if c.doc_id not in docs])
    add("document sans aucun passage", "erreur", set(docs) - {c.doc_id for c in chunks})
    add("type de source inconnu", "erreur", [c.id for c in chunks if c.type_source not in RANGS or c.type_source not in NATURES])
    add("rang incohérent avec le type de source", "erreur", [c.id for c in chunks if RANGS.get(c.type_source) != c.rang])
    add("statut inconnu", "erreur", [c.id for c in chunks if c.statut not in STATUTS])
    add("langue inconnue", "erreur", [c.id for c in chunks if c.langue not in LANGUES])
    add("confidentialité inconnue", "erreur", [c.id for c in chunks if c.confidentialite not in CONFIDENTIALITES])
    add("métadonnée obligatoire vide (référence, version, lien)", "erreur",
        [c.id for c in chunks if not (c.reference and c.version and c.lien)])

    # ---------------------------------------------------------------- texte
    add("texte vide ou quasi vide", "erreur", [c.id for c in chunks if len((c.texte or "").strip()) < MIN_TEXTE])
    add("texte normalisé absent", "erreur", [c.id for c in chunks if not (c.texte_norm or "").strip()])
    add("caractères de contrôle ou de remplacement dans le texte", "erreur",
        [c.id for c in chunks if re.search(r"[\x00-\x08\x0b\x0c\x0e-\x1f�]", c.texte or "")])
    add("caractères d'usage privé (police non décodée)", "avertissement",
        [c.id for c in chunks if re.search(r"[-]", c.texte or "")])
    dup = defaultdict(list)
    for c in chunks:
        dup[(c.doc_id, re.sub(r"\W+", "", (c.texte_norm or "").lower()))].append(c.id)
    add("passage en double dans un même document", "erreur", [i for ids in dup.values() if len(ids) > 1 for i in ids[1:]])
    versions = defaultdict(set)
    for c in chunks:
        versions[(c.oeuvre, c.article)].add(c.doc_id)
    identiques = sum(1 for (o, a), ds in versions.items() if a and len(ds) > 1)

    # ---------------------------------------------------------------- dates et versions
    add("date de fin antérieure ou égale à la date d'effet", "erreur",
        [c.id for c in chunks if c.date_effet and c.date_fin and c.date_fin <= c.date_effet])
    add("texte abrogé sans date de fin", "erreur", [c.id for c in chunks if c.statut == "abroge" and not c.date_fin])
    add("projet de texte présent (jamais appliqué, vérifier l'intention)", "avertissement",
        [c.doc_id for c in chunks if c.statut == "projet"])
    add("texte réglementaire sans date d'effet", "avertissement",
        [c.doc_id for c in chunks if c.rang == 1 and not c.date_effet])

    # ---------------------------------------------------------------- articles
    by_doc = defaultdict(list)
    for c in chunks:
        if c.kind == "article" and c.article:
            by_doc[c.doc_id].append(c.article)
    trous = []
    for d, arts in by_doc.items():
        nums = sorted({int(a) for a in arts if a.isdigit()})
        if nums and nums != list(range(1, nums[-1] + 1)):
            trous.append(f"{d} (manque {sorted(set(range(1, nums[-1] + 1)) - set(nums))[:5]})")
    add("numérotation d'articles discontinue", "avertissement", trous)

    # ---------------------------------------------------------------- liens et vecteurs
    ids = {c.id for c in chunks}
    add("lien de modification vers un passage inexistant", "erreur",
        [c.id for c in chunks for m in (c.modifications or []) if m.get("chunk_id") and m["chunk_id"] not in ids])
    if inspect(session.get_bind()).has_table("chunk_embeddings"):
        emb = set(session.scalars(select(ChunkEmbedding.chunk_id)))
        add("passage sans vecteur", "erreur", ids - emb)
        add("vecteur orphelin", "erreur", emb - ids)
    add("question ONMP sans statut de réponse", "erreur", [c.id for c in chunks if c.kind == "qa" and not c.qa_statut])

    # ---------------------------------------------------------------- plan prévisionnel
    plan = list(session.scalars(select(PlanItem))) if inspect(session.get_bind()).has_table("plan_items") else []
    add("ligne du plan sans objet", "erreur", [p.id for p in plan if not (p.objet or "").strip()])
    add("ligne du plan sans coût", "avertissement", [p.id for p in plan if p.cout_estime_kdt is None])
    add("ligne du plan avec anomalies de saisie (à corriger à la source)", "avertissement", [p.id for p in plan if p.anomalies])

    stats = {
        "documents": len(docs),
        "passages": len(chunks),
        "par_type_source": dict(Counter(c.type_source for c in chunks)),
        "par_langue": dict(Counter(c.langue for c in chunks)),
        "par_statut": dict(Counter(c.statut for c in chunks)),
        "par_confidentialite": dict(Counter(c.confidentialite for c in chunks)),
        "documents_reels": len({c.doc_id for c in chunks if not c.fictif}),
        "documents_fictifs": len({c.doc_id for c in chunks if c.fictif}),
        "articles_presents_en_plusieurs_versions": identiques,
        "plan_lignes": len(plan),
        "plan_cout_total_kdt": str(sum((p.cout_estime_kdt or 0) for p in plan)),
        "vecteurs": session.scalar(select(func.count()).select_from(ChunkEmbedding))
        if inspect(session.get_bind()).has_table("chunk_embeddings") else 0,
    }
    return Rapport(ctrl, stats)
