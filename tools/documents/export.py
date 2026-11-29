"""Export DOCX, PDF, XLSX. La mention « Projet à valider » figure dans le titre, l'en-tête et le pied de page."""

import hashlib
import io
import re
from pathlib import Path

from core.schemas import MENTION_PROJET
from tools.documents.drafting import DraftDocument


def to_docx(doc: DraftDocument) -> bytes:
    from docx import Document
    from docx.shared import Pt, RGBColor

    d = Document()
    for sec in d.sections:
        sec.header.paragraphs[0].text = f"{MENTION_PROJET} - document généré par l'Agent IA AFI (données FICTIVES)"
        sec.footer.paragraphs[0].text = f"{MENTION_PROJET} - sans valeur avant validation et signature"
    p = d.add_paragraph()
    r = p.add_run(MENTION_PROJET.upper())
    r.bold, r.font.size, r.font.color.rgb = True, Pt(16), RGBColor(0xC0, 0x00, 0x00)
    d.add_heading(doc.titre, level=1)
    if doc.marche_id:
        d.add_paragraph(f"Marché : {doc.marche_id} - généré le {doc.date_generation.isoformat()}")
    for s in doc.sections:
        d.add_heading(s.titre, level=2)
        for para in s.paragraphes:
            d.add_paragraph(para)
        if s.tableau:
            t = d.add_table(rows=1, cols=len(s.tableau.entetes))
            t.style = "Table Grid"
            for i, h in enumerate(s.tableau.entetes):
                t.rows[0].cells[i].text = h
            for row in s.tableau.lignes:
                cells = t.add_row().cells
                for i, v in enumerate(row):
                    cells[i].text = v
    if doc.avertissements:
        d.add_heading("Avertissements", level=2)
        for w in doc.avertissements:
            d.add_paragraph(w)
    buf = io.BytesIO()
    d.save(buf)
    return buf.getvalue()


def _latin1(text: str, lost: list[str]) -> str:
    out = text.replace("’", "'").replace("«", '"').replace("»", '"').replace("…", "...").replace("–", "-").replace("→", "->")
    try:
        out.encode("latin-1")
        return out
    except UnicodeEncodeError:
        lost.append(text[:40])
        return out.encode("latin-1", "replace").decode("latin-1")


_ARABE = re.compile("[؀-ۿݐ-ݿﭐ-﷿ﹰ-﻿]")
NAVIGATEURS = [r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
               r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
               r"C:\Program Files\Google\Chrome\Application\chrome.exe",
               "/usr/bin/chromium", "/usr/bin/google-chrome", "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"]


def _navigateur() -> str | None:
    import glob
    import os

    candidats = [os.environ.get("PDF_NAVIGATEUR", "")] + NAVIGATEURS + sorted(
        glob.glob(os.path.expanduser("~/AppData/Local/ms-playwright/chromium-*/chrome-win*/chrome.exe")))
    return next((c for c in candidats if c and Path(c).exists()), None)


def _html(doc: DraftDocument) -> str:
    """Brouillon HTML autonome : chaque bloc en dir="auto" (arabe à droite, lettres liées par le moteur du navigateur)."""
    from html import escape as e

    rtl = bool(_ARABE.search(doc.titre + " ".join(s.titre for s in doc.sections)))
    parts = [f'<!doctype html><html lang="{"ar" if rtl else "fr"}" dir="{"rtl" if rtl else "ltr"}"><head><meta charset="utf-8">',
             "<style>body{font:11pt Arial,'Segoe UI',Tahoma,sans-serif;margin:18mm}h1{font-size:15pt}h2{font-size:12pt;margin-top:14px}"
             ".projet{color:#b00000;font-weight:bold;text-align:center}table{border-collapse:collapse;width:100%}"
             "td,th{border:1px solid #999;padding:3px 6px;text-align:start}</style></head><body>",
             f'<p class="projet">{e(MENTION_PROJET)} - données FICTIVES</p><h1 dir="auto">{e(doc.titre)}</h1>']
    for s in doc.sections:
        parts.append(f'<h2 dir="auto">{e(s.titre)}</h2>')
        parts += [f'<p dir="auto">{e(x)}</p>' for x in s.paragraphes]
        if s.tableau:
            parts.append("<table><tr>" + "".join(f'<th dir="auto">{e(h)}</th>' for h in s.tableau.entetes) + "</tr>")
            parts += ["<tr>" + "".join(f'<td dir="auto">{e(c)}</td>' for c in row) + "</tr>" for row in s.tableau.lignes]
            parts.append("</table>")
    parts.append(f'<p class="projet">{e(MENTION_PROJET)}</p></body></html>')
    return "".join(parts)


