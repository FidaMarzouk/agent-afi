# Guide de l'équipe : récupérer la version de référence et ajouter son travail sans toucher au socle

Ce guide se donne tel quel à votre session Claude Code. Ouvrez un terminal dans le dossier du dépôt `agent-afi`, lancez `claude`, puis tapez :

```
Lis docs/GUIDE_EQUIPE.md en entier. Fais les étapes 1 à 3 dans l'ordre. Ensuite, ajoute mon travail en respectant strictement l'étape 4 : <décrivez ici votre travail>. Termine par les étapes 5 et 6. Arrête-toi si une commande échoue deux fois ou si une modification du socle te semble nécessaire.
```

---

## Le principe en une phrase

`main` est la version de référence de l'équipe. Votre travail s'y **ajoute** : nouveaux fichiers, dans votre propre branche, livrés par une pull request. Vous ne modifiez pas le socle (règles, base de connaissances, scripts, code existant, documents de référence).

---

## Étape 1 : mettre sa copie à jour sans rien perdre

Dans le dossier du dépôt :

```bash
git status
```

S'il y a des changements locaux à garder, mettez-les de côté avec `git stash` (ils reviennent avec `git stash pop`) ou commitez-les sur votre propre branche. Ensuite :

```bash
git checkout main
git pull
uv sync --extra openai
```

Pas encore le dépôt ? `git clone https://github.com/Iheeeb/agent-afi.git`, puis `cd agent-afi` et `uv sync --extra openai`.

## Étape 2 : installer la base et vérifier que tout marche

1. **Données internes AFI.** Copiez le dossier `afi` reçu de Sifu dans `data/corpus/afi/`. Il doit contenir `clause_penalites_retard_afi.docx` et `plan_previsionnel_2026_maj_septembre.xlsx`. Ce dossier est dans `.gitignore` : ne le commitez jamais.
2. **Configuration.** Copiez `.env.example` en `.env` s'il n'existe pas.
   - Avec Docker : `docker compose up -d db`, puis dans `.env` : `DATABASE_URL=postgresql+psycopg://afi:afi@127.0.0.1:5432/afi`.
   - Sans Docker : gardez `DATABASE_URL=sqlite:///var/afi_demo.db`.
   - Petite machine : `EMBEDDING_PROVIDER=fake` et `RERANKER_PROVIDER=fake`. Machine puissante : `uv sync --extra ml`, puis `bge` pour les deux.
3. **Construire la base :**
   ```bash
   uv run afi init-db
   uv run afi ingest            # lit automatiquement tous les JSON de data/corpus/collecte/textes
   uv run afi importer-plan
   uv run afi verifier-base     # 0 ERREUR attendu
   ```
4. **Tester :**
   ```bash
   uv run pytest -q             # tout doit être vert
   uv run uvicorn apps.api.main:app --host 127.0.0.1 --port 8000
   ```
   Ouvrez http://127.0.0.1:8000. Comptes FICTIFS, mot de passe commun `AFI-demo-2026` : `agent_marches`, `acheteur`, `dg`, `admin_juridique`, `juriste_2`, `invite`.

Si un test échoue **avant** toute modification de votre part, ne le corrigez pas : prévenez Sifu, c'est un problème de la version de référence.

## Étape 3 : créer sa branche

```bash
git checkout -b <prenom>-<sujet>
```

Exemple : `emna-interface`, `iheb-voix-locale`.

## Étape 4 : ajouter son travail, sans toucher au socle

### Ce que vous pouvez faire
- Créer de **nouveaux fichiers** pour votre sujet, par exemple :
  - un module dans un nouveau dossier : `tools/<votre_sujet>/` ;
  - un endpoint dans un nouveau fichier : `apps/api/routes_<votre_sujet>.py` (un `APIRouter`) ;
  - vos tests : `tests/test_<votre_sujet>.py` ;
  - vos données d'évaluation : `data/eval/<votre_sujet>/` ;
  - votre documentation : `docs/<votre_sujet>.md`.
