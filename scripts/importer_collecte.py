"""Import de la collecte HAICOP / ONMP (`afi-scraper/data`) dans le référentiel de l'Agent IA AFI.

Produit, de façon reproductible :
- `data/corpus/collecte/textes/<id>.json` : passages extraits (texte relisible, versionné) ;
- `data/corpus/collecte/catalogue.yaml`   : chaque document examiné, sa qualité, la décision et sa raison ;
- `data/corpus/manifest_collecte.yaml`    : manifeste des documents retenus (métadonnées automatiques).

Les fichiers de la collecte sont lus comme des DONNÉES (rien n'y est exécuté). Les originaux ne sont pas copiés
(volume) : leur chemin et leur empreinte SHA-256 sont enregistrés.

Usage : uv run python scripts/importer_collecte.py [chemin/vers/afi-scraper/data]
"""

import json
import re
import sys
from datetime import date
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from rag.collecte import (assess_quality, chunks_to_json, extract_pdf, filter_pages, parse_title,  # noqa: E402
                          read_pdf_pages, repair_text, sha256)

OUT = ROOT / "data" / "corpus" / "collecte"
DEJA_INTEGRES = {"2105", "5949"}  # décrets 2014-1039 et 2018-416 : intégrés à la main (data/corpus/manifest.yaml)
COLLECTE_DATE = "2026-11-27"
MOIS = {"janvier": 1, "février": 2, "fevrier": 2, "mars": 3, "avril": 4, "mai": 5, "juin": 6, "juillet": 7, "août": 8,
        "aout": 8, "septembre": 9, "octobre": 10, "novembre": 11, "décembre": 12, "decembre": 12}
# Art. 192 du décret n° 2014-1039 : abrogation du décret 2002-3158 (et des textes qui l'ont modifié) et du 2011-623.
ABROGES_2014 = {("2002", "3158"), ("2011", "623")}
# Pertinence d'une actualité : vocabulaire SPÉCIFIQUE de la commande publique (un terme générique comme « عروض »
# faisait retenir une actualité sur le tourisme).
PERTINENCE = re.compile(r"الصفقات\s+العمومية|صفقة\s+عمومية|الطلب\s+العمومي|الشراء\s+العمومي|كراس(?:ات)?\s+الشروط|تونبس|"
                        r"TUNEPS|الهيئة\s+العليا\s+للطلب|مرصد\s+الصفقات|march[ée]s?\s+publics?|commande\s+publique|"
                        r"achats?\s+publics?|HAICOP|ONMP", re.IGNORECASE)


def portal_date(title: str) -> str | None:
    m = re.match(r"\s*(\d{1,2})\s+(\w+)\s+(\d{4})", title)
    if m and m.group(2).lower() in MOIS:
        try:
            return date(int(m.group(3)), MOIS[m.group(2).lower()], int(m.group(1))).isoformat()
        except ValueError:
            return None
    return None


def entry_into_force(text: str) -> str | None:
    m = re.search(r"entre(?:nt)?\s+en\s+vigueur\s+à\s+compter\s+du\s+(\d{1,2})(?:er)?\s+(\w+)\s+(\d{4})", text, re.IGNORECASE)
    if m and m.group(2).lower() in MOIS:
        try:
            return date(int(m.group(3)), MOIS[m.group(2).lower()], int(m.group(1))).isoformat()
        except ValueError:
            return None
    return None


def first_line(pages: list[str]) -> str:
    for p in pages[:3]:
        for line in p.splitlines():
            t = " ".join(line.split())
            if len(t) > 15:
                return t[:150]
    return "Document sans titre"


