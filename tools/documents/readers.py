"""Lecture des fichiers importés : PDF, DOCX, XLSX. OCR : interface seulement (hors core).

Chaque lecteur renvoie le texte et une liste de pages/blocs. Les tableaux sont rendus avec leurs en-têtes
(format Markdown) pour rester lisibles par le découpage et l'extraction.
"""

import io
from dataclasses import dataclass, field
from typing import Protocol


@dataclass
class ReadResult:
    texte: str
    pages: list[dict] = field(default_factory=list)  # [{"page": n, "texte": ...}]
    ocr_requis: bool = False
    avertissements: list[str] = field(default_factory=list)


class OcrEngine(Protocol):
    """Interface OCR (arabe et français) à brancher plus tard ; renvoie le texte et un score de confiance."""

    def ocr_pdf(self, data: bytes) -> tuple[str, float]: ...


class NoOcr:
    def ocr_pdf(self, data: bytes) -> tuple[str, float]:
        raise NotImplementedError("OCR non disponible dans le core (interface prévue : tools/documents/readers.OcrEngine).")


def _md_table(rows: list[list[str]]) -> str:
    rows = [[(c or "").strip().replace("\n", " ") for c in r] for r in rows if any((c or "").strip() for c in r)]
    if not rows:
        return ""
    width = max(len(r) for r in rows)
    rows = [r + [""] * (width - len(r)) for r in rows]
    head = "| " + " | ".join(rows[0]) + " |"
    sep = "|" + "---|" * width
    return "\n".join([head, sep] + ["| " + " | ".join(r) + " |" for r in rows[1:]])


def read_pdf(data: bytes, ocr: OcrEngine | None = None) -> ReadResult:
    from pypdf import PdfReader

    reader = PdfReader(io.BytesIO(data))
    pages = [{"page": i + 1, "texte": (p.extract_text() or "").strip()} for i, p in enumerate(reader.pages)]
    texte = "\n\n".join(f"<!-- page: {p['page']} -->\n{p['texte']}" for p in pages)
    if sum(len(p["texte"]) for p in pages) < 20 * max(1, len(pages)):
        res = ReadResult(texte, pages, ocr_requis=True,
                         avertissements=["PDF sans couche texte exploitable (document scanné ?) : OCR requis, non disponible dans le core."])
        if ocr is not None:
            try:
                txt, conf = ocr.ocr_pdf(data)
                res.texte, res.ocr_requis = txt, False
                res.avertissements.append(f"Texte obtenu par OCR (confiance {conf:.0%}) : à relire.")
            except NotImplementedError as exc:
                res.avertissements.append(str(exc))
        return res
    return ReadResult(texte, pages)


def read_docx(data: bytes) -> ReadResult:
    from docx import Document
    from docx.table import Table
    from docx.text.paragraph import Paragraph

    doc = Document(io.BytesIO(data))
    blocks: list[str] = []
    for child in doc.element.body.iterchildren():
        tag = child.tag.rsplit("}", 1)[-1]
        if tag == "p":
            p = Paragraph(child, doc)
            t = p.text.strip()
            if not t:
                continue
            style = (p.style.name or "").lower() if p.style is not None else ""
            blocks.append(f"## {t}" if style.startswith("heading") or style.startswith("titre") else t)
        elif tag == "tbl":
            tbl = Table(child, doc)
            blocks.append(_md_table([[c.text for c in row.cells] for row in tbl.rows]))
    texte = "\n\n".join(b for b in blocks if b)
    return ReadResult(texte, [{"page": 1, "texte": texte}])


def read_xlsx(data: bytes) -> ReadResult:
    from openpyxl import load_workbook

    wb = load_workbook(io.BytesIO(data), read_only=True, data_only=True)
    pages = []
    for i, ws in enumerate(wb.worksheets):
        rows = [[("" if v is None else str(v)) for v in row] for row in ws.iter_rows(values_only=True)]
        pages.append({"page": i + 1, "feuille": ws.title, "texte": f"## Feuille {ws.title}\n{_md_table(rows)}"})
    return ReadResult("\n\n".join(p["texte"] for p in pages), pages)


READERS = {"pdf": read_pdf, "docx": read_docx, "xlsx": read_xlsx}
MAGIC = {"pdf": b"%PDF", "docx": b"PK", "xlsx": b"PK"}


def read_file(fmt: str, data: bytes) -> ReadResult:
    if fmt not in READERS:
        raise ValueError(f"Format non pris en charge : {fmt} (PDF, DOCX, XLSX)")
    if not data.startswith(MAGIC[fmt]):
        raise ValueError(f"Le contenu ne correspond pas à un fichier {fmt.upper()}.")
    return READERS[fmt](data)
