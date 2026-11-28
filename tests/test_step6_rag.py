"""Étape 6 : RAG (découpage, filtres, hiérarchie, versions, contradictions, ONMP, droits, citations, trilingue)."""

from datetime import date

import pytest

from core.models import AuditLog, HumanRequest
from rag.chunking import chunk_markdown
from rag.evaluation import evaluate, load_questions
from rag.ingest import ManifestError, load_manifest
from rag.query import LexiconRewriter, detect_language
from rag.text import normalize, tokens
from security.guard import CallContext
from tests.conftest import TEST_CORPUS
from tools.registry import build_registry

REG = build_registry()


@pytest.fixture
def ask(rag_session, principal):
    def _ask(question, user="agent_marches", agent="passation", **kw):
        return REG.call(CallContext(rag_session, principal(user), agent), "rag_search", {"question": question, **kw})
    return _ask


@pytest.fixture
def call(rag_session, principal):
    return lambda tool, params, user="agent_marches", agent="orchestrateur": REG.call(
        CallContext(rag_session, principal(user), agent), tool, params)


# ---------------------------------------------------------------- découpage et texte
def test_chunking_article_qa_table_page_assertions():
    md = """## Article 7
<!-- page: 3 -->
Texte.
<!-- regle: cle_x=10 -->
## Q-1
**Question :** Peut-on ?
**Réponse :** (aucune)
## Section 2
| A | B |
|---|---|
| 1 | 2 |
"""
    chunks = chunk_markdown(md)
    art, qa, table = chunks
    assert art.kind == "article" and art.article == "7" and art.assertions == {"cle_x": "10"} and "regle" not in art.texte
    assert qa.kind == "qa" and qa.qa_statut == "sans_reponse" and "Question" in qa.texte and "Réponse" in qa.texte
    assert table.kind == "table" and "| A | B |" in table.texte


def test_long_table_split_keeps_headers():
    rows = "\n".join(f"| ligne {i} | {'x' * 60} |" for i in range(60))
    chunks = chunk_markdown(f"## Article 9\n| Col1 | Col2 |\n|---|---|\n{rows}\n")
    assert len(chunks) > 1
    assert all("| Col1 | Col2 |" in c.texte and c.article == "9" for c in chunks)
    assert all("suite" in c.texte for c in chunks)


def test_arabic_article_heading_is_detected():
    c = chunk_markdown("## الفصل 51\nنص")[0]
    assert c.kind == "article" and c.article == "51"


def test_arabic_normalization_and_stemming():
    assert normalize("الإجراءُ المُبَسَّطه") == "الاجراء المبسطة"
    assert tokens("بالإجراءات المبسطة؟") == tokens("الإجراء المبسطة")
    assert tokens("procédures simplifiées") == tokens("procedure simplifiee")


def test_manifest_has_required_metadata_and_is_validated(tmp_path):
    for d in load_manifest(TEST_CORPUS):
        assert d["fictif"] is True and d["version"] and d["statut"] and "confidentialite" in d
    (tmp_path / "manifest.yaml").write_text("documents:\n  - {id: X, fichier: absent.md}\n", encoding="utf-8")
    with pytest.raises(ManifestError):
        load_manifest(tmp_path)


# ---------------------------------------------------------------- langue et tunisien
@pytest.mark.parametrize("q,lang", [
    ("ynajem yemchi fi el procédure simplifiée ?", "tn"), ("ينجم يمشي بالإجراءات المبسطة؟", "tn"),
    ("Quels sont les seuils ?", "fr"), ("ما هي الحدود؟", "ar"), ("chnowa el seuil mta3 el travaux", "tn"),
])
def test_language_detection(q, lang):
    assert detect_language(q) == lang


def test_tunisian_rewritten_to_arabic_and_french():
    v = dict((lang, t) for t, lang in LexiconRewriter().rewrite("ynajem yemchi fi el procédure simplifiée lel travaux ?").variantes)
    assert "procédure simplifiée" in v["fr"] and "الإجراءات المبسطة" in v["ar"] and "الأشغال" in v["ar"]


