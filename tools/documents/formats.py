"""Lecture des fichiers administratifs courants, type reconnu par le CONTENU (jamais par l'extension seule).

Formats : PDF, DOCX, XLSX, XLS, ODT, ODS, CSV, TXT, HTML, RTF. Images et PDF scannés : reconnus, « OCR requis »
(interface `readers.OcrEngine`). DOC ancien (Word 97) : refusé avec consigne (LibreOffice absent).
Sécurité : macros refusées, archives ZIP bornées (anti « zip bomb »), tableaux bornés.
Le contenu lu est une DONNÉE, jamais une instruction (`security/untrusted.py`).
"""

import csv
import html
import io
import re
import zipfile
from dataclasses import dataclass, field
from html.parser import HTMLParser
from xml.etree import ElementTree as ET

from tools.documents.readers import _md_table, read_docx, read_pdf

MAX_ZIP_TOTAL = 200 * 1024 * 1024       # taille décompressée maximale d'un DOCX / XLSX / ODS
MAX_ZIP_RATIO = 100                     # taux de compression suspect
MAX_LIGNES = 100_000                    # lignes lues par feuille
MAX_COLONNES = 200


class FormatError(ValueError):
    """Fichier refusé : format non pris en charge, piégé ou illisible (message destiné à l'utilisateur)."""


@dataclass
class Tableau:
    nom: str
    entetes: list[str]
    lignes: list[list[str]]


@dataclass
class Lecture:
    format: str
    texte: str
    pages: list[dict] = field(default_factory=list)
    tableaux: list[Tableau] = field(default_factory=list)
    ocr_requis: bool = False
    avertissements: list[str] = field(default_factory=list)


# ---------------------------------------------------------------- détection du type réel
def _zip_check(data: bytes, max_total: int | None = None) -> zipfile.ZipFile:
    try:
        z = zipfile.ZipFile(io.BytesIO(data))
    except zipfile.BadZipFile as exc:
        raise FormatError("Archive ZIP illisible.") from exc
    limite = max_total or MAX_ZIP_TOTAL
    total = sum(i.file_size for i in z.infolist())
    if total > limite or (len(data) and total / len(data) > MAX_ZIP_RATIO and total > 10 * 1024 * 1024):
        raise FormatError("Fichier refusé : contenu décompressé anormalement volumineux (archive piégée ?).")
    return z


def detect(data: bytes, nom: str = "") -> str:
    ext = nom.lower().rsplit(".", 1)[-1] if "." in nom else ""
    if data.startswith(b"%PDF"):
        return "pdf"
    if data.startswith(b"PK"):
        z = _zip_check(data)
        names = set(z.namelist())
        if any(n.endswith("vbaProject.bin") for n in names):
            raise FormatError("Fichier refusé : il contient des macros (.xlsm / .docm). Enregistrez-le sans macros.")
        if "word/document.xml" in names:
            return "docx"
        if "xl/workbook.xml" in names:
            return "xlsx"
        if "mimetype" in names:
            mt = z.read("mimetype").decode("ascii", "ignore")
            if mt.endswith("opendocument.text"):
                return "odt"
            if mt.endswith("opendocument.spreadsheet"):
                return "ods"
        raise FormatError("Archive non prise en charge (formats acceptés : DOCX, XLSX, ODT, ODS).")
    if data.startswith(b"\xd0\xcf\x11\xe0"):  # conteneur OLE : XLS ou DOC anciens
        try:
            import xlrd

            xlrd.open_workbook(file_contents=data, on_demand=True)
            return "xls"
        except Exception:
            raise FormatError("Ancien document Word (.doc) : enregistrez-le en DOCX ou en PDF puis réimportez-le.")
    if data[:8] == b"\x89PNG\r\n\x1a\n" or data[:3] == b"\xff\xd8\xff" or data[:4] in (b"II*\x00", b"MM\x00*"):
        return "image"
    if data.lstrip()[:5] == b"{\\rtf":
        return "rtf"
    head = data[:4096].lower()
    if b"<html" in head or b"<!doctype html" in head:
        return "html"
    if ext in ("csv", "tsv") or _looks_like_csv(data):
        return "csv"
    if b"\x00" in data[:4096]:
        raise FormatError("Fichier binaire non pris en charge.")
    return "txt"


def _looks_like_csv(data: bytes) -> bool:
    lines = decode_text(data[:20000])[0].splitlines()[:10]
    if len(lines) < 2:
        return False
    for sep in (";", ",", "\t"):
        counts = {ln.count(sep) for ln in lines if ln.strip()}
        if len(counts) == 1 and counts.pop() >= 1:
            return True
    return False


