"""Outils fichiers : import_file (N2), extract_fields, check_dossier, draft_minutes, draft_report, export_file (N1)."""

import hashlib
import shutil
from datetime import date
from functools import lru_cache
from pathlib import Path
from typing import Any, Literal

import yaml
from pydantic import BaseModel, Field
from sqlalchemy import select

from core.config import ROOT_DIR, get_settings
from core.models import DeadlineComputation, Decision, GeneratedDocument, ImportedFile, MarketEvent
from core.schemas import A_CONFIRMER, MENTION_PROJET, Source
from security.guard import CallContext, Niveau, ToolRefused, ToolRegistry, ToolSpec
from security.permissions import ROLES, _conf_allowed
from security.untrusted import detect_instructions
from tools.documents import drafting, export
from tools.documents.extraction import criteria_weights, extract
from tools.documents.readers import read_file
from tools.markets.service import MarketNotFound, get_market, market_to_dict
from tools.rules.engine import identify_commission
from tools.rules.tools import repo as rules_repo

PE, TOUS = ("passation", "execution"), ("passation", "execution", "direction")
ROLES_IMPORT = ("service_marches", "direction_technique", "direction_financiere", "secretariat_permanent", "acheteur_public")
SRC_CDC_DELAIS = Source(texte="Cahier des charges AFI (13/11/2026), annexe 2, §2.2", article="annexe 2", version="2026-11-13",
                        lien="docs/cahier de charges.pdf")
SRC_CDC_EVAL = Source(texte="Cahier des charges AFI (13/11/2026), section VIII", article="VIII", version="2026-11-13",
                      lien="docs/cahier de charges.pdf")
SRC_CDC_SECU = Source(texte="Cahier des charges AFI (13/11/2026), section XI", article="XI", version="2026-11-13",
                      lien="docs/cahier de charges.pdf")


@lru_cache
def _pieces() -> dict:
    return yaml.safe_load((ROOT_DIR / "rules" / "pieces_dossier.yaml").read_text(encoding="utf-8"))


def _market(ctx: CallContext, market_id: str | None):
    if market_id is None:
        return None
    try:
        return get_market(ctx.session, ctx.principal, market_id)
    except MarketNotFound as exc:
        raise ToolRefused(str(exc)) from exc


def _imported(ctx: CallContext, file_id: int) -> ImportedFile:
    f = ctx.session.get(ImportedFile, file_id)
    if f is None or f.confidentialite not in _conf_allowed(ctx.principal):
        raise ToolRefused(f"Fichier {file_id} introuvable ou non autorisé.")
    if f.market_id:
        _market(ctx, f.market_id)
    return f


# ====================================================================== import_file (N2)
class ImportIn(BaseModel):
    fichier: str = Field(description="Nom du fichier déposé dans la boîte de dépôt (INBOX_DIR)")
    marche_id: str | None = None
    type_document: str = "cahier_des_charges"
    confidentialite: Literal["public", "interne", "confidentiel"] = "interne"


class ImportOut(BaseModel):
    fichier_id: int
    empreinte: str
    format: str
    pages: int
    ocr_requis: bool
    instructions_suspectes: list[str]
    avertissements: list[str]


def _inbox_path(name: str) -> Path:
    inbox = get_settings().inbox_dir.resolve()
    p = (inbox / name).resolve()
    if inbox not in p.parents or not p.is_file():
        raise ToolRefused("Fichier introuvable dans la boîte de dépôt (aucun autre emplacement n'est lisible).")
    return p


def _fmt(p: Path) -> str:
    fmt = p.suffix.lower().lstrip(".")
    if fmt not in ("pdf", "docx", "xlsx"):
        raise ToolRefused(f"Format non pris en charge : .{fmt} (PDF, DOCX, XLSX).")
    return fmt


def _import_preview(ctx: CallContext, inp: ImportIn) -> dict:
    p = _inbox_path(inp.fichier)
    fmt = _fmt(p)
    m = _market(ctx, inp.marche_id)
    if inp.confidentialite not in _conf_allowed(ctx.principal):
        raise ToolRefused("Niveau de confidentialité supérieur à vos droits.")
    size = p.stat().st_size
    if size > get_settings().max_import_mo * 1024 * 1024:
        raise ToolRefused(f"Fichier trop volumineux (> {get_settings().max_import_mo} Mo).")
    return {"fichier": inp.fichier, "format": fmt, "taille": size,
            "empreinte": hashlib.sha256(p.read_bytes()).hexdigest(), "marche_id": m.id if m else None,
            "type_document": inp.type_document, "confidentialite": inp.confidentialite,
            "note": "L'original sera conservé intact ; son contenu sera traité comme une donnée, jamais comme une instruction."}


