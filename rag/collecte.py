"""Exploitation de la collecte du portail HAICOP / ONMP (dossier `afi-scraper/data`).

Pour chaque document : contrôle de qualité du texte, puis extraction en passages, écrits en JSON relisibles dans
`data/corpus/collecte/textes/` (versionnés) ; les originaux restent dans la collecte (empreinte SHA-256 enregistrée).
Un document dont le texte extrait est faux (scan, encodage de police brouillé, codes de glyphes) n'est JAMAIS indexé.

Contrôle de qualité (`assess_quality`) :
- moins de 150 caractères par page en moyenne → scan probable (OCR requis, hors core) ;
- séquences « /i255 » ou caractères de contrôle → codes de glyphes ;
- arabe : part des mots commençant par « ال » (≈ 20 à 40 % dans un texte normal) ; un encodage brouillé produit
  « ان » à la place (constaté sur les CCAG) ;
- français : part des mots-outils (de, la, le, les, des, et…) ;
- arabe aux mots coupés (part élevée de mots d'une ou deux lettres) → « dégradé » : indexé avec avertissement.
"""

import hashlib
import io
import re
import unicodedata
from dataclasses import asdict, dataclass, field

from rag.chunking import MAX_CHARS, RawChunk
from rag.official import JORT_HEADER, ExtractionError, _flex

FR_COMMON = {"de", "la", "le", "les", "des", "et", "à", "en", "du", "est", "pour", "par", "une", "un", "dans", "au", "sur"}
AR_ORDINAUX = {"الأول": 1, "الاول": 1, "الثاني": 2, "الثالث": 3, "الرابع": 4, "الخامس": 5, "السادس": 6, "السابع": 7,
               "الثامن": 8, "التاسع": 9, "العاشر": 10}
MARKER_AR = re.compile(r"^\s*(?:الفصل|الفصـل|الفصــل)\s+(\d+|" + "|".join(AR_ORDINAUX) + r")\b")
MARKER_FR = re.compile(r"^\s*(?:Article|Art\.)\s*(premier|\d+)\s*(?:\.\s*)?(?:[-–]|(?=[A-ZÉÈÀÂÎÔÛ«]))")
SIGNATURE = re.compile(r"(?m)^\s*(?:Tunis,?\s+le\s+\d|Fait\s+à\s+Tunis|تونس\s+في\s+\d)")
JORT_AR = re.compile(r"الرائد\s+الرسمي\s+للجمهورية\s+التونسية")


# ---------------------------------------------------------------- réparations réversibles et vérifiées
# A. Police à décalage de 29 (constaté sur des PDF du JORT des années 2000) : « -RXUQDO 2IILFLHO » = « Journal
#    Officiel ». Les caractères accentués suivent une table fixe, établie sur le contexte de trois textes différents.
SHIFT = 29
SHIFT_SPECIAL = {"p": "é", "q": "è", "r": "ê", "j": "à", "k": "â", "{": "ô", "o": "ç", "v": "î", "¶": "'", "\x83": "°",
                 "†": "—", "“": "»", "–": "-"}
PUA = re.compile("[\ue000-\uf8ff]")
PRESENTATION = re.compile("[\ufb50-\ufdff\ufe70-\ufeff]")


def decode_shift(text: str) -> str:
    out = []
    for i, c in enumerate(text):
        if c == "’":  # « D », ou guillemet ouvrant devant une espace
            nxt = text[i + 1] if i + 1 < len(text) else ""
            out.append("«" if nxt in (" ", "\x03") else "D")
        elif 3 <= ord(c) <= 93 and c not in "\n ":
            out.append(chr(ord(c) + SHIFT))
        else:
            out.append(SHIFT_SPECIAL.get(c, c))
    return "".join(out)


def _ctrl_density(text: str) -> float:
    return sum(1 for c in text if ord(c) < 32 and c not in "\n\r\t") / max(1, len(text))


