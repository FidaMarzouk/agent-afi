# Clôture du jalon 1 : tout finir, publier, préparer le message à l'équipe

Exécute tout, dans l'ordre, sans t'arrêter. Arrête-toi seulement si une commande échoue deux fois. Ne commence pas les étapes 8 à 10. Garde le serveur du port 8000 en marche (relance-le toi-même quand la configuration change).

## 1. Vérifier que la collecte d'Iheb est entièrement ingérée
`data/corpus/collecte/textes/` contient 257 fichiers JSON. Confirme combien sont indexés par `uv run afi ingest`, lesquels sont écartés et pourquoi, et qu'une nouvelle ingestion ne crée pas de doublons. Note le résultat dans le journal. Le dépôt ne contient aucune donnée de contrats antérieurs : note-le comme point ouvert (si Iheb les pousse plus tard, une nouvelle ingestion suffira).

## 2. Clause de pénalités AFI introuvable
Avant BGE-M3, trouve pourquoi la recherche par mots-clés ne la retrouve pas, même avec « غرامات التأخير » ou « pénalités de retard » (filtre de confidentialité, langue, découpage, statut) et corrige la cause.

## 3. Recherche par le sens : BGE-M3 sur le processeur uniquement
- `uv sync --extra ml` avec torch pour processeur seulement : pas de version pour carte graphique, la carte reste pour Ollama.
- Dans `.env` : `EMBEDDING_PROVIDER=bge`, `RERANKER_PROVIDER=bge`, puis réindexe (`uv run afi ingest`).
- Mesure le temps d'indexation et la mémoire du serveur. Mesure aussi la qualité sur `data/corpus/questions_eval.yaml` (bon article dans les 5 premiers passages) avant et après.
- Vérifie que la clause de pénalités est retrouvée en français et en arabe.
- `.env.example` documente les deux réglages : `bge` sur une machine puissante, `fake` sur une petite machine.

## 4. Rapport des garde-fous
Relance le script qui génère `docs/rapport_garde_fous.md` (40/40 attendu) et corrige tout échec.

## 5. Vérification finale
- `uv run pytest -q` complet : tout vert.
- Relance le serveur sur le port 8000 avec la nouvelle configuration, puis teste dans le navigateur, connecté avec `agent_marches` : une question sur la clause de pénalités (FR puis AR), une question sur le plan prévisionnel, une question juridique sourcée, une action réservée refusée.

## 6. Publier
- Mets à jour docs/journal_de_travail.md, le tableau « Avancement » de CLAUDE.md et docs/MISE_A_JOUR_EQUIPE.md : `uv run afi ingest` lit automatiquement les 257 fichiers JSON de la collecte ; étape facultative BGE-M3 (`uv sync --extra ml`, `EMBEDDING_PROVIDER=bge`, `RERANKER_PROVIDER=bge`, puis `uv run afi ingest`) ; pas de données de contrats pour l'instant.
- Commit, PR, fusion dans `main`, push.
- Termine en affichant le texte final de la section « Message à envoyer » de docs/MISE_A_JOUR_EQUIPE.md, prêt à copier.