# ---------------------------------------------------------------- texte : encodage (arabe Windows compris)
def decode_text(data: bytes) -> tuple[str, str]:
    for enc in ("utf-8-sig",):
        try:
            return data.decode(enc), "utf-8"
        except UnicodeDecodeError:
            pass
    ar = data.decode("cp1256", "replace")
    arabic = sum(1 for c in ar if "\u0600" <= c <= "\u06ff")
    letters = sum(1 for c in ar if c.isalpha()) or 1
    if arabic / letters > 0.2:
        return ar, "windows-1256 (arabe)"
    return data.decode("cp1252", "replace"), "windows-1252"


# ---------------------------------------------------------------- lecteurs
def _table_from_rows(nom: str, rows: list[list[str]], warns: list[str]) -> Tableau | None:
    rows = [[("" if v is None else str(v)).strip() for v in r][:MAX_COLONNES] for r in rows]
    rows = [r for r in rows if any(r)]
    if not rows:
        return None
    if len(rows) > MAX_LIGNES:
        warns.append(f"Feuille « {nom} » : {len(rows)} lignes, seules les {MAX_LIGNES} premières sont lues.")
        rows = rows[:MAX_LIGNES]
    width = max(len(r) for r in rows)
    rows = [r + [""] * (width - len(r)) for r in rows]
    head = [h or f"colonne_{i + 1}" for i, h in enumerate(rows[0])]
    return Tableau(nom, head, rows[1:])


def _sheets_result(fmt: str, sheets: list[tuple[str, list[list[str]]]]) -> Lecture:
    warns: list[str] = []
    tabs = [t for nom, rows in sheets if (t := _table_from_rows(nom, rows, warns))]
    pages = [{"page": i + 1, "feuille": t.nom, "texte": f"## Feuille {t.nom}\n" + _md_table([t.entetes] + t.lignes[:500])}
             for i, t in enumerate(tabs)]
    return Lecture(fmt, "\n\n".join(p["texte"] for p in pages), pages, tabs, avertissements=warns)


def read_csv(data: bytes) -> Lecture:
    text, enc = decode_text(data)
    sample = text[:20000]
    try:
        dialect = csv.Sniffer().sniff(sample, delimiters=";,\t|")
        sep = dialect.delimiter
    except csv.Error:
        sep = ";" if sample.count(";") > sample.count(",") else ","
    rows = list(csv.reader(io.StringIO(text), delimiter=sep))
    out = _sheets_result("csv", [("CSV", rows)])
    out.avertissements.insert(0, f"Encodage détecté : {enc} ; séparateur « {sep} ».")
    return out


def read_xlsx_full(data: bytes) -> Lecture:
    from openpyxl import load_workbook

    _zip_check(data)
    wb = load_workbook(io.BytesIO(data), read_only=True, data_only=True)
    return _sheets_result("xlsx", [(ws.title, [list(r) for r in ws.iter_rows(values_only=True)]) for ws in wb.worksheets])


def read_xls(data: bytes) -> Lecture:
    import xlrd

    wb = xlrd.open_workbook(file_contents=data)
    sheets = []
    for sh in wb.sheets():
        rows = []
        for i in range(min(sh.nrows, MAX_LIGNES + 1)):
            row = []
            for c in sh.row(i):
                if c.ctype == xlrd.XL_CELL_DATE:
                    try:
                        row.append(xlrd.xldate.xldate_as_datetime(c.value, wb.datemode).date().isoformat())
                    except Exception:
                        row.append(str(c.value))
                elif c.ctype == xlrd.XL_CELL_NUMBER and float(c.value).is_integer():
                    row.append(str(int(c.value)))
                else:
                    row.append(str(c.value))
            rows.append(row)
        sheets.append((sh.name, rows))
    return _sheets_result("xls", sheets)


_ODF = {"table": "urn:oasis:names:tc:opendocument:xmlns:table:1.0", "text": "urn:oasis:names:tc:opendocument:xmlns:text:1.0",
        "office": "urn:oasis:names:tc:opendocument:xmlns:office:1.0"}


def _odf_text(el) -> str:
    return " ".join(" ".join(t for t in el.itertext()).split())


def read_ods(data: bytes) -> Lecture:
    root = ET.fromstring(_zip_check(data).read("content.xml"))
    sheets = []
    for tb in root.iter(f"{{{_ODF['table']}}}table"):
        rows = []
        for tr in tb.iter(f"{{{_ODF['table']}}}table-row"):
            rep_r = int(tr.get(f"{{{_ODF['table']}}}number-rows-repeated", "1"))
            row = []
            for tc in tr:
                if not tc.tag.endswith(("table-cell", "covered-table-cell")):
                    continue
                rep = min(int(tc.get(f"{{{_ODF['table']}}}number-columns-repeated", "1")), MAX_COLONNES)
                row += [_odf_text(tc)] * rep
            while row and not row[-1]:
                row.pop()
            if row:
                rows += [row] * min(rep_r, 1 if not any(row) else rep_r)
            if len(rows) > MAX_LIGNES:
                break
        sheets.append((tb.get(f"{{{_ODF['table']}}}name", "Feuille"), rows))
    return _sheets_result("ods", sheets)


