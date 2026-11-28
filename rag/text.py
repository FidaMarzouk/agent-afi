"""Normalisation et analyse du texte arabe et français.

Choix vérifiés sur PostgreSQL 14 (voir docs/journal_de_travail.md, étape 6) :
- la configuration `simple` (par défaut) ne rapproche pas الصفقة / الصفقات ni بالإجراءات / الإجراء ;
- la configuration `arabic` (Snowball) les rapproche, mais pas ة / ه ;
- `french` ne retire pas les accents.
On normalise donc AVANT l'indexation et la requête, puis on utilise `arabic` ou `french` selon la langue.
En Python (tests sans PostgreSQL), un racinisateur léger joue le même rôle.
"""

import re
import unicodedata
from functools import lru_cache

AR_DIACRITICS = re.compile("[ؐ-ًؚ-ٰٟۖ-ۭـ]")  # tachkil + tatweel
AR_LETTERS = re.compile("[ء-يٱ-ۓ]")  # lettres arabes (hors ponctuation)
WORD = re.compile(r"\w+", re.UNICODE)  # \w couvre les lettres arabes, pas la ponctuation (، ؛ ؟)

TS_CONFIG = {"ar": "arabic", "fr": "french"}

AR_STOP = {"في", "من", "على", "الى", "إلى", "عن", "ان", "أن", "او", "أو", "مع", "هل", "ما", "هذا", "هذه", "التي", "الذي"}
FR_STOP = {"le", "la", "les", "de", "des", "du", "un", "une", "et", "ou", "a", "au", "aux", "en", "pour", "par", "sur",
           "dans", "est", "sont", "que", "qui", "ce", "cette", "il", "elle", "peut", "l", "d", "s", "se", "son", "sa",
           "quel", "quelle", "quels", "quelles", "combien", "comment", "pourquoi", "quoi", "doit", "doivent", "t",
           "ils", "elles", "leur", "leurs", "ses", "ou", "y", "ne", "pas", "-il", "-elle"}


def is_arabic(text: str) -> bool:
    letters = [c for c in text if c.isalpha()]
    return bool(letters) and sum(bool(AR_LETTERS.match(c)) for c in letters) / len(letters) > 0.5


def normalize_ar(text: str) -> str:
    t = AR_DIACRITICS.sub("", text)
    t = re.sub("[إأآٱ]", "ا", t)
    t = t.replace("ى", "ي")
    t = re.sub(r"ه\b", "ة", t)  # ه final → ة (vérifié : nécessaire pour la racinisation `arabic`)
    return t


def normalize_fr(text: str) -> str:
    t = unicodedata.normalize("NFKD", text.lower())
    t = "".join(c for c in t if not unicodedata.combining(c))
    return t.replace("’", "'")


def normalize(text: str, lang: str | None = None) -> str:
    """Normalisation mixte : on traite les deux écritures (un texte FR peut citer de l'arabe)."""
    return normalize_fr(normalize_ar(text))


def _stem_ar(w: str) -> str:
    for p in ("وبال", "فبال", "بال", "كال", "فال", "وال", "لل", "ال", "و"):
        if w.startswith(p) and len(w) - len(p) >= 3:
            w = w[len(p):]
            break
    for s in ("يات", "ات", "ون", "ين", "ية", "ة", "ي"):
        if w.endswith(s) and len(w) - len(s) >= 3:
            w = w[: -len(s)]
            break
    return w


def _stem_fr(w: str) -> str:
    for s in ("ements", "ement", "ations", "ation", "ees", "ee", "es", "s", "e", "x"):
        if w.endswith(s) and len(w) - len(s) >= 4:
            return w[: -len(s)]
    return w


def tokens(text: str) -> list[str]:
    """Jetons normalisés et racinisés (chemin Python ; PostgreSQL utilise Snowball)."""
    out = []
    for w in WORD.findall(normalize(text)):
        if AR_LETTERS.match(w):
            if w not in AR_STOP:
                out.append(_stem_ar(w))
        elif w not in FR_STOP:
            out.append(w if w.isdigit() else _stem_fr(w))
    return [t for t in out if t]


@lru_cache(maxsize=100_000)
def tokens_cached(text: str) -> tuple[str, ...]:
    """Version mise en cache (passages relus à chaque recherche dans le chemin Python)."""
    return tuple(tokens(text))


def tsquery_terms(text: str) -> list[str]:
    """Termes sûrs pour to_tsquery (normalisés, sans opérateurs)."""
    return [w for w in WORD.findall(normalize(text)) if w not in AR_STOP and w not in FR_STOP and len(w) > 1]
