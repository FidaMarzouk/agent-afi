"""Base de données complète : intégrité, versions et abrogations réelles, collecte, plan prévisionnel."""

from datetime import date
from pathlib import Path

import pytest
from openpyxl import Workbook

from core.context import load_principal
from core.db import init_db, make_engine, make_session_factory
from core.fixtures import load_fixtures
from core.models import Chunk
from rag.embeddings import FakeEmbedder, FakeReranker
from rag.evaluation import evaluate
from rag.ingest import MANIFESTE_COLLECTE, MANIFESTE_PRINCIPAL, ingest_corpus
from rag.integrite import verifier
from rag.query import LexiconRewriter
from rag.search import SearchEngine, get_article
from tools.markets.plan_import import load_plan, parse_month, parse_plan
from tools.rules.repository import RuleRepository

PLAN_REEL = Path(__file__).resolve().parent.parent / "data/corpus/afi/plan_previsionnel_2026_maj_septembre.xlsx"


@pytest.fixture(scope="module")
def base():
    """Base complète (principale + collecte), chargée une fois pour le module."""
    engine = make_engine("sqlite:///:memory:")
    init_db(engine)
    s = make_session_factory(engine)()
    load_fixtures(s)
    ingest_corpus(s, embedder=FakeEmbedder(1024), manifestes=(MANIFESTE_PRINCIPAL, MANIFESTE_COLLECTE))
    yield s
    s.close()
    engine.dispose()


@pytest.fixture
def p(base):
    return load_principal(base, "agent_marches")


# ---------------------------------------------------------------- intégrité
def test_full_database_has_no_integrity_error(base):
    r = verifier(base)
    assert not r.erreurs, [(c.nom, c.elements[:5]) for c in r.erreurs]
    st = r.statistiques
    assert st["documents"] > 250 and st["passages"] > 5000 and st["documents_reels"] > 250
    assert st["vecteurs"] == st["passages"]
    assert {"fr", "ar"} <= set(st["par_langue"])


def test_integrity_detects_injected_defects(base):
    from core.models import Document
    base.add(Document(id="DOC-VIDE", fichier="x", empreinte="0" * 64, meta={}))
    base.flush()
    c = base.get(Chunk, "DECRET-2014-1039-FR#050")
    old_statut = c.statut
    c.statut = "inconnu"
    base.flush()
    noms = {x.nom for x in verifier(base).erreurs}
    assert {"document sans aucun passage", "statut inconnu"} <= noms
    base.rollback()
    assert base.get(Chunk, "DECRET-2014-1039-FR#050").statut == old_statut


# ---------------------------------------------------------------- recherche sur la base complète
def test_full_database_evaluation_no_regression(base, p):
    report = evaluate(base, p)
    assert report["taux"] >= 0.85, [d for d in report["details"] if not d["ok"]]


def test_versions_grouped_jort_primary(base, p):
    out = SearchEngine(FakeEmbedder(1024), FakeReranker()).search(
        base, p, LexiconRewriter().rewrite("publication de l'avis d'appel à la concurrence trente jours TUNEPS"))
    keys = [(x.doc_id.replace("-CONSOLIDE", ""), x.article) for x in out.passages if x.article]
    assert len(keys) == len(set(keys))   # une seule version par article de la même œuvre
    a53 = next(x for x in out.passages if x.article == "53" and x.doc_id.startswith("DECRET-2014-1039"))
    assert a53.doc_id == "DECRET-2014-1039-FR" and a53.autres_versions


def test_article_164_thresholds_from_consolidated_version(base, p):
    a = get_article(base, p, "164")
    assert a["source"]["version"].startswith("JORT")
    cons = a["version_consolidee"]["texte"]
    assert "Commission locale de contrôle des marchés" in cons and "Jusqu’à 2 millions de dinars" in cons
    rule = RuleRepository().get("SEUILS-COMPETENCE-CONTROLE")
    assert rule["tableaux"]["etat_collectivites_etablissements_publics_epna"]["lignes"]["travaux"]["commission_locale"] == {"max_inclus": 2000000}
    assert rule["categorie_acheteur_afi"] == "a_confirmer"


# ---------------------------------------------------------------- versions et abrogations réelles (art. 192)
def test_abrogated_2002_decree_only_for_old_facts(base, p):
    old = base.query(Chunk).filter_by(doc_id="JUR-2050").all()
    assert old and all(c.statut == "abroge" and c.date_fin == date(2014, 6, 1) for c in old)
    q = LexiconRewriter().rewrite("procédure de passation des marchés publics appel d'offres")
    engine = SearchEngine(FakeEmbedder(1024), FakeReranker())
    now = engine.search(base, p, q, date_reference=date(2026, 11, 28))
    assert all(x.doc_id != "JUR-2050" for x in now.passages)
    before = engine.search(base, p, q, date_reference=date(2010, 1, 15))
    assert all(x.statut in ("abroge", "non_confirme", "en_vigueur") for x in before.passages)
    assert all(not x.doc_id.startswith("DECRET-2014-1039") for x in before.passages)   # pas encore en vigueur
    assert get_article(base, p, "50", date_reference=date(2010, 1, 15), reference="2002-3158")["trouve"]