def _fr_common(text: str) -> float:
    w = [x.lower() for x in re.findall(r"\w+", text)]
    return sum(x in FR_COMMON for x in w) / max(1, len(w))


def repair_text(pages: list[str]) -> tuple[list[str], str | None]:
    """Applique une réparation SEULEMENT si elle rend le texte lisible ; sinon renvoie le texte d'origine."""
    text = "\n".join(pages)
    if _ctrl_density(text) > 0.02:
        fixed = [decode_shift(p) for p in pages]
        if _fr_common("\n".join(fixed)) >= 0.12 and _fr_common(text) < 0.06:
            return fixed, "décodage d'une police à décalage (29)"
    arabic = sum(1 for c in text if "\u0600" <= c <= "\u06ff" or PRESENTATION.match(c))
    if arabic and len(PRESENTATION.findall(text)) / arabic > 0.3:
        fixed = []
        for p in pages:
            p = unicodedata.normalize("NFKC", PUA.sub("", p))
            fixed.append("\n".join(" ".join(reversed(line.split())) for line in p.splitlines()))
        return fixed, "formes de présentation arabes normalisées, ordre des mots rétabli"
    return pages, None


@dataclass
class Quality:
    statut: str  # ok | degrade | scan | glyphes | encodage_brouille | vide
    langue: str
    car_par_page: float
    indicateur: float
    detail: str


@dataclass
class Extraction:
    chunks: list[RawChunk]
    mode: str  # articles | sections
    nb_articles: int = 0
    avertissements: list[str] = field(default_factory=list)


def assess_quality(pages: list[str]) -> Quality:
    text = "\n".join(pages)
    n_pages = max(1, len(pages))
    cpp = len(text.strip()) / n_pages
    letters = [c for c in text if c.isalpha()]
    if not letters:
        return Quality("scan", "?", cpp, 0.0, "aucun texte extrait : scan probable (OCR requis)")
    glyph_hits = len(re.findall(r"/i\d{2,3}|/\d{1,3}/\d{1,3}/|/[a-z]+(?:initial|medial|final|isolated)", text))
    if glyph_hits / max(1, len(text)) > 0.002 or _ctrl_density(text) > 0.02:
        return Quality("glyphes", "?", cpp, 0.0, "codes de glyphes ou police non décodée au lieu du texte")
    ar = sum(1 for c in letters if "؀" <= c <= "ۿ") / len(letters)
    if cpp < 150:
        return Quality("scan", "ar" if ar > 0.5 else "fr", cpp, 0.0, f"{cpp:.0f} caractères par page : scan probable")
    words = re.findall(r"\w+", text)
    if ar > 0.5:
        aw = [w for w in words if re.match(r"[ء-ي]", w)]
        al = sum(w.startswith("ال") for w in aw) / max(1, len(aw))
        an = sum(w.startswith("ان") for w in aw) / max(1, len(aw))
        short = sum(len(w) <= 2 for w in aw) / max(1, len(aw))
        if an > al:
            return Quality("encodage_brouille", "ar", cpp, al, f"mots en « ال » {al:.0%} < mots en « ان » {an:.0%}")
        if al < 0.08:
            return Quality("encodage_brouille", "ar", cpp, al, f"mots en « ال » : {al:.0%} seulement")
        if short > 0.35:
            return Quality("degrade", "ar", cpp, al, f"{short:.0%} de mots d'une ou deux lettres (mots coupés)")
        return Quality("ok", "ar", cpp, al, f"mots en « ال » : {al:.0%}")
    fw = [w.lower() for w in words]
    common = sum(w in FR_COMMON for w in fw) / max(1, len(fw))
    if common < 0.06:
        return Quality("encodage_brouille", "fr", cpp, common, f"mots-outils français : {common:.0%}")
    return Quality("ok", "fr", cpp, common, f"mots-outils français : {common:.0%}")