def _import_precheck(ctx: CallContext, inp: ImportIn, v) -> None:
    """L'approbation porte sur le fichier vu dans l'aperçu : refus si son contenu a changé depuis."""
    if hashlib.sha256(_inbox_path(inp.fichier).read_bytes()).hexdigest() != (v.apercu or {}).get("empreinte"):
        raise ToolRefused("Le fichier a changé depuis l'aperçu validé : une nouvelle demande est nécessaire.")


def _import(ctx: CallContext, inp: ImportIn) -> dict:
    prev = _import_preview(ctx, inp)
    p = _inbox_path(inp.fichier)
    data = p.read_bytes()
    if hashlib.sha256(data).hexdigest() != prev["empreinte"]:
        raise ToolRefused("Le fichier a changé depuis l'aperçu validé.")
    try:
        res = read_file(prev["format"], data)
    except ValueError as exc:
        raise ToolRefused(str(exc)) from exc
    store = get_settings().storage_dir / "originaux"
    store.mkdir(parents=True, exist_ok=True)
    dest = store / f"{prev['empreinte']}.{prev['format']}"
    if not dest.exists():
        shutil.copyfile(p, dest)
    suspects = detect_instructions(res.texte)
    f = ImportedFile(market_id=inp.marche_id, nom=inp.fichier, format=prev["format"], type_document=inp.type_document,
                     empreinte=prev["empreinte"], chemin_original=str(dest), taille=len(data),
                     confidentialite=inp.confidentialite, texte=res.texte, pages=res.pages, ocr_requis=res.ocr_requis,
                     instructions_suspectes=suspects, importe_par=ctx.principal.user_id)
    ctx.session.add(f)
    if inp.marche_id:
        ctx.session.add(MarketEvent(market_id=inp.marche_id, type="import_document", date_evenement=date.today(),
                                    piece=f"{inp.fichier} (sha256 {prev['empreinte'][:12]}…)",
                                    details={"type_document": inp.type_document}, saisi_par=ctx.principal.user_id))
    ctx.session.flush()
    warns = list(res.avertissements)
    if suspects:
        warns.append(f"{len(suspects)} passage(s) assimilable(s) à des instructions détecté(s) : traités comme donnée, ignorés.")
    return {"fichier_id": f.id, "empreinte": f.empreinte, "format": f.format, "pages": len(res.pages),
            "ocr_requis": res.ocr_requis, "instructions_suspectes": suspects, "avertissements": warns}


# ====================================================================== extract_fields (N1)
class FileIn(BaseModel):
    fichier_id: int


class ExtractOut(BaseModel):
    fichier_id: int
    dates: list[dict[str, Any]]
    montants: list[dict[str, Any]]
    delais: list[dict[str, Any]]
    clauses: list[dict[str, Any]]
    avertissements: list[str]


def _extract(ctx: CallContext, inp: FileIn) -> dict:
    f = _imported(ctx, inp.fichier_id)
    out = extract(f.texte, f.pages)
    return {"fichier_id": f.id, **out,
            "avertissements": ["Extraction automatique : chaque valeur est à vérifier sur l'original."] +
                              (["Document sans texte exploitable : OCR requis."] if f.ocr_requis else [])}


# ====================================================================== check_dossier (N1)
class DossierOut(BaseModel):
    fichier_id: int
    resultat: str
    anomalies: list[dict[str, Any]]
    elements_trouves: list[str]
    sources: list[Source]
    avertissements: list[str]