def candidates(src: Path) -> list[dict]:
    c: list[dict] = []
    for x in json.loads((src / "juridique/metadata.json").read_text(encoding="utf-8")):
        c.append({"id": f"JUR-{x['id']}", "num_portail": x["id"], "rubrique": "juridique", "fichier": src / "juridique" / x["file"],
                  "titre": x["title"], "lien": x["url"], "type_source": "texte_reglementaire"})
    for rub, ts in (("guides_acheteurs", "doctrine_onmp"), ("guides_fournisseurs", "doctrine_onmp")):
        for x in json.loads((src / rub / "metadata.json").read_text(encoding="utf-8")):
            c.append({"id": f"{rub[:6].upper()}-{x['id']}", "rubrique": rub, "fichier": src / rub / x["file"], "titre": None,
                      "lien": x["url"], "type_source": ts})
    docs = json.loads((src / "documentation/metadata_restants.json").read_text(encoding="utf-8"))
    titled = {str(x["id"]): x for x in docs}
    for x in json.loads((src / "documentation/metadata.json").read_text(encoding="utf-8")):
        titled.setdefault(str(x["id"]), x)
    for i, x in titled.items():
        f = src / x["file"].replace("data/", "", 1) if x["file"].startswith("data/") else src / "documentation" / x["file"]
        c.append({"id": f"DOC-{i}", "rubrique": "documentation", "fichier": f, "titre": x.get("title"), "lien": x["url"],
                  "type_source": "modele_onmp" if "type" in (x.get("category") or "").lower() else "doctrine_onmp"})
    m4886 = json.loads((src / "documentation/metadata_4886.json").read_text(encoding="utf-8"))
    c.append({"id": "DOC-4886", "rubrique": "documentation", "fichier": src / m4886["file"].replace("data/", "", 1),
              "titre": m4886["title"], "lien": m4886["url"], "type_source": "modele_onmp"})
    for x in json.loads((src / "ccag/metadata.json").read_text(encoding="utf-8")):
        c.append({"id": f"CCAG-{x['id']}", "rubrique": "ccag", "fichier": src / "ccag/pdf" / x["file"], "titre": x["title"],
                  "lien": x["url"], "type_source": "ccag"})
    for f in sorted((src / "procedures/procedures").glob("*.json")):
        x = json.loads(f.read_text(encoding="utf-8"))
        c.append({"id": f"PROC-{x['id']}", "rubrique": "procedures", "fichier": f, "titre": x["title"], "lien": x["url"],
                  "type_source": "doctrine_onmp", "contenu": x.get("content", ""), "langue": x.get("language", "fr")})
    for f in sorted((src / "actualites/articles").glob("*.json")):
        x = json.loads(f.read_text(encoding="utf-8"))
        c.append({"id": f"ACTU-{x['id']}", "rubrique": "actualites", "fichier": f, "titre": x["title"], "lien": x["url"],
                  "type_source": "actualite_onmp", "contenu": x.get("content", ""), "langue": x.get("language", "ar"),
                  "date": x.get("date")})
    return c


def text_chunks(title: str, content: str) -> list[dict]:
    from rag.collecte import split_lines

    return [{"kind": "section", "titre": title, "texte": f"{title}\n{part}", "article": None, "page": None,
             "qa_statut": None, "assertions": {}} for part in split_lines(content.splitlines())]


