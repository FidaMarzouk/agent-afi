# Mise à jour de l'équipe : version de référence du 29/11/2026

## Ce qui a changé

- `main` contient tout : les données d'Iheb (collecte HAICOP, décrets, FAQ ONMP), l'interface de chat (charte AFI,
  FR / AR), les garde-fous testés de bout en bout, la sécurité (connexion obligatoire) et le style des réponses.
- La base complète tourne sous PostgreSQL + pgvector : 272 documents, 5 382 passages, plan 2026 (31 lignes),
  0 erreur d'intégrité.
- Le plan prévisionnel 2026 et la clause de pénalités AFI sont des données **internes** : jamais dans git, jamais
  envoyées à un moteur externe (Haiku compris). Seul le modèle local Ollama peut les recevoir.
- Le chat répond sur le plan prévisionnel (« Que prévoit le plan prévisionnel 2026 ? »).
- Une validation N2 doit être approuvée par une autre personne que le demandeur.
- `uv run afi ingest` lit automatiquement les 257 fichiers JSON de la collecte.
- La clause de pénalités AFI est retrouvée en français et en arabe.
- Pas encore de données de contrats : si elles arrivent, une nouvelle ingestion suffit.

## Marche à suivre

1. Récupérer le code et les dépendances :
   ```bash
   git pull
   uv sync --extra openai
   ```
2. Copier le dossier `afi` reçu à part (clause de pénalités, plan 2026) dans `data/corpus/afi/`. Ne jamais le
   commiter (il est dans `.gitignore`).
3. Base de données : PostgreSQL via Docker (`docker compose up -d db`), puis dans `.env` :
   `DATABASE_URL=postgresql+psycopg://afi:afi@localhost:5432/afi`. Sans Docker (Mac), garder
   `sqlite:///var/afi_demo.db` : tout fonctionne, sans la recherche plein texte PostgreSQL.
4. Construire la base :
   ```bash
   uv run afi init-db
   uv run afi ingest
   uv run afi importer-plan
   uv run afi verifier-base     # 0 ERREUR attendu
   ```
5. Lancer la démo : `uv run uvicorn apps.api.main:app --host 127.0.0.1 --port 8000`, puis http://127.0.0.1:8000.
6. Comptes de démo (FICTIFS), mot de passe commun **`AFI-demo-2026`** :
   `agent_marches` (service des marchés), `acheteur` (valide les demandes de l'agent), `dg` (lecture seule),
   `admin_juridique` et `juriste_2` (règles internes), `invite` (aucun droit).
7. Recherche par le sens BGE-M3 (facultatif, machine de 16 Go ou plus, pas sur le Mac Intel) :
   ```bash
   uv sync --extra openai --extra ml
   ```
   puis dans `.env` : `EMBEDDING_PROVIDER=bge`, `RERANKER_PROVIDER=fake` (le reranker `bge` prend 4 à 5 min par
   question sur processeur), puis `uv run afi ingest` (1 h 33 sur processeur). Sans cette étape, `fake` donne le
   même score à l'évaluation (13/14).
8. Modèle local (facultatif, la démo tourne en `LLM_PROVIDER=fake`) : installer Ollama, puis
   ```bash
   ollama pull qwen3:4b-instruct-2507-q4_K_M
   ollama create afi-qwen3-4b -f ollama/Modelfile
   ```
   et dans `.env` : `LLM_PROVIDER=openai`, `LLM_MODEL=afi-qwen3-4b`, `LLM_BASE_URL=http://localhost:11434/v1`.

## Message à envoyer

> Bonjour à tous, `main` est à jour : c'est la version de référence. Elle réunit les données d'Iheb, l'interface
> FR / AR, les garde-fous, la sécurité et le style des réponses. Pour l'avoir : `git pull`, `uv sync --extra openai`,
> copiez le dossier `afi` que je vous envoie à part dans `data/corpus/afi/` (jamais dans git), puis
> `uv run afi init-db`, `uv run afi ingest`, `uv run afi importer-plan`, `uv run afi verifier-base` (0 erreur
> attendu). Base : PostgreSQL via `docker compose up -d db` (sinon SQLite par défaut). Démo :
> `uv run uvicorn apps.api.main:app --host 127.0.0.1 --port 8000`, comptes FICTIFS (`agent_marches`, `acheteur`,
> `dg`…), mot de passe `AFI-demo-2026`. `uv run afi ingest` lit tout seul les 257 fichiers JSON de la collecte.
> Facultatif (machine puissante, pas sur Mac Intel) : BGE-M3 avec `uv sync --extra ml`, `EMBEDDING_PROVIDER=bge`,
> `RERANKER_PROVIDER=fake` (le reranker `bge` est trop lent sur processeur), puis `uv run afi ingest` (1 h 30).
> Pas encore de données de contrats. Une validation doit être faite par une autre personne que le demandeur.
> Modèle local : Ollama, `afi-qwen3-4b` (voir `docs/MISE_A_JOUR_EQUIPE.md`). Le plan et la clause AFI ne partent
> jamais vers un moteur externe.
