"""Corpus RÉEL : décret n° 2014-1039 (JORT n° 22), décret n° 2018-416 (JORT n° 38), FAQ HAICOP/ONMP."""

import hashlib
import re

import pytest

from core.models import Chunk, Document
from rag.evaluation import evaluate
from rag.ingest import CORPUS_DIR
from security.guard import CallContext
from tools.registry import build_registry
from tools.rules.repository import RuleRepository

REG = build_registry()


@pytest.fixture
def call(official_session, principal):
    return lambda tool, params, user="agent_marches", agent="orchestrateur": REG.call(
        CallContext(official_session, principal(user), agent), tool, params)


def test_all_articles_extracted(official_session):
    s = official_session
    arts = {c.article for c in s.query(Chunk).filter_by(doc_id="DECRET-2014-1039-FR", kind="article")}
    assert arts == {str(i) for i in range(1, 195)}
    assert {c.article for c in s.query(Chunk).filter_by(doc_id="DECRET-2018-416-FR", kind="article")} == {"1", "2", "3", "4"}
    assert s.query(Chunk).filter_by(doc_id="FAQ-ONMP-AR", kind="qa").count() == 44


def test_original_files_fingerprinted(official_session):
    for d in official_session.query(Document).filter(Document.id.in_(["DECRET-2014-1039-FR", "DECRET-2018-416-FR"])):
        assert d.empreinte == hashlib.sha256((CORPUS_DIR / d.fichier).read_bytes()).hexdigest()


def test_article_50_exact_text_and_source(call):
    a = call("get_article", {"article": "50"}).donnees
    assert a["trouve"] and a["fictif"] is False
    assert "De deux cent mille (200.000) dinars à cinq cent mille (500 000) dinars pour les travaux" in " ".join(a["texte"].split())
    assert a["source"] == {"texte": "Décret n° 2014-1039 du 13 mars 2014", "article": "50",
                           "version": "JORT n° 22 du 18/03/2014 (texte initial)",
                           "lien": "https://www.marchespublics.gov.tn/fr/legislations/2105/download", "page": 13}


def test_threshold_rules_match_published_text(call):
    """Les seuils paramétrés (repris du cahier des charges) figurent bien dans l'art. 50 publié."""
    digits = re.sub(r"[ . ]", "", call("get_article", {"article": "50"}).donnees["texte"])
    for cat in RuleRepository().get("SEUILS-ART50")["categories"]:
        for v in (cat["min_ttc"], cat["max_ttc"]):
            assert f"({v})" in digits, (cat["code"], v)


def test_text_not_applicable_before_entry_into_force(call):
    """Art. 193 : entrée en vigueur le 1er juin 2014."""
    assert call("get_article", {"article": "50", "date_reference": "2014-05-31"}).donnees["trouve"] is False
    assert call("get_article", {"article": "50", "date_reference": "2014-06-01"}).donnees["trouve"] is True


def test_amendment_linked_not_consolidated(call):
    a = call("get_article", {"article": "53"}).donnees
    mod = a["modifications"][0]
    assert mod["reference"] == "Décret gouvernemental n° 2018-416 du 11 mai 2018" and mod["article"] == "1"
    assert mod["date_effet"] == "a_confirmer" and "TUNEPS" in mod["texte_modificatif"]
    assert any("texte consolidé non établi" in w for w in a["avertissements"])
    a77 = call("get_article", {"article": "77", "reference": "2014-1039"}).donnees
    assert "catégorie applicable à l'AFI à confirmer" in a77["modifications"][0]["note"]


def test_search_shows_amendment_and_uncertain_effect_date(call):
    d = call("rag_search", {"question": "publication de l'avis d'appel à la concurrence sur TUNEPS trente jours"}).donnees
    p53 = next(p for p in d["passages"] if p["article"] == "53" and p["doc_id"] == "DECRET-2014-1039-FR")
    assert "modifié par Décret gouvernemental n° 2018-416" in p53["avertissement"]
    p1 = [p for p in d["passages"] if p["doc_id"] == "DECRET-2018-416-FR"]
    assert p1 and "Date d'effet non certaine" in p1[0]["avertissement"]


def test_demo_question_tunisian(call):
    """Scénario 1 : la recherche retrouve l'art. 50 ; les art. 50 et 51 cités viennent de la règle et sont
    récupérés en texte exact (chemin déterministe, indépendant du classement de la recherche)."""
    d = call("rag_search", {"question": "marché de travaux de 350 000 DT : ynajem yemchi fi el procédure simplifiée ?"}).donnees
    assert d["suffisant"] and "50" in {p["article"] for p in d["passages"] if p["rang"] == 1}
    assert not any("FICTIVES" in w for w in d["avertissements"])
    rule = call("check_threshold", {"nature": "travaux", "secteur": "autre", "montant": "350000"}, agent="passation").donnees
    assert rule["resultat"] == "compatible"
    for src in rule["sources"]:
        art = call("get_article", {"article": src["article"], "reference": "2014-1039"}).donnees
        assert art["trouve"] and art["fictif"] is False, src
    assert {s["article"] for s in rule["sources"]} == {"50", "51"}


def test_arabic_question_reaches_french_decree_and_faq(call):
    d = call("rag_search", {"question": "صفقة أشغال ب 350 ألف دينار ينجم يمشي بالإجراءات المبسطة؟"}).donnees
    assert d["suffisant"] and "50" in [p["article"] for p in d["passages"] if p["rang"] == 1]
    faq = [p for p in d["passages"] if p["type_source"] == "faq_onmp"]
    assert faq and all(p["etiquette"] == "recommandation" and "cas particulier" in p["avertissement"] for p in faq)


def test_real_trilingual_evaluation(official_session, principal):
    report = evaluate(official_session, principal("agent_marches"))
    assert {d["langue_attendue"] for d in report["details"]} == {"fr", "ar", "tn"}
    assert report["taux"] >= 0.85, [d for d in report["details"] if not d["ok"]]
