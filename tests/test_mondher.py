"""correctifs-dg 6 : l'assistant s'appelle Mondher (منذر) ; il se présente dans la langue de la question."""

import pytest
from fastapi.testclient import TestClient

from agents.orchestrator.chat import ChatEngine, ChatIn
from apps.api.main import V2_INDEX, app
from core.context import load_principal
from tools.registry import build_registry


@pytest.mark.parametrize("question,attendu", [
    ("Qui es-tu ?", "Je suis Mondher (منذر), l'assistant des marchés publics de l'AFI"),
    ("Who are you?", "I am Mondher (منذر), the AFI public procurement assistant"),
    ("من أنت؟", "أنا منذر (Mondher)، مساعد الصفقات العمومية"),
    ("شكون إنت؟", "أنا منذر"),
    ("chkoun enti ?", "Ana Mondher (منذر)"),
])
def test_presentation_dans_la_langue_de_la_question(session, question, attendu):
    o = ChatEngine(build_registry()).answer(session, load_principal(session, "agent_marches"), ChatIn(message=question))
    assert o.intention == "presentation" and attendu in o.reponse and not o.hors_sujet


def test_nom_et_logo_dans_la_nouvelle_interface():
    if not V2_INDEX.exists():
        pytest.skip("build de l'interface v2 absent")
    c = TestClient(app)
    html = c.get("/").text
    assert "<title>Mondher · منذر · AFI</title>" in html and 'href="/v2/brand/mondher.svg"' in html
    logo = c.get("/v2/brand/mondher.svg")
    assert logo.status_code == 200 and b"<svg" in logo.content
