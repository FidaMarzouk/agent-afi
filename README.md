# Agent IA AFI (core)

Prototype de hackathon pour un agent IA qui accompagne les marchés publics de l'Agence Foncière Industrielle.
**Textes publics et données fictives uniquement. Aucun document produit n'a de valeur juridique : « Projet à valider ».**

## Démarrage
```bash
cp .env.example .env          # renseigner LLM_PROVIDER, LLM_MODEL, LLM_API_KEY (optionnel : fake par défaut)
uv sync                       # Python 3.11+
make test                     # tests unitaires (sans réseau, sans LLM, sans base)
make up                       # PostgreSQL + pgvector + API (Docker)
make test-docker              # tous les tests, y compris intégration, dans Docker
```

Choix du LLM : `LLM_PROVIDER=anthropic` (installer `uv sync --extra anthropic`) ou `openai` (`--extra openai`),
ou tout fournisseur accepté par `langchain.chat_models.init_chat_model`.

Voir `CLAUDE.md` (règles, conventions, avancement), `docs/architecture.md` et `docs/points_ouverts.md`.