def process(c: dict, seen: dict) -> dict:
    rec = {k: (str(v) if isinstance(v, Path) else v) for k, v in c.items() if k != "contenu"}
    f: Path = c["fichier"]
    if not f.exists():
        return {**rec, "decision": "rejete", "raison": "fichier absent de la collecte"}
    data = f.read_bytes()
    rec["empreinte"] = sha256(data)
    if rec["empreinte"] in seen:
        return {**rec, "decision": "rejete", "raison": f"doublon de {seen[rec['empreinte']]}"}
    seen[rec["empreinte"]] = c["id"]
    if c.get("num_portail") in DEJA_INTEGRES:
        return {**rec, "decision": "deja_integre", "raison": "intégré et vérifié manuellement (data/corpus/manifest.yaml)"}

    # ---------- pages web (procédures, actualités)
    if "contenu" in c:
        content = c["contenu"] or ""
        if c["rubrique"] == "actualites" and not PERTINENCE.search(f"{c['titre']} {content}"):
            return {**rec, "decision": "rejete", "raison": "actualité sans lien avec la commande publique"}
        if len(content) < 200:
            return {**rec, "decision": "rejete", "raison": "contenu trop court (moins de 200 caractères)"}
        chunks = text_chunks(c["titre"], content)
        q = assess_quality([content])
        rec.update(qualite=q.statut, langue=q.langue, detail_qualite=q.detail, mode="sections", passages=len(chunks))
        if q.statut not in ("ok", "degrade"):
            return {**rec, "decision": "rejete", "raison": f"qualité : {q.detail}"}
        _write(c["id"], rec, chunks)
        return {**rec, "decision": "retenu", "raison": "page officielle du portail, texte propre"}

    # ---------- fichiers (PDF, DOCX)
    try:
        if f.suffix.lower() == ".docx":
            from tools.documents.readers import read_docx

            pages = [read_docx(data).texte]
        else:
            pages = read_pdf_pages(data)
    except Exception as exc:  # chiffrement non lisible, PDF corrompu…
        return {**rec, "decision": "rejete", "raison": f"lecture impossible : {type(exc).__name__} {str(exc)[:80]}"}
    pages, reparation = repair_text(pages)
    pages, dropped, q = filter_pages(pages)
    rec.update(pages=len(pages), pages_ecartees=dropped, qualite=q.statut, langue=q.langue, detail_qualite=q.detail,
               reparation=reparation)
    if q.statut not in ("ok", "degrade") or not any(pages):
        return {**rec, "decision": "rejete", "raison": f"qualité : {q.detail}"}
    titre = c["titre"] or first_line(pages)
    rec["titre"] = titre
    meta = parse_title(titre) if c["rubrique"] == "juridique" else {}
    ext = extract_pdf(pages, titre, meta.get("numero"), meta.get("annee"), meta.get("prefixe"))
    rec.update(mode=ext.mode, articles=ext.nb_articles, passages=len(ext.chunks), avertissements=ext.avertissements, **meta)
    if not ext.chunks:
        return {**rec, "decision": "rejete", "raison": "aucun passage extrait"}
    full = "\n".join(pages)
    rec["date_publication"] = portal_date(c["titre"] or "")
    rec["date_vigueur_texte"] = entry_into_force(full)
    _write(c["id"], rec, chunks_to_json(ext.chunks))
    raison = "texte lisible" + (" (qualité dégradée : avertissement)" if q.statut == "degrade" else "")
    if reparation:
        raison += f" ; texte RÉPARÉ : {reparation}"
    if dropped:
        raison += f" ; {dropped} page(s) illisible(s) ou vide(s) écartée(s) sur {len(pages)}"
    return {**rec, "decision": "retenu", "raison": raison}


def _write(doc_id: str, rec: dict, chunks: list[dict]) -> None:
    (OUT / "textes").mkdir(parents=True, exist_ok=True)
    payload = {"id": doc_id, "titre": rec.get("titre"), "source": rec.get("fichier"), "empreinte_original": rec.get("empreinte"),
               "lien": rec.get("lien"), "chunks": chunks}
    (OUT / "textes" / f"{doc_id}.json").write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")


