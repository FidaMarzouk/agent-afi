"""Fabrication des fichiers exportés : XLSX, CSV, DOCX, PDF. Toujours « Projet à valider », sources et filtres
indiqués ; formules neutralisées (injection CSV / Excel : cellules commençant par = + - @)."""

import csv
import io
import re
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

from core.schemas import MENTION_PROJET

DANGEREUX = ("=", "+", "-", "@", "\t", "\r")
ARABE = re.compile(r"[\u0600-\u06ff]")
POLICES_UNICODE = [  # police TrueType couvrant l'arabe, si présente sur la machine
    "/System/Library/Fonts/Supplemental/Arial Unicode.ttf", "/Library/Fonts/Arial Unicode.ttf",
    "C:/Windows/Fonts/arial.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
]


def texte_sur(v: Any) -> str:
    s = "" if v is None else (v.isoformat() if isinstance(v, (date, datetime)) else str(v))
    return "'" + s if s.startswith(DANGEREUX) else s


def _garde(meta: dict) -> list[tuple[str, str]]:
    return [("Document", meta["titre"]), ("Mention", MENTION_PROJET), ("Généré le", meta["genere_le"]),
            ("Par", meta["par"]), ("Jeu de données", meta["jeu"]), ("Filtres", meta["filtres"] or "aucun"),
            ("Source", meta["source"]), ("Lignes", str(meta["lignes"]))] + [("Avertissement", w) for w in meta["avertissements"]]


def to_xlsx(meta: dict, colonnes: list, rows: list[dict]) -> bytes:
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill

    wb = Workbook()
    g = wb.active
    g.title = "Garde"
    g["A1"] = MENTION_PROJET.upper()
    g["A1"].font = Font(bold=True, size=14, color="C00000")
    for i, (k, v) in enumerate(_garde(meta), start=3):
        g.cell(i, 1, k).font = Font(bold=True)
        c = g.cell(i, 2, texte_sur(v))
        c.data_type = "s"
    g.column_dimensions["A"].width, g.column_dimensions["B"].width = 20, 90

    ws = wb.create_sheet("Données")
    head_fill = PatternFill("solid", fgColor="1F4E78")
    for j, col in enumerate(colonnes, start=1):
        c = ws.cell(1, j, col.libelle)
        c.font, c.fill, c.alignment = Font(bold=True, color="FFFFFF"), head_fill, Alignment(wrap_text=True, vertical="top")
    arabic = False
    for i, r in enumerate(rows, start=2):
        for j, col in enumerate(colonnes, start=1):
            v = r.get(col.cle)
            c = ws.cell(i, j)
            if col.type == "nombre" and isinstance(v, (int, float, Decimal)):
                c.value = float(v) if isinstance(v, Decimal) else v
                c.number_format = "#,##0.###"
            elif col.type == "date" and isinstance(v, (date, datetime)):
                c.value, c.number_format = v, "DD/MM/YYYY"
            else:
                c.value = texte_sur(v)
                c.data_type = "s"  # jamais interprété comme une formule
                arabic = arabic or bool(ARABE.search(c.value))
                if len(c.value) > 80:
                    c.alignment = Alignment(wrap_text=True, vertical="top")
    for j, col in enumerate(colonnes, start=1):
        width = max([len(col.libelle)] + [len(texte_sur(r.get(col.cle))) for r in rows[:200]])
        ws.column_dimensions[ws.cell(1, j).column_letter].width = min(60, max(10, width + 2))
    ws.freeze_panes = "A2"
    if rows:
        ws.auto_filter.ref = ws.dimensions
    if arabic:
        ws.sheet_view.rightToLeft = True
    anomalies = [r for r in rows if r.get("anomalies")]
    if anomalies:
        a = wb.create_sheet("Anomalies")
        a.append(["Identifiant", "Objet", "Anomalies de saisie (à corriger dans le fichier source)"])
        for r in anomalies:
            a.append([texte_sur(r.get("id")), texte_sur(r.get("objet")), texte_sur(r.get("anomalies"))])
        a.sheet_view.rightToLeft = arabic
    ws.oddFooter.center.text = g.oddFooter.center.text = MENTION_PROJET
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def to_csv(meta: dict, colonnes: list, rows: list[dict]) -> bytes:
    buf = io.StringIO()
    w = csv.writer(buf, delimiter=";")  # « ; » : ouverture directe dans Excel en français
    w.writerow([f"# {MENTION_PROJET} - {meta['titre']} - généré le {meta['genere_le']} - source : {meta['source']}"])
    w.writerow([c.libelle for c in colonnes])
    for r in rows:
        w.writerow([texte_sur(r.get(c.cle)) for c in colonnes])
    return buf.getvalue().encode("utf-8-sig")  # BOM : l'arabe s'affiche correctement dans Excel