def filter_pages(pages: list[str]) -> tuple[list[str], int, Quality]:
    """Contrôle page par page : garde les pages lisibles (numérotation conservée), écarte les autres."""
    kept, dropped = [], 0
    for p in pages:
        q = assess_quality([p]) if p.strip() else None
        if q is not None and q.statut in ("ok", "degrade"):
            kept.append(p)
        else:
            kept.append("")
            dropped += 1
    good = [p for p in kept if p]
    if not good:
        return kept, dropped, assess_quality(pages)
    return kept, dropped, assess_quality(good)


def read_pdf_pages(data: bytes) -> list[str]:
    from pypdf import PdfReader

    reader = PdfReader(io.BytesIO(data))
    if reader.is_encrypted:
        reader.decrypt("")  # PDF protégé sans mot de passe d'ouverture (nécessite `cryptography`)
    return [(p.extract_text() or "") for p in reader.pages]


def _clean_lines(pages: list[str]) -> list[tuple[int, str]]:
    out = []
    for pno, t in enumerate(pages, start=1):
        for line in t.splitlines():
            if JORT_HEADER.search(line) or JORT_AR.search(line):
                continue
            out.append((pno, line.rstrip()))
    return out


def _window(lines: list[tuple[int, str]], numero: str | None, annee: str | None,
            prefixe: str | None = None) -> tuple[list[tuple[int, str]], bool]:
    """Délimite un texte dans un extrait du JORT : de sa première mention numérotée à la signature suivante."""
    if not numero:
        return lines, False
    full = "\n".join(t for _, t in lines)
    variants = {annee, prefixe, annee[2:] if annee and len(annee) == 4 else None}  # « 1995-2435 » ou « 95-2435 »
    pats = [rf"n\s*°\s*{re.escape(p)}\s*-\s*{re.escape(numero)}\b" for p in variants if p]
    pats += [rf"عدد\s*{re.escape(numero)}\s*لسنة\s*{re.escape(annee)}"] if annee else []
    starts = [m.start() for p in pats for m in [re.search(p, full)] if m]
    if not starts:
        return lines, False
    start = min(starts)
    # recule jusqu'au début de la ligne de titre (ex. « Décret n° ... »)
    start = full.rfind("\n", 0, start) + 1
    m_end = SIGNATURE.search(full, start)
    end = full.find("\n", m_end.end()) if m_end else len(full)
    end = len(full) if end < 0 else end
    pos, win = 0, []
    for pno, t in lines:
        if start <= pos <= end:
            win.append((pno, t))
        pos += len(t) + 1
    return win, True


SENTENCE = re.compile(r"(?<=[.!?؟;:])\s+")


def split_lines(lines: list[str], max_chars: int = MAX_CHARS, min_tail: int = 300) -> list[str]:
    """Regroupe des lignes en parties de taille bornée, coupées aux fins de ligne (ou de phrase pour une ligne
    trop longue), et rattache un reste trop court à la partie précédente."""
    pieces: list[str] = []
    for line in lines:
        line = line.strip()
        if not line:
            continue
        if len(line) > max_chars:
            pieces.extend(x for x in SENTENCE.split(line) if x)
        else:
            pieces.append(line)
    parts, buf = [], []
    for x in pieces:
        if buf and sum(len(y) + 1 for y in buf) + len(x) > max_chars:
            parts.append("\n".join(buf))
            buf = []
        buf.append(x)
    if buf:
        tail = "\n".join(buf)
        if parts and len(tail) < min_tail:
            parts[-1] = parts[-1] + "\n" + tail
        else:
            parts.append(tail)
    return parts


