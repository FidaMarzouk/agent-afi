# Mise à jour de l'équipe : version de référence du 29/11/2026

## Checkpoint 2 (tag `cp2`, nuit du 29/11)

- **Mode réel** : le LLM local (Ollama) rédige, le code route et contrôle ; badge « LLM local actif » ou « mode
  secours » ; réponses en 6 à 15 s.
- **Voix locale intégrée** (travail d'Amen) : Whisper sur le processeur, langue détectée sur l'audio ; l'interface est
  entièrement en français (remarque du jury), la réponse suit la langue du message.
- **Historique par compte** côté serveur (recherche, renommer, supprimer) ; comptes en base privée
  (`uv run afi creer-compte`, administrateur seulement).
- **Interface** : thème clair et sombre, palette Ctrl+K, micro avec durée et niveau, affichage mobile.
- **Sécurité** : rapports dans `security/` ; la base Docker n'écoute plus que sur 127.0.0.1.
- **Démo en une commande** : `powershell -ExecutionPolicy Bypass -File scripts/demarrer_demo.ps1`
  (`docs/CHECKPOINT-2.md` : script de démo, pannes et replis).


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
   `DATABASE_URL=postgresql+psycopg://afi:afi@127.0.0.1:5432/afi`. Sans Docker (Mac), garder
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

9. Voix locale (facultatif, machine de 16 Go) : `uv sync --extra openai --extra ml --extra voix` ; les modèles
   `small` se téléchargent au premier usage (puis `HF_HUB_OFFLINE=1`). Sans cet extra, `STT_PROVIDER=navigateur`.
10. Après `git pull` sur une base existante : `uv run afi init-db` (crée la table `identifiants`).

## Message à envoyer

> Bonjour à tous, `main` est à jour (tag `cp2`) : c'est la version du checkpoint 2. Nouveautés : le LLM local rédige
> les réponses sous contrôle (repli automatique sinon), la voix locale d'Amen est intégrée, l'interface est toute en
> français avec la langue de réponse automatique, l'historique est gardé par compte, thème sombre et palette Ctrl+K.
> Pour l'avoir : `git pull`, `uv sync --extra openai --extra ml --extra voix`, puis `uv run afi init-db`.
> Démo en une commande sur le PC de démo : `powershell -ExecutionPolicy Bypass -File scripts/demarrer_demo.ps1`.
> Le script de démo de 3 minutes et les replis sont dans `docs/CHECKPOINT-2.md`. Comptes FICTIFS inchangés.