def test_amending_decrees_of_2002_detected(base):
    abroges = {d for (d,) in base.query(Chunk.doc_id).filter(Chunk.statut == "abroge").distinct()}
    assert {"JUR-2050", "JUR-2052", "JUR-2092", "JUR-2144", "JUR-2146"} <= abroges
    assert "JUR-2103" not in abroges   # cite le 2002-3158 sans le modifier


def test_repaired_and_unverified_texts_are_flagged(base, p):
    c = base.query(Chunk).filter_by(doc_id="JUR-2050").first()
    notes = " ".join(m.get("note", "") for m in c.modifications)
    assert "reconstitué automatiquement" in notes and "Abrogé" in notes
    art1 = base.query(Chunk).filter_by(doc_id="JUR-2050", article="1").first().texte
    assert "Les marchés publics sont des contrats" in art1   # police décodée : français lisible


# ---------------------------------------------------------------- plan prévisionnel
def _fake_plan(path: Path) -> Path:
    wb = Workbook()
    ws = wb.active
    ws.title = "طلبات العروض"
    ws.append([None, "الوكالة العقارية الصناعية"])
    ws.append([None, None, None, None, None, None, None, None, "لسنة 2026 المحيين"])
    ws.append(["رقم", "الموضوع", "الكلفة التقديرية بالألف دينار", "آجال الإنجاز (1)", "طريقة الإبرام (2)",
               "الإجراءات (3)", "مصدر التمويل (4)", "التاريخ التقديري (5)"])
    ws.append([None] * 7 + ["لإعداد كراس الشروط", "للإعلان عن المنافسة", "لفتح العروض", "لتعهد لجنة الشرءات بالملف (6)",
                            "للإحالة الملف على لجنة الصفقات", "لإجابة لجنة الصفقات", "لنشر النتائج", "لتبليغ الصفقة",
                            "لبداية الإنجاز"])
    ws.append([1, "FICTIF أشغال", 400, 150, "طلب عروض", "إجراءات مبسطة", "الدولة"] +
              ["مارس 2026", "أفريل 2026", "ماي 2026", "ماي 2026", "جوان 2026", "جوان 2026", "جويلية 2026", "جويلية 2026", "أوت 2026"])
    ws.append([2, "FICTIF دراسة", 80, 45, "ميزانية الوكالة", "عادي", "الوكالة"] +
              ["جوان 2026", "جويلية وأوت 2026", "حانفي 2027", "جويلية 2026", "أوت 2026", "أوت 2026", "أوت 2026", "ديسمبر 2027", "سبتمبر 2026"])
    ws.append(["الكلفة الجملية بالألف دينار", None, 480])
    wb.save(path)
    return path


def test_plan_parser_reads_headers_and_flags_anomalies(tmp_path):
    items = parse_plan(_fake_plan(tmp_path / "plan.xlsx"), "test")
    assert [i["id"] for i in items] == ["PLAN-2026-AO-01", "PLAN-2026-AO-02"]
    a, b = items
    assert a["cout_estime_kdt"] == 400 and a["jalons"]["annonce"]["mois"] == "2026-04" and not a["anomalies"]
    joined = " | ".join(b["anomalies"])
    assert "ressemble à un financement" in joined
    assert "date ambiguë" in joined and "faute de frappe" in joined and "chronologie" in joined
    assert b["jalons"]["annonce"] == {"brut": "جويلية وأوت 2026", "mois": None}   # jamais deviné
    assert parse_month("مارس  2026") == ("2026-03", [])


def test_plan_loaded_in_database(base, tmp_path):
    from core.models import PlanItem
    load_plan(base, _fake_plan(tmp_path / "plan.xlsx"), "test")
    assert base.get(PlanItem, "PLAN-2026-AO-02").confidentialite == "interne"


@pytest.mark.skipif(not PLAN_REEL.exists(), reason="plan réel AFI absent (données internes non versionnées)")
def test_real_plan_totals_match_workbook():
    items = parse_plan(PLAN_REEL, "2026 mis à jour septembre 2026")
    ao = sum(i["cout_estime_kdt"] for i in items if i["categorie"] == "appel_offres")
    cs = sum(i["cout_estime_kdt"] for i in items if i["categorie"] == "consultation")
    assert (len(items), ao, cs) == (31, 61206, 370)   # totaux « الكلفة الجملية » du classeur


def test_new_rule_files_load():
    repo = RuleRepository()
    for rid in ("SEUILS-COMPETENCE-CONTROLE", "PLAN-PREVISIONNEL-ART8", "PENALITES-AFI"):
        assert repo.get(rid)["statut"] == "en_attente_de_validation"
    pen = repo.get("PENALITES-AFI")
    assert pen["assiette"] == "montant_du_marche_hors_tva" and pen["plafond"]["pourcentage"] == 5
    assert pen["taux_journalier"] == "fixe_par_le_marche"