def _articles(win: list[tuple[int, str]]) -> list[RawChunk]:
    chunks: list[RawChunk] = []
    expected, cur = 1, None

    def close():
        if cur and cur["lines"]:
            head = f"Article {cur['num']}"
            parts = split_lines(cur["lines"])
            for i, part in enumerate(parts):
                suffix = f" (partie {i + 1}/{len(parts)})" if len(parts) > 1 else ""
                chunks.append(RawChunk("article", head, f"{head}{suffix}\n{part}", article=str(cur["num"]), page=cur["page"]))

    for pno, t in win:
        m = MARKER_FR.match(t) or MARKER_AR.match(t)
        num = None
        if m:
            raw = m.group(1)
            num = 1 if raw == "premier" else AR_ORDINAUX.get(raw) or (int(raw) if raw.isdigit() else None)
        if num is not None and num == expected:
            close()
            cur = {"num": num, "page": pno, "lines": [t.strip()]}
            expected += 1
        elif cur is not None:
            cur["lines"].append(t.strip())
    close()
    return chunks


def _sections(win: list[tuple[int, str]], titre: str) -> list[RawChunk]:
    by_page: dict[int, list[str]] = {}
    for pno, t in win:
        if t.strip():
            by_page.setdefault(pno, []).append(t)
    chunks, lines, page0 = [], [], None
    for pno in sorted(by_page):
        if page0 is None:
            page0 = pno
        lines.extend(by_page[pno])
        if sum(len(x) for x in lines) > MAX_CHARS:
            for part in split_lines(lines):
                chunks.append(RawChunk("section", f"{titre} (p. {page0})", f"{titre} (p. {page0})\n{part}", page=page0))
            lines, page0 = [], None
    if lines:
        for part in split_lines(lines):
            chunks.append(RawChunk("section", f"{titre} (p. {page0})", f"{titre} (p. {page0})\n{part}", page=page0))
    return chunks


def extract_pdf(pages: list[str], titre: str, numero: str | None = None, annee: str | None = None,
                prefixe: str | None = None, min_articles: int = 2) -> Extraction:
    lines = _clean_lines(pages)
    win, delimited = _window(lines, numero, annee, prefixe)
    arts = _articles(win)
    n = len({c.article for c in arts})
    warns = [] if delimited or not numero else ["Texte non délimité dans l'extrait du JORT : document entier indexé."]
    if n >= min_articles:
        return Extraction(arts, "articles", n, warns)
    return Extraction(_sections(win, titre), "sections", 0, warns)


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def chunks_to_json(chunks: list[RawChunk]) -> list[dict]:
    return [asdict(c) for c in chunks]


# ---------------------------------------------------------------- titres des textes juridiques
TYPES = [("décret-loi", r"d[ée]cret[- ]loi"), ("loi organique", r"loi organique"), ("loi", r"\bloi\b"),
         ("décret gouvernemental", r"d[ée]cret gouvernemental"), ("décret présidentiel", r"d[ée]cret pr[ée]sidentiel"),
         ("décret", r"d[ée]cret"), ("arrêté", r"arr[êe]t[ée]"), ("circulaire", r"circulaire|منشور"), ("arrêté", r"قرار"),
         ("décret", r"أمر"), ("rectificatif", r"rectificatif")]
RX_NUM = re.compile(r"n\s*°\s*(\d{2,4})\s*-\s*(\d+)", re.IGNORECASE)
RX_NUM_AR = re.compile(r"عدد\s*(\d+)\s*لسنة\s*(\d{4})")


def parse_title(title: str) -> dict:
    low = title.lower()
    typ = next((t for t, rx in TYPES if re.search(rx, low)), "texte")
    m = RX_NUM.search(title)
    numero = annee = prefixe = None
    if m:
        a, n = m.group(1), m.group(2)
        annee = a if len(a) == 4 else (("19" if int(a) > 50 else "20") + a.zfill(2))
        numero, prefixe = n, a
    else:
        m2 = RX_NUM_AR.search(title)
        if m2:
            numero, annee = m2.group(1), m2.group(2)
    return {"type_texte": typ, "numero": numero, "annee": annee, "prefixe": prefixe}


__all__ = ["filter_pages", "assess_quality", "extract_pdf", "read_pdf_pages", "parse_title", "sha256", "chunks_to_json", "Quality",
           "Extraction", "ExtractionError", "_flex"]