def manifest_entry(r: dict, abroges: set[str]) -> dict:
    abroge = r["id"] in abroges
    pub = r.get("date_publication") or (r.get("date") and None)
    vig = r.get("date_vigueur_texte")
    titre = " ".join((r.get("titre") or r["id"]).split())
    typ = r.get("type_texte")
    e = {
        "id": r["id"], "fichier": f"collecte/textes/{r['id']}.json", "format": "chunks_json", "type_source": r["type_source"],
        "intitule": titre[:300], "reference": (titre[:120] if r["rubrique"] != "juridique" else re.sub(r"^\s*\d{1,2}\s+\w+\s+\d{4}\s+", "", titre)[:160]),
        "organisme": "HAICOP / ONMP (portail, collecte)" if r["rubrique"] != "juridique" else "Publication officielle (collecte HAICOP)",
        "langue": r.get("langue") or "fr", "date_document": None, "date_publication": pub,
        "version": f"collecte du {COLLECTE_DATE}", "date_effet": vig or pub, "date_effet_certaine": bool(vig),
        "date_fin": "2014-06-01" if abroge else None,
        "statut": "abroge" if abroge else ("non_confirme" if r["rubrique"] in ("juridique", "ccag") else "en_vigueur"),
        "lien": r.get("lien") or "a_confirmer", "confidentialite": "public", "marche_id": None, "fictif": False,
        "metadonnees_auto": True, "qualite_extraction": r.get("qualite"), "reparation": r.get("reparation"),
    }
    if typ:
        e["type_texte"] = typ
    if abroge:
        e["note"] = "Abrogé à compter du 01/06/2014 par l'art. 192 du décret n° 2014-1039."
    return e


def detect_abroges(records: list[dict]) -> set[str]:
    """Art. 192 du décret n° 2014-1039 : abrogation du décret 2002-3158 ET des textes qui l'ont modifié ou complété,
    ainsi que du décret 2011-623. Un texte est modificatif si son ARTICLE PREMIER vise l'un de ces décrets avec un
    verbe de modification (une simple citation figure dans les visas ou dans d'autres articles)."""
    out = set()
    verbe = re.compile(r"abrog|ajout|remplac|modifi|compl[ée]t", re.IGNORECASE)
    cible = re.compile(r"2002\s*-\s*3158|2011\s*-\s*623")
    for r in records:
        if r.get("decision") != "retenu" or r["rubrique"] != "juridique":
            continue
        if (r.get("annee"), r.get("numero")) in ABROGES_2014:
            out.add(r["id"])
            continue
        if "rectificatif" in (r.get("titre") or "").lower() and cible.search(r.get("titre") or ""):
            out.add(r["id"])
            continue
        txt = json.loads((OUT / "textes" / f"{r['id']}.json").read_text(encoding="utf-8"))
        art1 = " ".join(" ".join(ch["texte"] for ch in txt["chunks"] if ch.get("article") == "1").split())
        if art1 and cible.search(art1) and verbe.search(art1):
            out.add(r["id"])
    return out


def main(src: Path) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    seen: dict[str, str] = {}
    records = []
    for c in candidates(src):
        r = process(c, seen)
        records.append(r)
        print(f"{r['decision']:12} {r['id']:24} {r.get('qualite', ''):18} {r.get('mode', ''):9} "
              f"{str(r.get('passages', '')):>5} | {r['raison'][:70]}")
    abroges = detect_abroges(records)
    retenus = [r for r in records if r["decision"] == "retenu"]
    manifest = {"documents": [manifest_entry(r, abroges) for r in retenus]}
    header = ("# Manifeste GÉNÉRÉ par scripts/importer_collecte.py : ne pas modifier à la main.\n"
              "# Métadonnées automatiques (metadonnees_auto: true) : statut de vigueur et dates à vérifier.\n")
    (ROOT / "data/corpus/manifest_collecte.yaml").write_text(
        header + yaml.safe_dump(manifest, allow_unicode=True, sort_keys=False, width=120), encoding="utf-8")
    stats = {d: sum(r["decision"] == d for r in records) for d in ("retenu", "rejete", "deja_integre")}
    (OUT / "catalogue.yaml").write_text(
        "# Catalogue GÉNÉRÉ : chaque document de la collecte, sa qualité, la décision et sa raison.\n" +
        yaml.safe_dump({"collecte": str(src), "date_collecte": COLLECTE_DATE, "bilan": stats,
                        "abroges_detectes": sorted(abroges), "documents": records}, allow_unicode=True, sort_keys=False,
                       width=120), encoding="utf-8")
    print("\nBilan :", stats, "| abrogés détectés :", len(abroges))


if __name__ == "__main__":
    main(Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT.parent.parent / "afi-scraper" / "data")