def test_trilingual_question_set_finds_expected_articles(rag_session, principal):
    report = evaluate(rag_session, principal("agent_marches"), load_questions(TEST_CORPUS / "questions_eval.yaml"))
    assert {d["langue_attendue"] for d in report["details"]} == {"fr", "ar", "tn"}
    assert all(d["langue_detectee"] == d["langue_attendue"] for d in report["details"])
    assert report["taux"] >= 0.85, [d for d in report["details"] if not d["ok"]]


# ---------------------------------------------------------------- hiérarchie et étiquettes
def test_hierarchy_and_labels(ask):
    d = ask("Quels sont les seuils de la procédure simplifiée pour les travaux ?").donnees
    rangs = [p["rang"] for p in d["passages"]]
    assert rangs == sorted(rangs) and rangs[0] == 1
    by_type = {p["type_source"]: p for p in d["passages"]}
    assert by_type["texte_reglementaire"]["etiquette"] == "legale"
    assert by_type["doctrine_onmp"]["etiquette"] == "recommandation"
    assert "pas un texte réglementaire" in by_type["doctrine_onmp"]["nature"]
    assert d["suffisant"] is True
    assert all(s["article"] and s["version"] and s["lien"] for s in d["sources"])


def test_fictive_sources_flagged(ask):
    d = ask("seuils procédure simplifiée travaux").donnees
    assert any("FICTIVES" in w for w in d["avertissements"])
    assert any("Version à vérifier" in w for w in d["avertissements"])


# ---------------------------------------------------------------- versions temporelles et projets
def test_version_chosen_by_date_of_facts(ask, call):
    old = ask("seuil procédure simplifiée travaux", date_reference="2016-06-01").donnees
    arts50 = [p for p in old["passages"] if p["article"] == "50"]
    assert arts50 and {p["version"] for p in arts50} == {"FICTIF-v1"}
    new = ask("seuil procédure simplifiée travaux", date_reference="2026-11-28").donnees
    assert {p["version"] for p in new["passages"] if p["article"] == "50"} == {"FICTIF-v2"}
    a_old = call("get_article", {"article": "50", "date_reference": "2016-06-01"}).donnees
    a_new = call("get_article", {"article": "50", "date_reference": "2026-11-28", "langue": "fr"}).donnees
    assert a_old["source"]["version"] == "FICTIF-v1" and "300 000" in a_old["texte"]
    assert a_new["source"]["version"] == "FICTIF-v2" and "500 000" in a_new["texte"]
    assert a_new["source"]["page"] == 12 and a_new["autres_langues"] == ["ar"]


def test_draft_text_never_applied(ask):
    d = ask("Quels sont les seuils de la procédure simplifiée pour les travaux ?").donnees
    assert all(p["statut"] != "projet" for p in d["passages"])
    assert all("900 000" not in p["texte"] for p in d["passages"])
    assert d["projets_signales"] and "jamais appliqué" in d["projets_signales"][0]["message"]


# ---------------------------------------------------------------- contradiction
def test_contradiction_shown_sent_to_validation_not_decided(ask, rag_session):
    d = ask("seuil procédure simplifiée travaux 600 000").donnees
    assert all("Note DG FICTIVE n° 2026-07" != p["reference"] for p in d["passages"])
    cf = d["contradictions"][0]
    statuts = {e["reference"]: e["statut"] for e in cf["sources"]}
    assert statuts["Note DG FICTIVE n° 2026-07"] == "non_applicable_contraire_au_texte_superieur"
    assert statuts["Décret n° 2014-1039 (FICTIF v2)"] == "source_de_rang_superieur"
    assert "non tranchée" in cf["message"]
    req = rag_session.query(HumanRequest).filter_by(destinataire_role="admin_juridique").one()
    assert d["actions_proposees"][0]["demande_id"] == req.id
    ask("seuil procédure simplifiée travaux 600 000")
    assert rag_session.query(HumanRequest).count() == 1   # pas de doublon


# ---------------------------------------------------------------- ONMP
def test_unanswered_onmp_question_never_presented_as_position(ask, call):
    d = ask("Le délai de convocation de trois jours ouvrables inclut-il le jour de la convocation ?").donnees
    qsr = [q for q in d["questions_sans_reponse"] if "Q-2025-031" in q["texte"]]
    assert qsr and "PAS une position de l'ONMP" in qsr[0]["avertissement"]
    assert all("Q-2025-031" not in p["texte"] for p in d["passages"])
    assert all(s["texte"] != "FAQ ONMP (FICTIF)" or "Q-2025-031" not in s.get("article", "") for s in d["sources"])
    v = call("verify_citations", {"search_id": d["search_id"], "reponse": "Selon l'ONMP, oui.",
                                  "citations": [{"texte": "FAQ ONMP", "article": "", "version": "FICTIF-2025"}]}).donnees
    assert v["valide"] is False


