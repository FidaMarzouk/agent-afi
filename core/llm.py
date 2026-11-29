"""Interface LLM interchangeable.

Le LLM comprend et rédige ; il ne calcule pas, ne contrôle pas et ne décide pas.
Le fournisseur est choisi par LLM_PROVIDER :
- "fake" : FakeChatModel, réponses scriptées, aucun appel réseau (tests) ;
- tout autre fournisseur supporté par langchain.chat_models.init_chat_model
  ("anthropic", "openai", ...), avec LLM_MODEL et LLM_API_KEY.
"""

from collections.abc import Sequence
from typing import Any

from langchain_core.callbacks import CallbackManagerForLLMRun
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage
from langchain_core.outputs import ChatGeneration, ChatResult
from pydantic import Field

from core.config import Settings, get_settings


class LLMConfigError(RuntimeError):
    """Configuration LLM incomplète ou invalide."""


class ConfidentialityError(PermissionError):
    """Donnée trop confidentielle pour le moteur LLM configuré."""


class FakeChatModel(BaseChatModel):
    """Faux LLM déterministe : renvoie les messages scriptés dans l'ordre.

    `responses` peut contenir des chaînes ou des AIMessage (avec tool_calls).
    Quand la liste est épuisée, renvoie `default`.
    """

    responses: list[Any] = Field(default_factory=list)
    default: str = "[FAUX LLM] aucune réponse scriptée."
    calls: list[list[BaseMessage]] = Field(default_factory=list)

    @property
    def _llm_type(self) -> str:
        return "fake-afi"

    def bind_tools(self, tools: Sequence[Any], **kwargs: Any) -> "FakeChatModel":
        return self

    def _generate(
        self,
        messages: list[BaseMessage],
        stop: list[str] | None = None,
        run_manager: CallbackManagerForLLMRun | None = None,
        **kwargs: Any,
    ) -> ChatResult:
        self.calls.append(list(messages))
        nxt = self.responses.pop(0) if self.responses else self.default
        msg = nxt if isinstance(nxt, AIMessage) else AIMessage(content=str(nxt))
        return ChatResult(generations=[ChatGeneration(message=msg)])


def get_chat_model(settings: Settings | None = None) -> BaseChatModel:
    s = settings or get_settings()
    if s.llm_provider == "fake":
        return FakeChatModel()
    if not s.llm_model:
        raise LLMConfigError("LLM_MODEL est requis lorsque LLM_PROVIDER n'est pas 'fake'.")
    if s.llm_api_key is None:
        raise LLMConfigError("LLM_API_KEY est requis : renseignez-la dans .env (voir .env.example).")
    from langchain.chat_models import init_chat_model

    kwargs: dict[str, Any] = {"temperature": s.llm_temperature, "api_key": s.llm_api_key.get_secret_value(),
                              "max_tokens": s.llm_max_tokens, "timeout": s.llm_timeout_s + 5}
    if s.llm_base_url:
        kwargs["base_url"] = s.llm_base_url
    try:
        return init_chat_model(s.llm_model, model_provider=s.llm_provider, **kwargs)
    except ImportError as exc:  # paquet du fournisseur non installé
        raise LLMConfigError(
            f"Paquet manquant pour le fournisseur '{s.llm_provider}' : installez l'extra correspondant "
            f"(ex. uv sync --extra {s.llm_provider})."
        ) from exc
    except ValueError as exc:
        raise LLMConfigError(str(exc)) from exc


def engine_is_local(s: Settings) -> bool:
    """Moteur sur ce poste (faux LLM, ou API sur localhost comme Ollama) : seul autorisé hors données publiques."""
    from urllib.parse import urlparse

    return s.llm_provider == "fake" or (urlparse(s.llm_base_url or "").hostname or "") in ("localhost", "127.0.0.1", "::1")


def ensure_llm_may_receive(confidentialite: str, fictif: bool = False, settings: Settings | None = None) -> None:
    """Règle 10 : bloque l'envoi au LLM d'une donnée de confidentialité non autorisée.

    Hackathon : une donnée marquée FICTIVE peut être envoyée si LLM_ALLOW_FICTIF=true.
    """
    s = settings or get_settings()
    if fictif and s.llm_allow_fictif:
        return
    if confidentialite != "public" and not engine_is_local(s):
        raise ConfidentialityError(
            f"Donnée '{confidentialite}' : seul le moteur local peut la recevoir (moteur '{s.llm_provider}', "
            f"adresse {s.llm_base_url or 'par défaut du fournisseur'})."
        )
    if confidentialite not in s.llm_allowed_confidentiality:
        raise ConfidentialityError(
            f"Confidentialité '{confidentialite}' non autorisée vers le moteur '{s.llm_provider}' "
            f"(autorisées : {', '.join(s.llm_allowed_confidentiality)})."
        )


ETAT_LLM: dict = {"etat": "inconnu", "prechauffage": set()}  # tâches de préchauffage terminées : llm, rag, voix  # « LLM local actif » ou « mode secours » : badge de l'interface (/api/info)


def prechauffer_llm(s: Settings | None = None) -> None:
    """Charge le modèle Ollama et le garde en mémoire (keep_alive long) ; met à jour l'état affiché."""
    s = s or get_settings()
    if s.llm_provider == "fake":
        ETAT_LLM["etat"] = "mode secours (routage déterministe)"
        ETAT_LLM["prechauffage"].add("llm")
        return
    import httpx

    base = (s.llm_base_url or "").removesuffix("/").removesuffix("/v1")
    try:
        if engine_is_local(s) and ":11434" in base:  # Ollama : API native pour keep_alive
            httpx.post(f"{base}/api/generate", json={"model": s.llm_model, "prompt": "Bonjour", "keep_alive": "6h",
                                                          "stream": False, "options": {"num_predict": 1}},
                       timeout=120).raise_for_status()
        ETAT_LLM["etat"] = "LLM local actif" if engine_is_local(s) else "LLM externe actif"
    except Exception:
        ETAT_LLM["etat"] = "mode secours"
    ETAT_LLM["prechauffage"].add("llm")


def _prechauffer_recherche() -> None:
    """Charge le modèle de vecteurs (BGE-M3 : ~20 s) avant la première question."""
    try:
        from rag.embeddings import get_embedder

        get_embedder().embed(["préchauffage"])
    except Exception:  # extra ml absent : la recherche le signalera à la première question
        pass
    ETAT_LLM["prechauffage"].add("rag")


def prechauffer_llm_en_fond() -> None:
    import threading

    threading.Thread(target=prechauffer_llm, name="prechauffage-llm", daemon=True).start()
    threading.Thread(target=_prechauffer_recherche, name="prechauffage-rag", daemon=True).start()