- Brancher votre travail aux **points d'extension**, avec une ou deux lignes ajoutées, rien de supprimé :
  - un nouvel outil : une ligne d'enregistrement dans `tools/registry.py` ;
  - un nouvel endpoint : une ligne `app.include_router(...)` dans `apps/api/main.py` ;
  - une dépendance : un **nouvel** extra dans `pyproject.toml` (par exemple `[project.optional-dependencies] voix = [...]`), versions fixées, puis `uv lock` ; les versions existantes ne changent pas ;
  - une variable de configuration : ajoutée à la fin de `.env.example` et lue dans votre propre module ;
  - le journal : une nouvelle entrée **à la fin** de `docs/journal_de_travail.md`, sans modifier les entrées existantes.

### Ce que vous ne modifiez pas (le socle)
- Règles et décisions : `CLAUDE.md`, les `PROMPT_*.md`, `docs/architecture.md`, `docs/points_ouverts.md`, `docs/securite.md`, `docs/grille_evaluation_jury.md`, les `docs/rapport_*.md`, `docs/CHECKPOINT-*.md`, `docs/MISE_A_JOUR_EQUIPE.md`.
- Base de connaissances et règles métier : tout `data/corpus/` (ni modification, ni suppression), `rules/*.yaml`, `templates/`, `data/fixtures/`.
- Code existant : `core/`, `security/`, `rag/`, les modules existants de `tools/` et de `agents/`, `apps/cli/`, et le reste de `apps/api/main.py`.
- Tests existants : `tests/` (vous ajoutez les vôtres, vous ne modifiez pas les autres).
- Configuration commune : versions déjà fixées dans `pyproject.toml`, `docker-compose.yml`, `Dockerfile`, `Makefile`, `.gitignore` (ajout en fin de fichier seulement).
- L'interface `apps/api/static/` appartient au jalon 3 : n'y touchez que si c'est votre jalon, sinon coordonnez-vous avec la personne qui le porte.

### Si une modification du socle vous semble vraiment nécessaire
Ne la faites pas. Décrivez-la à la fin de `docs/DEMANDES_DE_CHANGEMENT.md` (créez le fichier s'il n'existe pas) : quel fichier, quel changement, pourquoi. Sifu décide.

### Règles du projet, toujours valables (détail dans `CLAUDE.md`)
- Aucune donnée interne de l'AFI vers un service externe ; le modèle de langue est local (Ollama).
- Tout contenu inventé est marqué `FICTIF` ; rien n'est inventé dans les textes juridiques, seuils ou délais.
- Aucun secret dans le dépôt (`.env` n'est jamais commité).
- Aucun outil pour les actions réservées à l'humain (attribuer, signer, payer, notifier, éliminer, valider définitivement un décompte).

## Étape 5 : vérifier avant de pousser

```bash
uv run pytest -q
uv run afi verifier-base
git fetch origin
git diff --name-status origin/main...HEAD
```

- Tous les tests passent, y compris les anciens, sans en avoir modifié aucun.
- `verifier-base` : 0 erreur.
- Dans la dernière liste, les lignes `A` sont vos nouveaux fichiers. Les lignes `M` (fichiers existants modifiés) ne doivent concerner que les points d'extension de l'étape 4. Aucune ligne `D` (fichier supprimé).

## Étape 6 : livrer

```bash
git merge origin/main        # récupérer ce qui a changé sur main pendant votre travail
uv run pytest -q             # relancer les tests après la fusion
git push -u origin <prenom>-<sujet>
```

Ouvrez une pull request vers `main` et prévenez Sifu. Ne poussez jamais directement sur `main` et ne forcez jamais un push.

En cas de conflit pendant la fusion :
- sur un fichier du socle, gardez la version de `main` ;
- sur vos propres fichiers, gardez la vôtre ;
- sur du code partagé, arrêtez-vous et demandez à Sifu.
