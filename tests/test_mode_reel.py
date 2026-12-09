"""Mode réel (CP2, lot 2) : le LLM rédige seulement ; chiffre non sourcé, délai ou panne -> réponse déterministe."""

import time

from agents.orchestrator.chat import ChatEngine, ChatIn, ChatOut
from agents.orchestrator.redaction import rediger, verifier_redaction
from core.llm import FakeChatModel
from core.schemas import Etiquette, Source
from tools.registry import build_registry


def _out(reponse="Selon l'art. 50, le seuil est de 200 000 DT."):
    return ChatOut(reponse=reponse, etiquette=Etiquette.legale,
                   sources=[Source(texte="Décret n° 2014-1039", article="50", version="2014")])


def test_verification_des_chiffres():
    materiau = "Selon l'art. 50, le seuil est de 200 000 DT (décret 2014-1039)."
    assert verifier_redaction("L'article 50 fixe 200 000 DT.", materiau) == []
    assert verifier_redaction("L'article 50 fixe 200.000 DT.", materiau) == []  # autre séparateur, même nombre
    assert verifier_redaction("L'article 51 fixe 300 000 DT.", materiau) == ["300000", "51"]
    assert verifier_redaction("الفصل ٥٠", materiau) == []  # chiffres arabes orientaux


def test_redaction_acceptee():
    llm = FakeChatModel(responses=["Oui : l'art. 50 fixe le seuil à 200 000 DT."])
    texte, chemin = rediger(llm, _out(), "Quel seuil ?", [], "français", 5)
    assert chemin == "llm" and texte.startswith("Oui")


def test_chiffre_invente_rejete():
    llm = FakeChatModel(responses=["Le seuil est de 500 000 DT selon l'art. 77."])
    texte, chemin = rediger(llm, _out(), "Quel seuil ?", [], "français", 5)
    assert texte is None and chemin.startswith("secours (chiffres non sourcés")


def test_delai_depasse_et_panne():
    class Lent:
        def invoke(self, msgs):
            time.sleep(2)

    class Panne:
        def invoke(self, msgs):
            raise ConnectionError("ollama arrêté")

    assert rediger(Lent(), _out(), "q", [], "français", 0.2) == (None, "secours (délai de 0 s dépassé)")
    texte, chemin = rediger(Panne(), _out(), "q", [], "français", 5)
    assert texte is None and "ConnectionError" in chemin


def test_moteur_affiche_le_brouillon_en_secours(session, monkeypatch):
    from core.context import load_principal

    monkeypatch.setenv("LLM_MODE", "redaction")
    p = load_principal(session, "agent_marches")
    llm = FakeChatModel(responses=["Réponse avec un chiffre inventé : 999 999 DT."])
    o = ChatEngine(build_registry(), llm, "test").answer(session, p, ChatIn(message="Un marché de travaux de 350 000 DT relève-t-il de la procédure simplifiée ?"))
    # question en français : le brouillon est déjà dans la bonne langue, le LLM n'est pas appelé
    assert o.chemin == "deterministe" and "999" not in o.reponse and o.reponse
    o = ChatEngine(build_registry(), FakeChatModel(responses=["Answer with an invented figure: 999 999 DT."]), "test").answer(
        session, p, ChatIn(message="Does a 350 000 DT works contract fall under the simplified procedure? ach8al"))
    assert "999" not in o.reponse and o.reponse


def test_redaction_inventee_rejetee():
    """Mesuré le 29/11 : brouillon sans réponse, le LLM nommait une commission inexistante."""
    out = _out("Selon l'art. 58, la commission d'ouverture des offres siège valablement si la majorité des membres est présente.")
    llm = FakeChatModel(responses=["La commission départementale d'inspection douanière contrôle l'ouverture des plis."])
    texte, chemin = rediger(llm, out, "Quelle commission ouvre les offres ?", [], "français", 5)
    assert texte is None and chemin.startswith("secours (r")  # rédaction incomplète (art. 58 perdu) ou trop éloignée
    llm = FakeChatModel(responses=["Selon l'art. 58, la commission d'ouverture des offres siège valablement si la majorité des membres est présente."])
    assert rediger(llm, out, "Quelle commission ouvre les offres ?", [], "français", 5)[1] == "llm"


def test_redaction_incomplete_rejetee():
    """Mesuré le 09/12 : une liste de 5 marchés réduite à « 10 marchés en cours », un délai de 30 jours omis."""
    out = _out("Mandatement dans 30 jours ; paiement dans 15 jours.")
    llm = FakeChatModel(responses=["Le paiement intervient dans 15 jours."])
    texte, chemin = rediger(llm, out, "Quel est le délai de paiement ?", [], "anglais", 5)
    assert texte is None and chemin.startswith("secours (rédaction incomplète")


def test_reformulation_arabe_acceptee_chiffres_toujours_stricts():
    """CP3 : une bonne reformulation en arabe passe ; un chiffre ou un article ajouté reste refusé."""
    out = _out("Oui : 350 000 DT TTC de travaux entre dans la fourchette de la procédure simplifiée (200 000 à 500 000 DT TTC). "
               "Le choix appartient à l'acheteur public.")
    bon = "نعم، صفقة أشغال بقيمة 350 ألف دينار تدخل في مجال الإجراءات المبسطة (من 200 ألف إلى 500 ألف دينار)، والاختيار للمشتري العمومي."
    assert rediger(FakeChatModel(responses=[bon]), out, "صفقة أشغال 350 ألف دينار؟", [], "arabe", 5)[1] == "llm"
    faux = "نعم، حسب الفصل 77 السقف هو 600 ألف دينار."
    texte, chemin = rediger(FakeChatModel(responses=[faux]), out, "صفقة أشغال 350 ألف دينار؟", [], "arabe", 5)
    assert texte is None and "chiffres non sourcés" in chemin
    assert verifier_redaction("taux de 5 %", "pénalité 0,05 par jour") == []  # 5 % = 0,05


def test_millimes_pas_confondus_avec_des_milliers():
    """Mesuré le 29/11 : « 4800.000 DT » (millimes) traduit « 4800000 دينار » était accepté."""
    assert verifier_redaction("4800000 دينار", "Pénalités 4800.000 DT") == ["4800000"]
    assert verifier_redaction("4800 دينار", "Pénalités 4800.000 DT") == []
    assert verifier_redaction("350 ألف دينار", "350 000 DT") == []