def read_odt(data: bytes) -> Lecture:
    root = ET.fromstring(_zip_check(data).read("content.xml"))
    body = root.find(f"{{{_ODF['office']}}}body")
    blocks, tabs, warns = [], [], []
    for el in body.iter():
        tag = el.tag.rsplit("}", 1)[-1]
        if tag == "h":
            blocks.append("## " + _odf_text(el))
        elif tag == "p":
            t = _odf_text(el)
            if t:
                blocks.append(t)
        elif tag == "table":
            rows = [[_odf_text(c) for c in r if c.tag.endswith("table-cell")] for r in el.iter(f"{{{_ODF['table']}}}table-row")]
            t = _table_from_rows(el.get(f"{{{_ODF['table']}}}name", "Tableau"), rows, warns)
            if t:
                tabs.append(t)
                blocks.append(_md_table([t.entetes] + t.lignes))
    texte = "\n\n".join(dict.fromkeys(blocks))  # paragraphes de cellules lus deux fois : dédoublonnés
    return Lecture("odt", texte, [{"page": 1, "texte": texte}], tabs, avertissements=warns)


class _HTMLText(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts, self.skip, self.rows, self.row, self.tables = [], 0, [], None, []

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style"):
            self.skip += 1
        elif tag == "tr":
            self.row = []
        elif tag in ("td", "th") and self.row is not None:
            self.row.append("")
            self.parts.append(" ")
        elif tag in ("p", "br", "div", "li", "h1", "h2", "h3"):
            self.parts.append("\n")

    def handle_endtag(self, tag):
        if tag in ("script", "style"):
            self.skip -= 1
        elif tag == "tr" and self.row is not None:
            self.rows.append(self.row)
            self.row = None
            self.parts.append("\n")
        elif tag == "table" and self.rows:
            self.tables.append(self.rows)
            self.rows = []

    def handle_data(self, d):
        if self.skip:
            return
        if self.row is not None and self.row:
            self.row[-1] = (self.row[-1] + " " + d.strip()).strip()
        self.parts.append(d)


def read_html(data: bytes) -> Lecture:
    p = _HTMLText()
    p.feed(decode_text(data)[0])
    texte = re.sub(r"\n\s*\n+", "\n\n", html.unescape("".join(p.parts))).strip()
    warns: list[str] = []
    tabs = [t for i, rows in enumerate(p.tables) if (t := _table_from_rows(f"Tableau {i + 1}", rows, warns))]
    return Lecture("html", texte, [{"page": 1, "texte": texte}], tabs, avertissements=warns)


def read_rtf(data: bytes) -> Lecture:
    t = decode_text(data)[0]
    t = re.sub(r"\{\\(?:fonttbl|colortbl|stylesheet|info)(?:[^{}]|\{[^{}]*\})*\}", "", t)  # tables d'en-tête
    t = re.sub(r"\\'([0-9a-f]{2})", lambda m: bytes([int(m.group(1), 16)]).decode("cp1252", "replace"), t)
    t = re.sub(r"\\par[d]?\b", "\n", t)
    t = re.sub(r"\{\\\*[^{}]*\}|\\[a-z]+-?\d* ?|[{}]", "", t)
    texte = re.sub(r"[ \t]+", " ", t).strip()
    return Lecture("rtf", texte, [{"page": 1, "texte": texte}],
                   avertissements=["RTF lu en texte simple (mise en forme ignorée)."])


def read_any(data: bytes, nom: str = "") -> Lecture:
    fmt = detect(data, nom)
    if fmt == "pdf":
        r = read_pdf(data)
        return Lecture("pdf", r.texte, r.pages, ocr_requis=r.ocr_requis, avertissements=r.avertissements)
    if fmt == "docx":
        _zip_check(data)
        r = read_docx(data)
        return Lecture("docx", r.texte, r.pages, avertissements=r.avertissements)
    if fmt == "image":
        return Lecture("image", "", [], ocr_requis=True,
                       avertissements=["Image : texte non lisible sans OCR (non activé dans le core)."])
    readers = {"xlsx": read_xlsx_full, "xls": read_xls, "ods": read_ods, "odt": read_odt, "csv": read_csv,
               "html": read_html, "rtf": read_rtf}
    if fmt in readers:
        return readers[fmt](data)
    texte, enc = decode_text(data)
    return Lecture("txt", texte, [{"page": 1, "texte": texte}], avertissements=[f"Encodage détecté : {enc}."])
