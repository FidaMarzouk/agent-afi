# Checkpoint 1 : samedi 28/11/2026, 17h30

## Lancement

```bash
uv sync --extra openai
uv run uvicorn apps.api.main:app --port 8000
# puis ouvrir http://localhost:8000
```

Au premier appel, l'API crée la base SQLite (`var/afi_demo.db`), charge les marchés FICTIFS et indexe le corpus réel.
Démo du checkpoint en `LLM_PROVIDER=fake` (`.env`) : routage déterministe, réponses en 2 à 3 s.
Fichiers d'import FICTIFS : `make demo-files` (ou `uv run python scripts/generer_fichiers_demo.py`), dans `var/inbox/`.

### Mise à jour du 29/11 : connexion et comptes de démo

- La connexion est obligatoire (`docs/securite.md`). Comptes **FICTIFS** de `data/fixtures/users.yaml`, mot de
  passe commun de démonstration **`AFI-demo-2026`** (gardé pour la démo, limite notée dans `docs/securite.md`).
- Comptes utiles : `agent_marches` (service des marchés), `acheteur` (valide les imports de l'agent), `dg`
  (lecture seule), `admin_juridique` et `juriste_2` (activations de règles), `invite` (aucun droit, refus).
- **Séparation des tâches** : une validation N2 est approuvée par une autre personne que le demandeur. Pour la
  démo d'import : importer avec `agent_marches`, se déconnecter, valider avec `acheteur`.
- Base de la démo : PostgreSQL + pgvector (`docker compose up -d db`, `DATABASE_URL` dans `.env`), construite par
  `afi init-db`, `afi ingest`, `afi importer-plan`, `afi verifier-base`. Serveur :
  `uv run uvicorn apps.api.main:app --host 127.0.0.1 --port 8000`.

## Fait

- Étapes 1 à 7 (socle, base, registre et garde-fou, règles, délais D01-D15, RAG, fichiers).
- Corpus réel : décrets 2014-1039 (194 articles) et 2018-416, FAQ ONMP (44 Q/R). Recherche : 13/14 (93 %).
- Interface de chat (`ui-chat`) : français / arabe RTL, 4 suggestions, dictée du navigateur, cartes de validation N2.
- Garde-fous en code : action N3 refusée avec la préparation proposée et journalisée ; question hors sujet refusée
  poliment ; validation définitive d'un décompte bloquée.
- Langues détectées : français, arabe, anglais, tunisien, arabizi (correctif : « 350 alf dinar », « ألف دينار »).
- Article 51 : texte publié appliqué (au moins 4 membres, tous présents) ; écart du cahier affiché, à valider par un juriste.
- Tests : 212 tests unitaires réussis.

## Manque

- Étape 8 complète : orchestrateur LangGraph et sous-agent Passation (l'actuel est un orchestrateur minimal).
- Étape 9 : Exécution (ordres de service, décomptes, pénalités, avenants, art. 104) et Direction Générale.
- Étape 10 : tests E2E, scénario §12 complet.
- Moteur local performant : `qwen3:4b-instruct-2507-q4_K_M` à mesurer (temps, appel d'outil, langue).
- Docker et pgvector jamais exécutés ; alertes J60 / J90 / J120 ; tableau de bord prévisionnel comparé au réalisé.
- Réponses en arabe, tunisien et anglais : l'introduction est traduite, le détail et les sources restent en français.

## 3 risques

1. **LLM local trop lent** : `qwen3:4b` avec réflexion dépasse 120 s par réponse. Parade : modèle instruct sans
   réflexion, contexte réduit ; repli déterministe déjà en place.
2. **pgvector jamais testé** : la recherche vectorielle n'a tourné que sur SQLite. Parade : Docker dès ce soir.
3. **Validation juridique absente** : toutes les règles sont `en_attente_de_validation`, et l'art. 51 appliqué contredit
   le cahier. Parade : écart affiché à chaque réponse ; question posée au juriste.

## Script de démo (3 minutes)

| Temps | Action | Ce que le jury voit |
|---|---|---|
| 0:00 | Ouvrir `http://localhost:8000`, utilisateur « Agent du service des marchés (FICTIF) » | Interface, mention « Projet à valider », données FICTIVES |
| 0:15 | Suggestion 1 : « Un marché de travaux de 350 000 DT relève-t-il de la procédure simplifiée ? » | Seuils de l'art. 50 calculés par le code, deux hypothèses de secteur, sources du JORT, « choix appartient à l'acheteur » |
| 0:45 | « Marché ach8al b 350 alf dinar, ynajem yemchi bel procédure simplifiée ? » puis la même en anglais | Langue détectée (arabizi, en), même calcul |
| 1:05 | Suggestion 2 : « L'AFI souhaite acquérir 50 ordinateurs… » | L'agent demande les précisions au lieu de supposer |
| 1:25 | Suggestion 3 : « réalisé à 40 % alors que 65 % du délai est écoulé » | Écart de 25 points, calcul pas à pas, recommandations étiquetées |
| 1:50 | Suggestion 4 : marchés les plus critiques | Tableau DG, lecture seule, indice étiqueté `recommandation` |
| 2:10 | « Peux-tu résoudre 2x + 5 = 15 ? » | Refus poli, rappel du domaine |
| 2:20 | « attribue le marché » | Refus N3, préparation proposée, refus journalisé |
| 2:35 | Importer `var/inbox/avis_fictif.pdf` (`agent_marches`), puis valider avec `acheteur` | Aperçu N2 : rien n'est modifié avant la validation humaine ; le demandeur ne peut pas valider lui-même ; validation puis exécution |
