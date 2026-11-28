"""API minimale. Étape 1 : santé et configuration publique."""

from fastapi import FastAPI

from core.config import get_settings

app = FastAPI(title="Agent IA AFI (core)", version="0.1.0")


@app.get("/health")
def health() -> dict:
    s = get_settings()
    return {
        "statut": "ok",
        "env": s.app_env,
        "llm_provider": s.llm_provider,
        "avertissement": "Prototype hackathon : textes publics et données fictives uniquement.",
    }
