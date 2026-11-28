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


def to_pdf(doc: DraftDocument) -> tuple[bytes, list[str]]:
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
