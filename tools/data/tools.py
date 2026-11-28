"""Outils d'export : catalogue_exports et generer_fichier (N1 : fichier interne, sans effet externe ; journalisé)."""

import hashlib
import json
import re
import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field

from core.config import get_settings
from core.models import GeneratedFile
from core.schemas import MENTION_PROJET
from security.guard import CallContext, Niveau, ToolRefused, ToolRegistry, ToolSpec
from security.permissions import ROLES
from tools.data import rendu
from tools.data.datasets import CATALOGUE, DatasetRefused

TOUS = ("orchestrateur", "passation", "execution", "direction")
JEUX = tuple(CATALOGUE)


class CatalogueIn(BaseModel):
    pass


class CatalogueOut(BaseModel):
    jeux: list[dict[str, Any]]
    formats: list[str]


def _catalogue(ctx: CallContext, inp: CatalogueIn) -> dict:
    return {"jeux": [{"jeu": j.nom, "titre": j.titre, "description": j.description, "filtres": j.filtres,
                      "colonnes": [c.cle for c in j.colonnes]} for j in CATALOGUE.values()],
            "formats": ["xlsx", "csv", "docx", "pdf"]}


class GenIn(BaseModel):
    jeu: Literal[JEUX]  # type: ignore[valid-type]
    format: Literal["xlsx", "csv", "docx", "pdf"] = "xlsx"
    filtres: dict[str, Any] = Field(default_factory=dict)
    colonnes: list[str] | None = Field(None, description="Sous-ensemble de colonnes (par défaut : toutes)")
    titre: str | None = Field(None, max_length=150)


class GenOut(BaseModel):
    fichier_id: int
    nom: str
    format: str
    lignes: int
    taille: int
    empreinte: str
    telechargement: str
    mention: str
    avertissements: list[str]


def _generer(ctx: CallContext, inp: GenIn) -> dict:
    jeu = CATALOGUE[inp.jeu]
    inconnus = set(inp.filtres) - set(jeu.filtres)
    if inconnus:
        raise ToolRefused(f"Filtres non prévus pour « {jeu.nom} » : {sorted(inconnus)} (filtres possibles : {list(jeu.filtres)}).")
    try:
        rows = jeu.extraire(ctx.session, ctx.principal, inp.filtres)
    except DatasetRefused as exc:
        raise ToolRefused(str(exc)) from exc
    colonnes = jeu.colonnes
    if inp.colonnes:
        keep = [c for c in jeu.colonnes if c.cle in inp.colonnes]
        if not keep:
            raise ToolRefused(f"Aucune colonne reconnue (colonnes possibles : {[c.cle for c in jeu.colonnes]}).")
        colonnes = keep
    titre = inp.titre or jeu.titre
    meta = {"titre": titre, "genere_le": datetime.now().strftime("%d/%m/%Y %H:%M"), "par": ctx.principal.user_id,
            "jeu": jeu.nom, "filtres": json.dumps(inp.filtres, ensure_ascii=False) if inp.filtres else "",
            "source": jeu.source, "lignes": len(rows), "avertissements": list(jeu.avertissements)}
    warns = list(jeu.avertissements)
    if inp.format == "xlsx":
        data = rendu.to_xlsx(meta, colonnes, rows)
    elif inp.format == "csv":
        data = rendu.to_csv(meta, colonnes, rows)
    elif inp.format == "docx":
        data = rendu.to_docx(meta, colonnes, rows)
        if len(rows) > 2000:
            warns.append("DOCX limité aux 2 000 premières lignes : utiliser XLSX pour la totalité.")
    else:
        data, w = rendu.to_pdf(meta, colonnes, rows)
        warns += w
    if not rows:
        warns.append("Aucune ligne ne correspond à ces filtres (ou à vos droits).")
    folder = get_settings().storage_dir / "generes"
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{uuid.uuid4().hex}.{inp.format}"
    path.write_bytes(data)
    nom = re.sub(r"[^\w.-]+", "_", f"{jeu.nom}_{datetime.now():%Y%m%d_%H%M}.{inp.format}")
    g = GeneratedFile(user_id=ctx.principal.user_id, jeu=jeu.nom, format=inp.format, nom=nom, filtres=inp.filtres,
                      chemin=str(path), empreinte=hashlib.sha256(data).hexdigest(), lignes=len(rows))
    ctx.session.add(g)
    ctx.session.flush()
    return {"fichier_id": g.id, "nom": nom, "format": inp.format, "lignes": len(rows), "taille": len(data),
            "empreinte": g.empreinte, "telechargement": f"/api/fichiers/generes/{g.id}", "mention": MENTION_PROJET,
            "avertissements": list(dict.fromkeys(warns))}


def register(reg: ToolRegistry) -> None:
    reg.register(ToolSpec("catalogue_exports", "Jeux de données exportables en fichier, leurs filtres et colonnes",
                          CatalogueIn, CatalogueOut, Niveau.N1, TOUS, ROLES, _catalogue))
    reg.register(ToolSpec("generer_fichier", "Générer un fichier (XLSX, CSV, DOCX, PDF) à partir d'un jeu de données : "
                          "plan annuel, marchés, échéances, validations en attente, articles d'un texte",
                          GenIn, GenOut, Niveau.N1, TOUS, ROLES, _generer))
