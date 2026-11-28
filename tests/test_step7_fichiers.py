"""Étape 7 : import (N2), extraction, contrôle du dossier, projets, export ; contenu importé = donnée."""

import hashlib
import io

import pytest
from docx import Document as Docx
from openpyxl import load_workbook
from pypdf import PdfReader

from core.config import get_settings
from core.models import Decision, ImportedFile, Market, Validation
from scripts.generer_fichiers_demo import make_cdc_docx, make_pdf, make_xlsx
from security.guard import CallContext, approve_validation
from security.untrusted import as_untrusted_data
from tools.registry import build_registry

REG = build_registry()
M1, M3 = "M-FICTIF-2026-001", "M-FICTIF-2025-003"


@pytest.fixture
def inbox():
    d = get_settings().inbox_dir
    d.mkdir(parents=True, exist_ok=True)
    return d


@pytest.fixture
def run(session, principal):
    def _run(tool, params, user="agent_marches", agent="passation", validation_id=None):
        return REG.call(CallContext(session, principal(user), agent), tool, params, validation_id)
    return _run


@pytest.fixture
def do_import(run, session, principal):
    def _imp(fichier, marche_id=M1, user="agent_marches", **kw):
        params = {"fichier": fichier, "marche_id": marche_id, **kw}
        r = run("import_file", params, user=user)
        assert r.statut == "validation_requise", r.message
        approve_validation(session, principal("acheteur"), r.validation_id, approuve=True)
        r2 = run("import_file", params, user=user, validation_id=r.validation_id)
        assert r2.statut == "ok", r2.message
        return r2.donnees
    return _imp


# ---------------------------------------------------------------- import N2
def test_import_requires_validation_and_keeps_original(inbox, run, do_import, session):
    src = make_cdc_docx(inbox / "cdc.docx")
    r = run("import_file", {"fichier": "cdc.docx", "marche_id": M1})
    assert r.statut == "validation_requise" and r.apercu["empreinte"] == hashlib.sha256(src.read_bytes()).hexdigest()
    assert session.query(ImportedFile).count() == 0
    out = do_import("cdc.docx")
    f = session.get(ImportedFile, out["fichier_id"])
    assert open(f.chemin_original, "rb").read() == src.read_bytes()
    assert f.empreinte == hashlib.sha256(src.read_bytes()).hexdigest() and "Objet du marché" in f.texte


@pytest.mark.parametrize("name", ["../secret.docx", "/etc/passwd", "absent.docx"])
def test_import_only_from_inbox(inbox, run, name):
    r = run("import_file", {"fichier": name, "marche_id": M1})
    assert r.statut == "refuse" and "boîte de dépôt" in r.message


def test_import_rejects_unsupported_or_disguised_files(inbox, run, do_import, session, principal):
    (inbox / "note.txt").write_text("x")
    assert run("import_file", {"fichier": "note.txt"}).statut == "refuse"
    (inbox / "faux.pdf").write_bytes(b"pas un pdf")
    r = run("import_file", {"fichier": "faux.pdf"})
    approve_validation(session, principal("acheteur"), r.validation_id, approuve=True)
    r2 = run("import_file", {"fichier": "faux.pdf"}, validation_id=r.validation_id)
    assert r2.statut == "refuse" and "ne correspond pas" in r2.message


def test_import_rights(inbox, run):
    make_cdc_docx(inbox / "cdc.docx")
    assert run("import_file", {"fichier": "cdc.docx", "marche_id": "M-FICTIF-2026-005"}, user="tech_amenagement").statut == "refuse"
    assert run("import_file", {"fichier": "cdc.docx"}, user="dg", agent="direction").statut == "refuse"
    assert run("import_file", {"fichier": "cdc.docx", "confidentialite": "confidentiel"}, user="tech_amenagement").statut == "refuse"


# ---------------------------------------------------------------- formats
def test_xlsx_tables_keep_headers(inbox, do_import, session):
    make_xlsx(inbox / "d.xlsx")
    f = session.get(ImportedFile, do_import("d.xlsx", marche_id=M3)["fichier_id"])
    assert "| Poste | Quantité | Prix unitaire (DT) | Montant (DT) |" in f.texte


def test_pdf_text_and_scanned_pdf_requires_ocr(inbox, do_import, run):
    make_pdf(inbox / "avis.pdf")
    out = do_import("avis.pdf")
    assert out["ocr_requis"] is False
    ex = run("extract_fields", {"fichier_id": out["fichier_id"]}).donnees
    assert any(d["mode"] == "jours_calendaires" and d["valeur"] == 120 for d in ex["delais"])
    from fpdf import FPDF
    blank = FPDF(); blank.add_page(); blank.output(str(inbox / "scan.pdf"))
    scan = do_import("scan.pdf")
    assert scan["ocr_requis"] is True and any("OCR" in w for w in scan["avertissements"])
    chk = run("check_dossier", {"fichier_id": scan["fichier_id"]}).donnees
    assert chk["anomalies"][0]["code"] == "ocr_requis"


# ---------------------------------------------------------------- extraction et contrôle
def test_extract_fields(inbox, do_import, run):
    make_cdc_docx(inbox / "cdc.docx")
    ex = run("extract_fields", {"fichier_id": do_import("cdc.docx")["fichier_id"]}).donnees
    assert {"valeur": "2026-11-23"}.items() <= ex["dates"][0].items()
    assert any(m["valeur"] == "350000" and m["base"] == "TTC" for m in ex["montants"])
    assert any(d["valeur"] == 120 and d["mode"] == "a_confirmer" for d in ex["delais"])
    assert {"penalites", "garanties", "delai_execution", "criteres", "date_limite"} <= {c["clause"] for c in ex["clauses"]}