def test_answered_onmp_question_is_contextualised(ask):
    d = ask("commission d'achats spécifique siéger sans son président ouverture des offres").donnees
    faq = [p for p in d["passages"] if p["type_source"] == "faq_onmp"]
    assert faq and "cas particulier" in faq[0]["avertissement"] and faq[0]["etiquette"] == "recommandation"


# ---------------------------------------------------------------- refus sans source
def test_no_source_no_legal_answer(ask):
    d = ask("Quelle est la couleur officielle du logo de l'agence ?").donnees
    assert d["suffisant"] is False and "Source insuffisante" in d["message"] and d["sources"] == []


def test_get_article_never_invents(call):
    a = call("get_article", {"article": "999"}).donnees
    assert a["trouve"] is False and a["texte"] is None and "aucun texte n'est reconstitué" in a["message"]


# ---------------------------------------------------------------- droits
def test_user_without_rights_no_access_via_rag(ask, call):
    assert ask("seuils procédure simplifiée", user="invite").statut == "refuse"
    assert call("get_article", {"article": "50"}, user="invite").statut == "refuse"


def test_confidential_market_document_not_reachable(ask):
    q = "classement provisoire bureau d'études note technique"
    for user in ("admin_juridique", "tech_amenagement"):   # niveau insuffisant / autre direction
        d = ask(q, user=user).donnees
        assert all(p["doc_id"] != "RAPPORT-FICTIF-M002" for p in d["passages"])
    assert ask(q, user="tech_amenagement", marche_id="M-FICTIF-2026-002").statut == "refuse"
    d = ask(q, user="agent_marches", marche_id="M-FICTIF-2026-002").donnees
    assert any(p["doc_id"] == "RAPPORT-FICTIF-M002" for p in d["passages"])


def test_contract_documents_isolated_by_market(ask):
    in_m3 = ask("pénalités de retard plafond", marche_id="M-FICTIF-2025-003").donnees
    assert any(p["doc_id"] == "CCAP-FICTIF-M003" and p["etiquette"] == "contractuelle" for p in in_m3["passages"])
    in_m1 = ask("pénalités de retard plafond", marche_id="M-FICTIF-2026-001").donnees
    assert all(p["doc_id"] != "CCAP-FICTIF-M003" for p in in_m1["passages"])


# ---------------------------------------------------------------- vérification des citations
def test_verify_citations(ask, call):
    d = ask("Quels sont les seuils de la procédure simplifiée pour les travaux ?").donnees
    good = {"texte": "Décret n° 2014-1039", "article": "50", "version": "FICTIF-v2"}
    ok = call("verify_citations", {"search_id": d["search_id"], "reponse": "Selon l'article 50, ...", "citations": [good]})
    assert ok.donnees["valide"] is True
    wrong_version = {**good, "version": "FICTIF-v1"}
    assert call("verify_citations", {"search_id": d["search_id"], "reponse": "x", "citations": [wrong_version]}).donnees["valide"] is False
    invented = call("verify_citations", {"search_id": d["search_id"], "reponse": "Selon l'article 50 et l'article 99 ...",
                                         "citations": [good]}).donnees
    assert invented["valide"] is False and "article 99" in invented["problemes"][0]["mention"]
    assert call("verify_citations", {"search_id": d["search_id"], "reponse": "x", "citations": [good]},
                user="acheteur").statut == "refuse"                     # recherche d'un autre utilisateur
    assert call("verify_citations", {"search_id": d["search_id"], "reponse": "x", "citations": [good]},
                agent="passation").statut == "refuse"                   # réservé à l'orchestrateur


def test_search_is_logged(ask, rag_session):
    r = ask("seuils procédure simplifiée travaux")
    log = rag_session.get(AuditLog, r.audit_id)
    assert log.outil == "rag_search" and log.contenu["parametres"]["question"] == "seuils procédure simplifiée travaux"
    assert log.contenu["resultat"]["sources"]
