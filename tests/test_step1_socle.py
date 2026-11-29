"""Étape 1 : socle, configuration, interface LLM, absence de réseau."""

import socket

import pytest
from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage, HumanMessage
from typer.testing import CliRunner

from apps.api.main import app as api_app
from apps.cli.main import app as cli_app
from core.config import Settings, get_settings
from core.llm import ConfidentialityError, FakeChatModel, LLMConfigError, ensure_llm_may_receive, get_chat_model
from tests.conftest import NetworkBlockedError


def test_defaults_use_fake_llm_and_fake_embeddings():
    s = get_settings()
    assert s.llm_provider == "fake"
    assert s.embedding_provider == "fake"
    assert isinstance(get_chat_model(s), FakeChatModel)


def test_api_key_never_shown(monkeypatch):
    monkeypatch.setenv("LLM_API_KEY", "sk-secret-123")
    s = Settings()
    assert "sk-secret-123" not in repr(s)
    assert "sk-secret-123" not in str(s.public_view())
    assert s.public_view()["llm_api_key"] == "définie"


def test_empty_key_in_env_counts_as_absent(monkeypatch):
    monkeypatch.setenv("LLM_API_KEY", "")
    s = Settings()
    assert s.llm_api_key is None
    assert s.public_view()["llm_api_key"] == "absente"


def test_env_example_loads_and_defaults_to_fake(tmp_path):
    from core.config import ROOT_DIR

    s = Settings(_env_file=ROOT_DIR / ".env.example")
    assert s.llm_provider == "fake" and s.llm_api_key is None
    assert s.llm_allowed_confidentiality == ["public"] and s.llm_allow_fictif is True


def test_real_provider_requires_model_and_key():
    with pytest.raises(LLMConfigError, match="LLM_MODEL"):
        get_chat_model(Settings(llm_provider="anthropic"))
    with pytest.raises(LLMConfigError, match="LLM_API_KEY"):
        get_chat_model(Settings(llm_provider="anthropic", llm_model="un-modele"))


def test_fake_llm_is_scripted_and_records_calls():
    llm = FakeChatModel(responses=["bonjour", AIMessage(content="", tool_calls=[{"name": "t", "args": {}, "id": "1"}])])
    assert llm.invoke([HumanMessage("salut")]).content == "bonjour"
    second = llm.bind_tools([]).invoke("x")
    assert second.tool_calls[0]["name"] == "t"
    assert llm.invoke("x").content.startswith("[FAUX LLM]")
    assert len(llm.calls) == 3


def test_confidential_data_blocked_from_llm():
    ensure_llm_may_receive("public")
    ensure_llm_may_receive("confidentiel", fictif=True)  # donnée fictive : autorisée (hackathon)
    with pytest.raises(ConfidentialityError):
        ensure_llm_may_receive("confidentiel")
    with pytest.raises(ConfidentialityError):
        ensure_llm_may_receive("interne")
    with pytest.raises(ConfidentialityError):
        ensure_llm_may_receive("confidentiel", fictif=True, settings=Settings(llm_allow_fictif=False))


def test_donnees_internes_afi_reservees_au_moteur_local():
    """Plan prévisionnel et clause AFI (`interne`) : moteur local seulement, même si `interne` est autorisé."""
    ok = ["public", "interne"]
    local = Settings(llm_provider="openai", llm_base_url="http://localhost:11434/v1", llm_allowed_confidentiality=ok)
    ensure_llm_may_receive("interne", settings=local)
    for url in ("https://openrouter.ai/api/v1", None):
        externe = Settings(llm_provider="openai", llm_base_url=url, llm_allowed_confidentiality=ok)
        ensure_llm_may_receive("public", settings=externe)
        with pytest.raises(ConfidentialityError):
            ensure_llm_may_receive("interne", settings=externe)


def test_network_is_blocked_in_unit_tests():
    with pytest.raises(NetworkBlockedError):
        socket.create_connection(("example.com", 80), timeout=1)


def test_api_health():
    r = TestClient(api_app).get("/health")
    assert r.status_code == 200
    assert r.json()["statut"] == "ok"
    assert r.json()["llm_provider"] == "fake"


def test_cli_info_hides_key(monkeypatch):
    monkeypatch.setenv("LLM_API_KEY", "sk-secret-456")
    result = CliRunner().invoke(cli_app, ["info"])
    assert result.exit_code == 0
    assert "sk-secret-456" not in result.output
    assert "llm_provider" in result.output