def to_docx(meta: dict, colonnes: list, rows: list[dict]) -> bytes:
    from docx import Document
    from docx.enum.section import WD_ORIENT

    d = Document()
    sec = d.sections[0]
    sec.orientation = WD_ORIENT.LANDSCAPE
    sec.page_width, sec.page_height = sec.page_height, sec.page_width
    sec.header.paragraphs[0].text = f"{MENTION_PROJET} - {meta['titre']}"
    d.add_heading(meta["titre"], level=1)
    for k, v in _garde(meta)[1:]:
        d.add_paragraph(f"{k} : {v}")
    t = d.add_table(rows=1, cols=len(colonnes))
    t.style = "Table Grid"
    for j, c in enumerate(colonnes):
        t.rows[0].cells[j].text = c.libelle
    for r in rows[:2000]:
        cells = t.add_row().cells
        for j, c in enumerate(colonnes):
            cells[j].text = texte_sur(r.get(c.cle))[:2000]
    buf = io.BytesIO()
    d.save(buf)
    return buf.getvalue()


def to_pdf(meta: dict, colonnes: list, rows: list[dict]) -> tuple[bytes, list[str]]:
    from fpdf import FPDF

    warns: list[str] = []
    pdf = FPDF(orientation="L")
    font = next((p for p in POLICES_UNICODE if Path(p).exists()), None)
    has_ar = any(ARABE.search(texte_sur(r.get(c.cle))) for r in rows for c in colonnes)
    if font:
        pdf.add_font("U", "", font)
        fam = "U"
        try:
            pdf.set_text_shaping(True)  # liaison des lettres arabes (nécessite le paquet uharfbuzz)
        except Exception:
            if has_ar:
                warns.append("Liaison des lettres arabes indisponible dans le PDF : utiliser l'export XLSX ou DOCX.")
    else:
        fam = "helvetica"
        if has_ar:
            warns.append("Aucune police arabe trouvée : caractères arabes remplacés dans le PDF (utiliser XLSX ou DOCX).")

    def txt(s: str) -> str:
        return s if font else s.encode("latin-1", "replace").decode("latin-1")

    pdf.add_page()
    pdf.set_font(fam, size=13)
    pdf.multi_cell(0, 7, txt(f"{MENTION_PROJET.upper()} - {meta['titre']}"), new_x="LMARGIN", new_y="NEXT")
    pdf.set_font(fam, size=8)
    for k, v in _garde(meta)[2:]:
        pdf.multi_cell(0, 5, txt(f"{k} : {v}"), new_x="LMARGIN", new_y="NEXT")
    pdf.ln(2)
    from fpdf.fonts import FontFace

    widths = [4 if c.cle in ("texte", "objet", "intitule") else 1 for c in colonnes]
    with pdf.table(text_align="LEFT", line_height=4.5, col_widths=widths,
                   headings_style=FontFace(emphasis="", fill_color=(220, 230, 241))) as table:
        row = table.row()
        for c in colonnes:
            row.cell(txt(c.libelle))
        for r in rows[:1000]:
            row = table.row()
            for c in colonnes:
                row.cell(txt(texte_sur(r.get(c.cle))[:400]))
    if len(rows) > 1000:
        warns.append("PDF limité aux 1 000 premières lignes : utiliser XLSX pour la totalité.")
    return bytes(pdf.output()), warns
