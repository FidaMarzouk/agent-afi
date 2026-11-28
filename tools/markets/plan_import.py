"""Import du plan prévisionnel annuel des achats de l'AFI (classeur Excel, feuilles « طلبات العروض » et
« الإستشارات »). Les en-têtes sont lus dynamiquement (pas de position de colonne codée en dur)."""

import hashlib
import re
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any

from openpyxl import load_workbook

MOIS_AR = {"جانفي": 1, "فيفري": 2, "مارس": 3, "أفريل": 4, "افريل": 4, "ماي": 5, "جوان": 6, "جويلية": 7, "أوت": 8,
           "اوت": 8, "سبتمبر": 9, "أكتوبر": 10, "اكتوبر": 10, "نوفمبر": 11, "ديسمبر": 12}
FAUTES = {"حانفي": "جانفي"}  # fautes de frappe constatées : signalées ET normalisées
JALONS = [("cahier_des_charges", "كراس الشروط"), ("annonce", "للإعلان"), ("ouverture", "لفتح العروض"),
          ("commission_achats", "لجنة الشرءات"), ("transmission_commission_marches", "لجنة الصفقات"),
          ("transmission_pdg", "الرئيس المدير العام"), ("avis", "لإجابة"), ("avis", "رأي"),
          ("publication_resultats", "نشر النتائج"), ("notification", "تبليغ"), ("demarrage", "بداية الإنجاز")]
FINANCEMENTS = ("الوكالة", "الدولة", "ميزانية", "تمويل", "قرض", "هبة")
SHEETS = {"طلبات العروض": "appel_offres", "الإستشارات": "consultation"}
ORDRE = ["cahier_des_charges", "annonce", "ouverture", "commission_achats", "transmission_commission_marches",
         "transmission_pdg", "avis", "publication_resultats", "notification", "demarrage"]


def _txt(v: Any) -> str:
    return "" if v is None else " ".join(str(v).split())


def parse_month(raw: str) -> tuple[str | None, list[str]]:
    """« مارس 2026 » → « 2026-03 ». Plusieurs mois (« جويلية وأوت 2026 ») → None + anomalie."""
    notes, t = [], raw
    for bad, good in FAUTES.items():
        if bad in t:
            notes.append(f"faute de frappe « {bad} » lue « {good} »")
            t = t.replace(bad, good)
    year = re.findall(r"(20\d{2})", t)
    # « و » de coordination collé au mois (« جويلية وأوت ») : deux mois → saisie ambiguë, signalée
    months = [m for name, m in MOIS_AR.items() if re.search(rf"(?<![ء-ي])و?{name}(?![ء-ي])", t)]
    if len(set(months)) == 1 and len(year) == 1:
        return f"{year[0]}-{months[0]:02d}", notes
    if raw:
        notes.append(f"date ambiguë ou non reconnue : « {raw} »")
    return None, notes


def parse_plan(path: Path, version_plan: str) -> list[dict]:
    data = path.read_bytes()
    empreinte = hashlib.sha256(data).hexdigest()
    wb = load_workbook(path, read_only=True, data_only=True)
    out = []
    for ws in wb.worksheets:
        cat = SHEETS.get(ws.title.strip())
        if cat is None:
            continue
        rows = [[_txt(v) for v in r] for r in ws.iter_rows(values_only=True)]
        h = next(i for i, r in enumerate(rows) if "الموضوع" in r)
        head, sub = rows[h], rows[h + 1]
        cols = {}
        for j, v in enumerate(head):
            if v.startswith("رقم"): cols["numero"] = j
            elif v.startswith("الموضوع"): cols["objet"] = j
            elif "الكلفة" in v: cols["cout"] = j
            elif "آجال" in v: cols["delai"] = j
            elif "طريقة" in v: cols["mode"] = j
            elif "الإجراءات" in v: cols["procedure"] = j
            elif "التمويل" in v: cols["financement"] = j
        jcols = {}
        for j, v in enumerate(sub):
            for code, key in JALONS:
                if v and key in v and code not in jcols.values():
                    jcols[j] = code
                    break
        year = next((int(y) for r in rows[:h] for v in r for y in re.findall(r"(20\d{2})", v)), None)
        for r in rows[h + 2:]:
            if not r or not r[cols["numero"]].isdigit():
                continue
            get = lambda k: r[cols[k]] if k in cols and cols[k] < len(r) else ""  # noqa: E731
            anomalies: list[str] = []
            try:
                cout = Decimal(get("cout").replace(" ", "").replace(",", ".")) if get("cout") else None
            except InvalidOperation:
                cout, _ = None, anomalies.append(f"coût non numérique : « {get('cout')} »")
            delai = int(get("delai")) if get("delai").isdigit() else None
            if get("delai") and delai is None:
                anomalies.append(f"délai non numérique : « {get('delai')} »")
            mode = get("mode") or None
            if mode and any(f in mode for f in FINANCEMENTS) and "طلب" not in mode:
                anomalies.append(f"mode de passation saisi « {mode} » : ressemble à un financement (colonne décalée ?)")
            jalons = {}
            for j, code in jcols.items():
                raw = r[j] if j < len(r) else ""
                mois, notes = parse_month(raw)
                jalons[code] = {"brut": raw, "mois": mois}
                anomalies += [f"{code} : {n}" for n in notes]
            seq = [(c, jalons[c]["mois"]) for c in ORDRE if c in jalons and jalons[c]["mois"]]
            for (c1, m1), (c2, m2) in zip(seq, seq[1:]):
                if m2 < m1:
                    anomalies.append(f"chronologie : {c2} ({m2}) avant {c1} ({m1})")
            num = int(r[cols["numero"]])
            out.append({
                "id": f"PLAN-{year}-{'AO' if cat == 'appel_offres' else 'CS'}-{num:02d}", "annee": year,
                "version_plan": version_plan, "categorie": cat, "numero": num, "objet": get("objet"),
                "cout_estime_kdt": cout, "delai_execution_jours": delai, "mode_passation": mode,
                "procedure": get("procedure") or None, "financement": get("financement") or None, "jalons": jalons,
                "brut": {k: get(k) for k in cols}, "anomalies": anomalies, "confidentialite": "interne",
                "source_fichier": path.name, "source_empreinte": empreinte,
            })
    return out


def load_plan(session, path: Path, version_plan: str) -> dict:
    from core.models import PlanItem

    items = parse_plan(path, version_plan)
    for it in items:
        session.merge(PlanItem(**it))
    session.commit()
    return {"lignes": len(items), "anomalies": sum(len(i["anomalies"]) for i in items)}
