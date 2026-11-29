"""Fabrique de fichiers de test (tous FICTIFS) pour les formats administratifs."""

import io
import zipfile


def csv_arabe_cp1256() -> bytes:
    return "الموضوع;الكلفة;الولاية\nأشغال تهيئة FICTIF;400;تونس\nدراسة FICTIF;80;صفاقس\n".encode("cp1256")


def csv_virgule_utf8() -> bytes:
    return "objet,montant,phase\nTravaux FICTIF,350000,preparation\nEtudes FICTIF,150000,evaluation\n".encode("utf-8")


def _odf(mimetype: str, body: str) -> bytes:
    content = ('<?xml version="1.0" encoding="UTF-8"?><office:document-content '
               'xmlns:office="urn:oasis:names:tc:opendocument:xmlns:office:1.0" '
               'xmlns:table="urn:oasis:names:tc:opendocument:xmlns:table:1.0" '
               'xmlns:text="urn:oasis:names:tc:opendocument:xmlns:text:1.0"><office:body>' + body +
               '</office:body></office:document-content>')
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("mimetype", mimetype)
        z.writestr("content.xml", content)
    return buf.getvalue()


def ods() -> bytes:
    cell = lambda v: f"<table:table-cell><text:p>{v}</text:p></table:table-cell>"  # noqa: E731
    rows = "".join(f"<table:table-row>{''.join(cell(v) for v in r)}</table:table-row>"
                   for r in (["objet", "montant"], ["Travaux FICTIF", "400"], ["Etude FICTIVE", "80"]))
    return _odf("application/vnd.oasis.opendocument.spreadsheet",
                f'<office:spreadsheet><table:table table:name="Plan">{rows}</table:table></office:spreadsheet>')


def odt() -> bytes:
    return _odf("application/vnd.oasis.opendocument.text",
                "<office:text><text:h>Article 1 FICTIF</text:h><text:p>Le délai d'exécution est de 120 jours.</text:p>"
                "</office:text>")


def html_doc() -> bytes:
    return ("<html><head><style>p{}</style><script>alert(1)</script></head><body><h1>Avis FICTIF</h1>"
            "<p>Date limite : 23/11/2026</p><table><tr><th>Lot</th><th>Montant</th></tr>"
            "<tr><td>1</td><td>400</td></tr></table></body></html>").encode()


def rtf_doc() -> bytes:
    return rb"{\rtf1\ansi{\fonttbl{\f0 Arial;}}\f0 Note FICTIVE\par D\'e9lai : 30 jours\par}"


def png() -> bytes:
    return b"\x89PNG\r\n\x1a\n" + b"\x00" * 64


def xlsm_macro() -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("xl/workbook.xml", "<workbook/>")
        z.writestr("xl/vbaProject.bin", "MACRO")
    return buf.getvalue()


def zip_bomb() -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("word/document.xml", "0" * (3 * 1024 * 1024))  # testé avec un seuil abaissé
    return buf.getvalue()


def doc_ole() -> bytes:
    return b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1" + b"\x00" * 512