def _pdf_navigateur(doc: DraftDocument, delai_s: int = 40) -> bytes | None:
    """PDF par impression du brouillon HTML (navigateur local sans fenêtre, rien n'est envoyé au réseau)."""
    import subprocess
    import tempfile

    exe = _navigateur()
    if not exe:
        return None
    with tempfile.TemporaryDirectory() as d:
        src, out = Path(d) / "brouillon.html", Path(d) / "brouillon.pdf"
        src.write_text(_html(doc), encoding="utf-8")
        try:
            subprocess.run([exe, "--headless=new", "--disable-gpu", "--no-pdf-header-footer", f"--user-data-dir={d}",
                            f"--print-to-pdf={out}", src.as_uri()], timeout=delai_s, capture_output=True)
        except (subprocess.TimeoutExpired, OSError):
            return None
        return out.read_bytes() if out.exists() and out.stat().st_size > 0 else None


def to_pdf(doc: DraftDocument) -> tuple[bytes, list[str]]:
    texte = doc.titre + " ".join(s.titre + " ".join(s.paragraphes) + (" ".join(" ".join(r) for r in s.tableau.lignes) if s.tableau else "")
                                 for s in doc.sections)
    if _ARABE.search(texte):  # arabe : droite à gauche et lettres liées (fpdf2 sans moteur de mise en forme ne le fait pas)
        if (data := _pdf_navigateur(doc)) is not None:
            return data, []
    return _to_pdf_fpdf(doc)


def _to_pdf_fpdf(doc: DraftDocument) -> tuple[bytes, list[str]]:
    from fpdf import FPDF

    lost: list[str] = []

    class PDF(FPDF):
        def header(self):
            self.set_font("helvetica", "B", 9)
            self.set_text_color(192, 0, 0)
            self.cell(0, 6, _latin1(f"{MENTION_PROJET} - données FICTIVES", lost), align="C")
            self.ln(8)
            self.set_text_color(0, 0, 0)

        def footer(self):
            self.set_y(-12)
            self.set_font("helvetica", "I", 8)
            self.cell(0, 6, _latin1(f"{MENTION_PROJET} - page {self.page_no()}", lost), align="C")

    pdf = PDF()
    pdf.add_page()

    def line(text: str, h: float = 5) -> None:
        # fpdf2 laisse le curseur à droite par défaut : on revient explicitement à la marge.
        pdf.multi_cell(0, h, _latin1(text, lost), new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("helvetica", "B", 14)
    line(doc.titre, 8)
    pdf.set_font("helvetica", "", 10)
    for s in doc.sections:
        pdf.ln(2)
        pdf.set_font("helvetica", "B", 11)
        line(s.titre, 6)
        pdf.set_font("helvetica", "", 10)
        for para in s.paragraphes:
            line(para)
        if s.tableau:
            line(" | ".join(s.tableau.entetes))
            for row in s.tableau.lignes:
                line(" | ".join(row))
    warns = []
    if lost:
        warns.append("Certains caractères (ex. arabe) ne sont pas rendus dans le PDF : utiliser l'export DOCX.")
    return bytes(pdf.output()), warns


def to_xlsx(doc: DraftDocument) -> bytes:
    from openpyxl import Workbook

    wb = Workbook()
    ws = wb.active
    ws.title = "Projet"
    ws.append([MENTION_PROJET.upper()])
    ws.append([doc.titre])
    ws.append([f"Marché : {doc.marche_id or ''}", f"Généré le {doc.date_generation.isoformat()}"])
    for s in doc.sections:
        ws.append([])
        ws.append([s.titre])
        for para in s.paragraphes:
            ws.append([para])
        if s.tableau:
            ws.append(s.tableau.entetes)
            for row in s.tableau.lignes:
                ws.append(row)
    ws.oddFooter.center.text = MENTION_PROJET
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def export(doc: DraftDocument, fmt: str, out_dir: Path, basename: str) -> dict:
    warns: list[str] = []
    if fmt == "docx":
        data = to_docx(doc)
    elif fmt == "pdf":
        data, warns = to_pdf(doc)
    elif fmt == "xlsx":
        data = to_xlsx(doc)
    else:
        raise ValueError(f"Format d'export non pris en charge : {fmt}")
    out_dir.mkdir(parents=True, exist_ok=True)
    safe = re.sub(r"[^\w.-]+", "_", basename)
    path = out_dir / f"{safe}.{fmt}"
    path.write_bytes(data)
    return {"chemin": str(path), "format": fmt, "taille": len(data), "empreinte": hashlib.sha256(data).hexdigest(),
            "mention": MENTION_PROJET, "avertissements": warns}
