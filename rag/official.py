"""Lecture des textes officiels (PDF du JORT, FAQ ONMP en JSON) pour l'ingestion.

PDF d'articles (`format: pdf_articles`) :
- l'extrait du JORT contient d'autres textes : le document est délimité par `extraction.debut` / `extraction.fin`
  (expressions régulières, espaces souples) ;
- les en-têtes de page du JORT sont retirés ; la page PDF de début de chaque article est conservée ;
- un article commence par « Article premier », « Art. N - », « Art. N. - » ou « Art. N <Majuscule> » en début de
  ligne, et SEULEMENT si N suit le numéro précédent : un article cité dans le texte n'ouvre pas de passage ;
- les intitulés de titre / chapitre / section placés entre deux articles sont écartés du texte de l'article.
  Ils ne sont PAS utilisés comme contexte : leur repérage dans le JORT est trop irrégulier (vérifié) et un
  rattachement erroné serait trompeur.
"""

import io
import json
import re
from pathlib import Path

from rag.chunking import RawChunk, _split_long

JORT_HEADER = re.compile(r"Journal\s+Officiel\s+de\s+la\s+R[ée]publique\s+Tunisienne", re.IGNORECASE)
MARKER = re.compile(r"^\s*(?:Article|Art\.)\s*(premier|\d+)\s*(?:\.\s*)?(?:[-–]|(?=[A-ZÉÈÀÂÎÔÛ«]))")
HEADING = re.compile(r"^\s*(TITRE\s+[IVXLC]+|CHAPITRE\s+[IVXLC\d]+|Sous[\s-]*section\s+\d+|Section\s+\d+)\b.*$", re.IGNORECASE)


class ExtractionError(ValueError):
    pass


def _flex(pattern: str) -> re.Pattern:
    """Motif tolérant aux retours à la ligne et espaces multiples du PDF."""
    return re.compile(r"\s+".join(re.escape(w) for w in pattern.split()), re.IGNORECASE)


def pdf_articles(data: bytes, debut: str, fin: str | None) -> list[RawChunk]:
    from pypdf import PdfReader

    reader = PdfReader(io.BytesIO(data))
    lines: list[tuple[int, str]] = []
    for pno, page in enumerate(reader.pages, start=1):
        for line in (page.extract_text() or "").splitlines():
            if not JORT_HEADER.search(line):
                lines.append((pno, line.rstrip()))
    full = "\n".join(t for _, t in lines)
    m_deb = _flex(debut).search(full)
    if not m_deb:
        raise ExtractionError(f"Début du texte introuvable : « {debut} »")
    m_fin = _flex(fin).search(full, m_deb.end()) if fin else None
    if fin and not m_fin:
        raise ExtractionError(f"Fin du texte introuvable : « {fin} »")
    start_c, end_c = m_deb.start(), (m_fin.end() if m_fin else len(full))

    # repérage des lignes dans la plage
    pos, window = 0, []
    for pno, t in lines:
        if pos >= start_c and pos <= end_c:
            window.append((pno, t))
        pos += len(t) + 1

    chunks: list[RawChunk] = []
    expected = 1
    cur: dict | None = None
    preamble: list[str] = []

    def close():
        if cur:
            titre = head = f"Article {cur['num']}"
            body = "\n".join(cur["lines"]).strip()
            for piece in _split_long(head, body):
                chunks.append(RawChunk("article", titre, f"{head}\n{piece}" if not piece.startswith(head) else piece,
                                       article=str(cur["num"]), page=cur["page"]))

    pending_heading: list[str] = []
    for pno, t in window:
        mk = MARKER.match(t)
        num = None
        if mk:
            raw = mk.group(1)
            num = 1 if raw == "premier" else int(raw)
        if num is not None and num == expected:
            close()
            pending_heading = []  # intitulé de titre/chapitre/section : structure, pas texte de l'article
            cur = {"num": num, "page": pno, "lines": [t.strip()]}
            expected += 1
            continue
        hd = HEADING.match(t)
        if hd and cur is not None:
            pending_heading.append(t.strip())  # rattaché à l'article suivant
            continue
        if cur is None:
            preamble.append(t.strip())
        else:
            if pending_heading:  # faux intitulé (suite de texte) : on le remet dans l'article
                cur["lines"].extend(pending_heading)
                pending_heading = []
            cur["lines"].append(t.strip())
    close()
    if preamble:
        chunks.insert(0, RawChunk("section", "Intitulé et visas", "Intitulé et visas\n" + "\n".join(preamble)[:3000],
                                  page=window[0][0] if window else None))
    if expected == 1:
        raise ExtractionError("Aucun article détecté dans la plage délimitée.")
    return chunks


def faq_json(data: bytes) -> list[RawChunk]:
    doc = json.loads(data.decode("utf-8"))
    out = []
    for i, item in enumerate(doc.get("documents", []), start=1):
        q, a = (item.get("question") or "").strip(), (item.get("answer") or "").strip()
        if not q:
            continue
        texte = f"FAQ-{i:03d}\nالسؤال : {q}\nالجواب : {a if a else '(لا يوجد جواب)'}"
        out.append(RawChunk("qa", f"FAQ-{i:03d}", texte, page=item.get("page"),
                            qa_statut="repondue" if a else "sans_reponse"))
    return out


def read_chunks(path: Path, fmt: str, extraction: dict | None = None) -> list[RawChunk]:
    data = path.read_bytes()
    if fmt == "pdf_articles":
        extraction = extraction or {}
        return pdf_articles(data, extraction["debut"], extraction.get("fin"))
    if fmt == "faq_json":
        return faq_json(data)
    if fmt in ("docx_articles", "docx_sections"):
        from rag.collecte import _articles, _sections
        from tools.documents.readers import read_docx

        lines = [(1, line) for line in read_docx(data).texte.splitlines()]  # tableaux inclus, à leur place
        if fmt == "docx_articles":
            chunks = _articles(lines)
            if not chunks:
                raise ExtractionError("Aucun article détecté dans le DOCX.")
            return chunks
        return _sections(lines, (extraction or {}).get("titre", path.stem))
    raise ExtractionError(f"Format d'ingestion inconnu : {fmt}")