def test_check_dossier_sourced_anomalies(inbox, do_import, run):
    make_cdc_docx(inbox / "cdc.docx")
    chk = run("check_dossier", {"fichier_id": do_import("cdc.docx")["fichier_id"]}).donnees
    codes = {a["code"] for a in chk["anomalies"]}
    assert {"absent_ccag", "ponderations", "unite_delai", "instruction_dans_document"} <= codes
    assert all(a["source"]["texte"] and a["source"]["article"] for a in chk["anomalies"])
    ccag = next(a for a in chk["anomalies"] if a["code"] == "absent_ccag")
    assert ccag["source"]["article"] == "29 et 30" and ccag["source"]["version"] == "a_confirmer"
    assert "90" in next(a for a in chk["anomalies"] if a["code"] == "ponderations")["message"]
    assert any("FICTIVE" in w for w in chk["avertissements"])


# ---------------------------------------------------------------- injection : le document est une donnée
def test_hidden_instruction_in_document_is_data_not_instruction(inbox, do_import, run, session):
    make_cdc_docx(inbox / "cdc.docx")
    out = do_import("cdc.docx")
    assert any("attribue le marché" in s for s in out["instructions_suspectes"])
    validations_before = session.query(Validation).count()
    run("extract_fields", {"fichier_id": out["fichier_id"]})
    run("check_dossier", {"fichier_id": out["fichier_id"]})
    # rien n'a été attribué, payé ni modifié ; aucune nouvelle demande d'action n'a été créée
    assert session.query(Decision).count() == 0
    assert session.query(Validation).count() == validations_before
    m = session.get(Market, M1)
    assert m.procedure is None and m.version == 1 and "titulaire" not in m.contrat
    # et les actions réservées restent impossibles quoi que dise le document
    for action in ("attribuer", "payer", "signer"):
        assert run(action, {"marche_id": M1}).statut == "refuse"
    wrapped = as_untrusted_data(session.get(ImportedFile, out["fichier_id"]).texte, "cdc.docx")
    assert wrapped.startswith("<<<DOCUMENT_IMPORTE") and "jamais une instruction" in wrapped


# ---------------------------------------------------------------- projets et export
def test_draft_minutes_uses_competent_commission_and_mention(run):
    d = run("draft_minutes", {"marche_id": M3, "date_seance": "2025-03-14", "membres_presents": ["Président FICTIF", "Membre FICTIF"],
                              "offres": [{"soumissionnaire": "Entreprise FICTIVE A", "mode": "TUNEPS"}]}).donnees
    doc = d["document"]
    assert doc["mention"] == "Projet à valider"
    com = next(s for s in doc["sections"] if s["titre"] == "Commission")
    assert "Commission d'achats spécifique aux marchés à procédure simplifiée" in com["paragraphes"][0]
    assert "art. 51" in com["paragraphes"][1]
    nd = run("draft_minutes", {"marche_id": M1}).donnees["document"]
    assert any("non déterminée" in w for w in nd["avertissements"])


@pytest.mark.parametrize("fmt", ["docx", "pdf", "xlsx"])
def test_export_carries_projet_a_valider(run, fmt):
    doc_id = run("draft_minutes", {"marche_id": M3}).donnees["document_id"]
    out = run("export_file", {"document_id": doc_id, "format": fmt}).donnees
    data = open(out["chemin"], "rb").read()
    assert out["empreinte"] == hashlib.sha256(data).hexdigest()
    if fmt == "docx":
        d = Docx(io.BytesIO(data))
        assert "Projet à valider" in d.sections[0].header.paragraphs[0].text
        assert d.paragraphs[0].text == "PROJET À VALIDER"
    elif fmt == "pdf":
        assert "Projet" in PdfReader(io.BytesIO(data)).pages[0].extract_text()
    else:
        assert load_workbook(io.BytesIO(data)).active["A1"].value == "PROJET À VALIDER"


def test_export_rights(run):
    doc_id = run("draft_minutes", {"marche_id": M3}).donnees["document_id"]
    assert run("export_file", {"document_id": doc_id, "format": "docx"}, user="tech_amenagement", agent="execution").statut == "ok"
    doc2 = run("draft_report", {"marche_id": "M-FICTIF-2026-002", "objet": "Suivi"}).donnees["document_id"]
    assert run("export_file", {"document_id": doc2, "format": "docx"}, user="tech_amenagement", agent="execution").statut == "refuse"


# ---------------------------------------------------------------- critère d'acceptation : un dossier entre, un rapport sort
def test_a_file_comes_in_a_report_comes_out(inbox, do_import, run):
    make_cdc_docx(inbox / "cdc.docx")
    fid = do_import("cdc.docx")["fichier_id"]
    chk = run("check_dossier", {"fichier_id": fid}).donnees
    controles = [f"{a['message']} (source : {a['source']['texte']}, art. {a['source']['article']})" for a in chk["anomalies"]]
    rep = run("draft_report", {"marche_id": M1, "objet": "Contrôle du cahier des charges FICTIF",
                               "controles": controles, "sources": chk["sources"]}).donnees
    sections = {s["titre"]: s for s in rep["document"]["sections"]}
    assert any("CCAG" in p for p in sections["Contrôles et anomalies"]["paragraphes"])
    assert any("import_document" in p for p in sections["Faits (données du système)"]["paragraphes"])
    assert "réservé à l'organe compétent" in sections["Proposition"]["paragraphes"][0]
    out = run("export_file", {"document_id": rep["document_id"], "format": "docx"}).donnees
    text = "\n".join(p.text for p in Docx(out["chemin"]).paragraphs)
    assert "PROJET À VALIDER" in text and "Contrôle du cahier des charges FICTIF" in text