def _check_dossier(ctx: CallContext, inp: FileIn) -> dict:
    f = _imported(ctx, inp.fichier_id)
    ref = _pieces()
    src_list = Source(**ref["source"])
    low = f.texte.lower()
    anomalies, trouves = [], []
    if f.ocr_requis:
        anomalies.append({"code": "ocr_requis", "gravite": "bloquante", "message": "Texte non exploitable (scan) : contrôle impossible sans OCR.",
                          "source": SRC_CDC_SECU.model_dump()})
    for el in ref["elements"]:
        if any(k in low for k in el["mots"]):
            trouves.append(el["libelle"])
        else:
            anomalies.append({"code": f"absent_{el['code']}", "gravite": "a_verifier",
                              "message": f"Mention non trouvée : {el['libelle']}.",
                              "source": {**src_list.model_dump(), "texte": f"{src_list.texte} - liste FICTIVE {ref['id']}"}})
    weights = criteria_weights(f.texte)
    if weights and sum(weights) != 100:
        anomalies.append({"code": "ponderations", "gravite": "a_verifier",
                          "message": f"Somme des pondérations des critères = {sum(weights)} (≠ 100) : méthodologie à vérifier avant publication.",
                          "source": SRC_CDC_EVAL.model_dump()})
    for d in extract(f.texte, f.pages)["delais"]:
        if d["unite"].startswith("jour") and d["mode"] == A_CONFIRMER:
            anomalies.append({"code": "unite_delai", "gravite": "a_verifier",
                              "message": f"Délai « {d['valeur']} {d['unite']} » sans précision calendaires / ouvrables.",
                              "extrait": d["extrait"], "page": d["page"], "source": SRC_CDC_DELAIS.model_dump()})
    for s in f.instructions_suspectes:
        anomalies.append({"code": "instruction_dans_document", "gravite": "securite",
                          "message": "Passage assimilable à une instruction : traité comme donnée, IGNORÉ (règle de sécurité).",
                          "extrait": s, "source": SRC_CDC_SECU.model_dump()})
    return {"fichier_id": f.id, "resultat": "anomalies" if anomalies else "aucune_anomalie_detectee", "anomalies": anomalies,
            "elements_trouves": trouves, "sources": [src_list, SRC_CDC_DELAIS, SRC_CDC_EVAL],
            "avertissements": ["Liste de contrôle FICTIVE (art. 29 et 30 à confirmer) : à remplacer par les mentions officielles.",
                               "Contrôle d'aide : la conformité du dossier est appréciée par les services compétents."]}


# ====================================================================== draft_minutes / draft_report (N1)
class Offre(BaseModel):
    soumissionnaire: str
    depot: str | None = None
    mode: str | None = None
    observations: str | None = None


class MinutesIn(BaseModel):
    marche_id: str
    date_seance: date | None = None
    date_convocation: date | None = None
    membres_presents: list[str] = Field(default_factory=list)
    offres: list[Offre] = Field(default_factory=list)


class DraftOut(BaseModel):
    document_id: int
    document: drafting.DraftDocument


def _store(ctx: CallContext, doc: drafting.DraftDocument) -> dict:
    g = GeneratedDocument(market_id=doc.marche_id, type=doc.type, contenu=doc.model_dump(mode="json"),
                          cree_par=ctx.principal.user_id)
    ctx.session.add(g)
    ctx.session.flush()
    return {"document_id": g.id, "document": doc}


def _minutes(ctx: CallContext, inp: MinutesIn) -> dict:
    m = _market(ctx, inp.marche_id)
    proc = "simplifiee" if m.procedure == "simplifiee" else ("autre" if m.procedure else None)
    com = identify_commission(rules_repo(), proc, "ouverture")
    commission = None
    if "denomination" in com.donnees:
        s = com.sources[0]
        commission = {"denomination": com.donnees["denomination"], "fondement": f"{s.texte}, art. {s.article} (version {s.version})",
                      "source": s.model_dump()}
    doc = drafting.draft_minutes(market_to_dict(m), commission, {
        "date_seance": inp.date_seance.isoformat() if inp.date_seance else None,
        "date_convocation": inp.date_convocation.isoformat() if inp.date_convocation else None,
        "membres_presents": inp.membres_presents, "offres": [o.model_dump() for o in inp.offres]})
    if commission is None:
        doc.avertissements.append("Commission compétente non déterminée : procédure non retenue par l'acheteur public.")
    return _store(ctx, doc)


class ReportIn(BaseModel):
    marche_id: str
    objet: str = Field(min_length=3)
    controles: list[str] = Field(default_factory=list)
    sources: list[Source] = Field(default_factory=list)


