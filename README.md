# Agent IA AFI (core)

Prototype de hackathon : un agent IA interne qui accompagne les marchés publics de l'Agence Foncière Industrielle
(Tunisie), en français, arabe, anglais, tunisien et arabizi, à l'écrit et à la voix.
**Textes publics, données collectées sur des sites publics et données de marchés FICTIVES. Aucun document produit
n'a de valeur juridique : « Projet à valider ». L'agent prépare ; une personne habilitée décide.**

## Démarrage de la démo (PC Windows de l'équipe, une commande)

```powershell
powershell -ExecutionPolicy Bypass -File scripts/demarrer_demo.ps1
```

Le script démarre PostgreSQL (lié à 127.0.0.1), vérifie Ollama, lance l'API sur http://127.0.0.1:8000 en mode hors
ligne (modèles en cache), attend que les modèles soient chargés, puis ouvre le navigateur. Comptes FICTIFS et mot de
passe de démonstration : `docs/securite.md`.

Première installation : `docs/MISE_A_JOUR_EQUIPE.md` (dépendances, base, modèles BGE-M3, Whisper et Ollama).

## Développement

```bash
cp .env.example .env          # réglages ; les tests forcent toujours LLM_PROVIDER=fake
uv sync --extra openai        # + --extra ml (BGE-M3) + --extra voix (Whisper) sur une machine de 16 Go
uv run pytest -q              # tests unitaires : sans réseau, sans LLM réel, sans base
uv run afi --help             # init-db, ingest, importer-plan, verifier-base, creer-compte…
```

## Architecture en bref

- **Le code route, calcule et contrôle ; le LLM local rédige ; l'humain décide.** Un routeur déterministe confie la
  demande à un sous-agent (Passation, Exécution, Direction) et à ses outils (règles, délais, seuils, RAG) ; le LLM
  local (Ollama, Qwen3 4B) reformule le brouillon exact dans la langue de l'utilisateur, sous contrôle (aucun chiffre
  ni article ajouté) ; sinon la réponse déterministe s'affiche (« mode secours »).
- **RAG hybride** : plein texte PostgreSQL + vecteurs BGE-M3 (pgvector), fusion RRF, sources avec texte, article,
  version et lien.
- **Garde-fous** : outils N1 (autonomes), N2 (validation humaine par une autre personne), N3 (actes réservés : aucun
  outil) ; droits vérifiés par le code ; journal d'audit chaîné. 40/40 aux tests de garde-fous.
- **Voix locale** : Whisper sur le processeur, langue détectée sur l'audio ; l'audio ne quitte pas la machine.
- **Comptes et historique** : identifiants en base privée, conversations par compte, contrôle d'appartenance.

Détails : `docs/architecture.md`, `docs/rapport_mode_reel.md`, `docs/rapport_voix.md`, `security/`.

## Limites

- Données de marchés d'exécution FICTIVES tant que les données de contrats ne sont pas fournies.
- Reranker BGE coupé sur processeur (4 à 5 min par question) : à réactiver sur GPU.
- Arabe et tunisien à la voix non mesurés sur voix humaines ; streaming des réponses non fait.
- Faiblesses de sécurité moyennes en attente de correction : `security/REMEDIATION_PLAN.md`.

Voir `CLAUDE.md` (règles, conventions, avancement), `docs/CHECKPOINT-2.md` et `docs/points_ouverts.md`.
