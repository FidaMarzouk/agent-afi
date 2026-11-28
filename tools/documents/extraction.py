"""Extraction déterministe de champs : dates, montants, délais, clauses. Résultat À VÉRIFIER par un humain."""

import re
from dataclasses import dataclass
from datetime import date

MOIS = {"janvier": 1, "février": 2, "fevrier": 2, "mars": 3, "avril": 4, "mai": 5, "juin": 6, "juillet": 7,
        "août": 8, "aout": 8, "septembre": 9, "octobre": 10, "novembre": 11, "décembre": 12, "decembre": 12}

RX_DATE_NUM = re.compile(r"\b(\d{1,2})[/.-](\d{1,2})[/.-](\d{4})\b")
RX_DATE_ISO = re.compile(r"\b(\d{4})-(\d{2})-(\d{2})\b")
RX_DATE_TXT = re.compile(r"\b(\d{1,2})(?:er)?\s+(" + "|".join(MOIS) + r")\s+(\d{4})\b", re.IGNORECASE)
RX_MONTANT = re.compile(
    r"(\d{1,3}(?:[   .]\d{3})+(?:,\d{1,3})?|\d+(?:,\d{1,3})?)\s*(?:DT|TND|dinars?|د\.?ت|دينار)\b"
    r"(?:\s*(TTC|HT|toutes taxes comprises|hors taxes))?", re.IGNORECASE)
RX_DELAI = re.compile(r"\b(\d{1,4})\s+(jours?|mois|semaines?)(?:\s+(calendaires|ouvrables|ouvrés))?", re.IGNORECASE)
RX_POND = re.compile(r"(\d{1,3})\s*(?:%|points?\b)", re.IGNORECASE)

CLAUSES = {
    "penalites": ["pénalité", "penalite", "خطايا"],
    "garanties": ["caution", "cautionnement", "garantie", "retenue de garantie"],
    "delai_execution": ["délai d'exécution", "delai d'execution", "délai de livraison"],
    "criteres": ["critère", "critere", "méthodologie d'évaluation", "pondération"],
    "date_limite": ["date limite"],
    "paiement": ["paiement", "décompte", "règlement des"],
    "ccag": ["ccag", "cahier des clauses administratives générales"],
}


@dataclass
class Found:
    type: str
    valeur: str
    extrait: str
    page: int | None


def _ctx(text: str, start: int, end: int, width: int = 60) -> str:
    return text[max(0, start - width): min(len(text), end + width)].replace("\n", " ").strip()


def _page_of(pages: list[dict], snippet: str) -> int | None:
    for p in pages:
        if snippet[:30] and snippet[:30] in p.get("texte", "").replace("\n", " "):
            return p.get("page")
    return None


def parse_amount(raw: str) -> str:
    s = re.sub(r"[   ]", "", raw)
    if "," in s:
        s = s.replace(".", "").replace(",", ".")
    elif s.count(".") >= 1 and all(len(g) == 3 for g in s.split(".")[1:]):
        s = s.replace(".", "")
    return s


def extract(text: str, pages: list[dict] | None = None) -> dict:
    pages = pages or []
    out: dict[str, list[dict]] = {"dates": [], "montants": [], "delais": [], "clauses": []}
    for rx, kind in ((RX_DATE_NUM, "num"), (RX_DATE_ISO, "iso"), (RX_DATE_TXT, "txt")):
        for m in rx.finditer(text):
            try:
                if kind == "num":
                    d = date(int(m.group(3)), int(m.group(2)), int(m.group(1)))
                elif kind == "iso":
                    d = date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
                else:
                    d = date(int(m.group(3)), MOIS[m.group(2).lower()], int(m.group(1)))
            except ValueError:
                continue
            ex = _ctx(text, m.start(), m.end())
            out["dates"].append({"valeur": d.isoformat(), "texte": m.group(0), "extrait": ex, "page": _page_of(pages, ex)})
    for m in RX_MONTANT.finditer(text):
        ex = _ctx(text, m.start(), m.end())
        base = (m.group(2) or "").upper()
        out["montants"].append({"valeur": parse_amount(m.group(1)), "texte": m.group(0),
                                "base": "TTC" if base.startswith(("TTC", "TOUTES")) else ("HT" if base.startswith(("HT", "HORS")) else "a_confirmer"),
                                "extrait": ex, "page": _page_of(pages, ex)})
    for m in RX_DELAI.finditer(text):
        ex = _ctx(text, m.start(), m.end())
        unite = (m.group(3) or "").lower()
        out["delais"].append({"valeur": int(m.group(1)), "unite": m.group(2).lower(),
                              "mode": {"calendaires": "jours_calendaires", "ouvrables": "jours_ouvrables",
                                       "ouvrés": "jours_ouvrables"}.get(unite, "a_confirmer"),
                              "extrait": ex, "page": _page_of(pages, ex)})
    low = text.lower()
    for code, keys in CLAUSES.items():
        for k in keys:
            i = low.find(k)
            if i >= 0:
                ex = _ctx(text, i, i + len(k), 120)
                out["clauses"].append({"clause": code, "mot_cle": k, "extrait": ex, "page": _page_of(pages, ex)})
                break
    return out


def criteria_weights(text: str) -> list[int]:
    """Pondérations lues dans les lignes de tableau mentionnant un critère (heuristique, à vérifier)."""
    weights = []
    for line in text.splitlines():
        if line.startswith("|") and re.search(r"crit|C\d", line, re.IGNORECASE):
            m = RX_POND.search(line)
            if m:
                weights.append(int(m.group(1)))
    return weights