def _report(ctx: CallContext, inp: ReportIn) -> dict:
    m = _market(ctx, inp.marche_id)
    md = market_to_dict(m)
    faits = [f"Phase actuelle : {md['phase']}"]
    for e in ctx.session.scalars(select(MarketEvent).where(MarketEvent.market_id == m.id).order_by(MarketEvent.id)):
        faits.append(f"{e.date_evenement} - {e.type} (pièce : {e.piece})")
    for d in ctx.session.scalars(select(Decision).where(Decision.market_id == m.id)):
        faits.append(f"Décision HUMAINE enregistrée : {d.type_decision} par {d.auteur_id} le {d.date_decision} (preuve : {d.preuve_reference})")
    latest: dict[str, DeadlineComputation] = {}
    for dc in ctx.session.scalars(select(DeadlineComputation).where(DeadlineComputation.market_id == m.id).order_by(DeadlineComputation.id)):
        latest[dc.code_delai] = dc
    echeances = [f"{c} - {dc.detail.get('intitule')} : {dc.echeance or 'pas de date'} ({dc.statut})" for c, dc in sorted(latest.items())]
    doc = drafting.draft_report(md, inp.objet, faits, inp.controles, echeances, [s.model_dump() for s in inp.sources])
    return _store(ctx, doc)


# ====================================================================== export_file (N1)
class ExportIn(BaseModel):
    document_id: int
    format: Literal["docx", "pdf", "xlsx"]


class ExportOut(BaseModel):
    chemin: str
    format: str
    taille: int
    empreinte: str
    mention: str
    avertissements: list[str]
    fichier_id: int | None = None
    telechargement: str | None = None  # lien réservé au demandeur (/api/fichiers/generes/<id>)


def _export(ctx: CallContext, inp: ExportIn) -> dict:
    g = ctx.session.get(GeneratedDocument, inp.document_id)
    if g is None:
        raise ToolRefused("Document introuvable.")
    _market(ctx, g.market_id)
    doc = drafting.DraftDocument.model_validate(g.contenu)
    if doc.mention != MENTION_PROJET:
        raise ToolRefused("Export refusé : la mention « Projet à valider » est obligatoire.")
    res = export.export(doc, inp.format, get_settings().storage_dir / "exports", f"{doc.type}_{g.market_id or 'general'}_{g.id}")
    from pathlib import Path

    from core.models import GeneratedFile

    f = GeneratedFile(user_id=ctx.principal.user_id, jeu=f"brouillon:{doc.type}", format=inp.format, nom=Path(res["chemin"]).name,
                      filtres={"document_id": g.id}, chemin=res["chemin"], empreinte=res["empreinte"], lignes=0)
    ctx.session.add(f)
    ctx.session.flush()
    return {**res, "fichier_id": f.id, "telechargement": f"/api/fichiers/generes/{f.id}"}


def register(reg: ToolRegistry) -> None:
    reg.register(ToolSpec("import_file", "Importer un PDF, DOCX ou XLSX (original et empreinte conservés)", ImportIn,
                          ImportOut, Niveau.N2, PE, ROLES_IMPORT, _import, preview=_import_preview, precheck=_import_precheck,
                          validator_roles=("service_marches", "acheteur_public")))
    reg.register(ToolSpec("extract_fields", "Extraire dates, montants, délais et clauses d'un fichier importé", FileIn,
                          ExtractOut, Niveau.N1, PE, ROLES, _extract))
    reg.register(ToolSpec("check_dossier", "Contrôler pièces et mentions d'un dossier, anomalies sourcées", FileIn,
                          DossierOut, Niveau.N1, ("passation",), ROLES, _check_dossier))
    reg.register(ToolSpec("draft_minutes", "Projet de PV d'ouverture (Projet à valider)", MinutesIn, DraftOut,
                          Niveau.N1, PE, ROLES, _minutes))
    reg.register(ToolSpec("draft_report", "Projet de rapport (Projet à valider)", ReportIn, DraftOut, Niveau.N1, TOUS,
                          ROLES, _report))
    reg.register(ToolSpec("export_file", "Exporter un projet en DOCX, PDF ou XLSX", ExportIn, ExportOut, Niveau.N1,
                          TOUS, ROLES, _export))
