# Jalon 1 : intégrer les données complètes d'Iheb, puis publier la version de référence de l'équipe

Contexte : Iheb a poussé sur GitHub l'ensemble des données collectées (avec l'accord de l'AFI). La version locale de ce dépôt contient tout notre travail depuis le clonage (charte, garde-fous, sécurité, style des réponses, CLAUDE.md, PROMPT_*.md, journal). Objectif : avoir sur `main` une version unique, complète et fonctionnelle, que toute l'équipe récupère. Ne commence pas les étapes 8 à 10 dans ce jalon.

## 1. Mettre de côté notre travail
`git status`. Commite tout travail en cours qui doit être gardé (sauf `data/corpus/afi/`, ignoré par git, voir 3). Rien ne doit être perdu.

## 2. Récupérer la dernière version d'Iheb
- `git fetch origin`, puis montre-moi `git log --oneline main..origin/main` et `git diff --stat main...origin/main`.
- Lis ses commits et ses nouveaux documents (rapport des données, catalogue, manifestes) pour savoir exactement quelles données sont arrivées : textes collectés, contrats antérieurs, volumes.
- Fusionne `origin/main` dans une branche `integration-donnees` partie de `main` (merge, jamais de reset ni de force).
- Règle de conflit :
  - nos décisions et nos règles l'emportent : CLAUDE.md (LLM local, langues, style des réponses, sources, documents AFI), PROMPT_*.md, docs/journal_de_travail.md, docs/points_ouverts.md, docs/securite.md, docs/grille_evaluation_jury.md, docs/rapport_garde_fous.md, docs/CHECKPOINT-1.md, la charte graphique et le code des quatre chantiers fusionnés (PR #4 à #7) ;
  - ses ajouts sur les données sont gardés (nouvelles sections, manifestes, catalogue, scripts d'import et de contrôle), réécrits si besoin pour ne pas contredire nos décisions ;
  - s'il a modifié un fichier de code que nous avons aussi modifié et que la fusion n'est pas évidente : arrête-toi et montre-moi les deux versions.
- Après la fusion, cherche les contradictions restantes entre ses fichiers et les nôtres (par exemple Haiku présenté comme moteur principal, langues sans l'anglais ni l'arabizi, labels) et corrige-les dans le sens de nos décisions.

## 3. Dossier `data/corpus/afi/`
Il est déjà en place : copie du dossier `C:\Users\HP\Downloads\afi` (clause de pénalités de retard AFI et plan prévisionnel 2026 mis à jour en septembre). Il est ignoré par git (`.gitignore`) et n'est jamais commité : l'équipe le reçoit à part. Vérifie que la ligne `.gitignore` est toujours présente après la fusion. Mets à jour la section « Décisions » de CLAUDE.md : le plan et la clause sont stockés localement dans `data/corpus/afi/`, importés dans la base locale avec la confidentialité `interne`, jamais commités, jamais envoyés à un moteur externe (Haiku compris) ; seul le modèle local peut les recevoir. Vérifie dans le code que les lignes importées portent bien ce niveau et que `LLM_ALLOWED_CONFIDENTIALITY` les bloque pour un fournisseur externe.

## 4. Construire la base et l'index (commandes d'Iheb)
```
uv sync --extra openai
uv run afi init-db
uv run afi ingest
uv run afi importer-plan
uv run afi verifier-base     # 0 ERREUR attendu
```
- Avant de lancer, vérifie quelle base vise `DATABASE_URL` (aujourd'hui `sqlite:///var/afi_demo.db`). La recherche hybride (plein texte arabe et français, pgvector) demande PostgreSQL : si les scripts d'Iheb le supposent, démarre la base Docker (`docker compose up -d db`) et utilise-la, puis fais pointer le serveur de démo sur la même base.
- Garde les embeddings actuels pour cette passe ; dis-moi combien de temps prendrait une indexation avec BGE-M3 (`uv sync --extra ml`, `EMBEDDING_PROVIDER=bge`) et ne la lance qu'après mon accord.
- Donne les chiffres : documents, passages, contrats, lignes du plan, anomalies, erreurs de `verifier-base`. Si `verifier-base` signale des erreurs, corrige-les à la source et relance.

## 5. Vérifier que tout fonctionne
- `uv run pytest -q` complet : tout vert. Signale les tests les plus lents (`--durations=15`) sans les supprimer.
- Relance le serveur de démo sur le port 8000 avec le nouveau code et la bonne base, puis teste dans le navigateur, connecté avec `agent_marches` : une question juridique sourcée, une question sur un contrat antérieur, une question sur le plan prévisionnel, et une action réservée refusée.

## 6. Deux décisions déjà prises
- Une validation N2 doit être approuvée par une personne différente du demandeur (séparation des tâches) ; ajoute le test.
- Mot de passe commun des comptes fictifs : gardé pour la démo, noté comme limite dans docs/securite.md. Mets à jour docs/CHECKPOINT-1.md (connexion et comptes de démo).

## 7. Publier la version de référence
- Mets à jour docs/journal_de_travail.md (ce jalon : données intégrées, chiffres, décisions) et le tableau « Avancement » de CLAUDE.md.
- Tests verts, puis PR `integration-donnees` → `main`, fusionnée ; pousse `main`.
- Rédige pour l'équipe, en français, un message court que j'enverrai : ce qui a changé, puis la marche à suivre (`git pull`, `uv sync --extra openai`, copier le dossier `afi` reçu à part dans `data/corpus/afi/`, les quatre commandes `afi`, les comptes de démo, le modèle local Ollama). Écris-le aussi dans docs/MISE_A_JOUR_EQUIPE.md.
