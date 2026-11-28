# Journal de travail : construction du core de l'Agent IA AFI

> Ce document est destiné à l'équipe. Il explique **ce qui a été construit, dans quel ordre, pourquoi, et
> comment le vérifier**. Il est mis à jour à la fin de chaque étape. Pour les règles et les commandes, voir aussi
> `CLAUDE.md` ; pour les questions non tranchées, `docs/points_ouverts.md`.

## 1. Méthode de travail

Le core est construit en 10 étapes. Chaque étape suit le même cycle :

```mermaid
flowchart LR
    A[Annonce de l'étape] --> B[Code + tests]
    B --> C[Exécution réelle des tests]
    C --> D[Mise à jour doc : CLAUDE.md, ce journal]
    D --> E[Commit git dédié]
    E --> F[Validation par la responsable]
    F --> A
```

Principes appliqués partout :

- **Le LLM rédige, le code calcule et bloque, l'humain décide.** Toute règle (seuil, délai, droit) est dans du
  code déterministe ou dans un fichier YAML, jamais dans un prompt.
- **Rien n'est inventé.** Une valeur absente des sources vaut `a_confirmer` et est affichée comme telle.
- **Tout est fictif** pendant le hackathon et marqué `FICTIF` (marchés, utilisateurs, formules, calendrier).
- **Les tests unitaires tournent sans réseau, sans LLM réel et sans base PostgreSQL** (SQLite en mémoire). Un test
  qui tenterait un appel réseau échoue automatiquement (`tests/conftest.py`).
- Un commit par étape : `git log` permet de relire le travail étape par étape.

## 2. Enchaînement cible d'une demande

Ce schéma montre où chaque brique s'insère. Les étapes qui la construisent sont indiquées entre crochets.

```mermaid
flowchart TB
    U[Utilisateur : CLI / API  [1, 10]] --> P[Contexte utilisateur construit par le serveur  [2]]
    P --> O[Orchestrateur LangGraph  [8]]
    O --> SA[Sous-agents Passation / Exécution / Direction  [8, 9]]
    SA --> G[Garde-fou unique : droits, niveau N1/N2, journal  [3]]
    G --> T1[Règles : seuils, commissions, quorum  [4]]
    G --> T2[Délais D01–D15  [5]]
    G --> T3[RAG juridique sourcé  [6]]
    G --> T4[Fichiers : import, extraction, export  [7]]
    G --> T5[Données des marchés  [2]]
    G -. N2 .-> V[Validation humaine explicite]
    G --> J[(Journal d'audit)]
```

Points clés pour comprendre l'architecture :

1. **Le contexte utilisateur (`Principal`)** est fabriqué par le serveur à partir de la base. Il est immuable :
   le LLM ne peut ni le créer ni le modifier, donc ne peut pas s'attribuer de droits.
2. **Tout appel d'outil passe par un point unique** (étape 3), qui vérifie les droits, applique le niveau
   (N1 = exécution, N2 = aperçu + validation humaine) et journalise.
3. **Les actions réservées à l'humain (N3 : attribuer, signer, payer…) n'ont aucun outil.** Il n'existe donc
   aucun chemin de code pour les exécuter.

## 3. Journal des étapes

### Étape 1 : socle (commit `84e76bc`)

**Objectif** : un projet qui démarre et se teste en une commande, avec un LLM interchangeable.

| Élément | Fichier | Rôle |
|---|---|---|
| Configuration | `core/config.py` | Variables d'environnement / `.env` ; la clé API n'est jamais affichée |
| Interface LLM | `core/llm.py` | `LLM_PROVIDER=fake` (faux LLM scripté, tests) ou un vrai fournisseur via `init_chat_model` |
| Confidentialité | `core/llm.py` (`ensure_llm_may_receive`) | Refuse d'envoyer au LLM une donnée d'un niveau non autorisé (règle 10) |
| Docker | `docker-compose.yml`, `Dockerfile` | PostgreSQL 18 + pgvector 0.8.7, API, service de tests |
| Commandes | `Makefile` | `make test`, `make up`, `make test-docker` |
| API / CLI | `apps/api/main.py`, `apps/cli/main.py` | `/health`, `afi info` |

**Où mettre la clé API** : copier `.env.example` en `.env`, remplir `LLM_PROVIDER`, `LLM_MODEL`, `LLM_API_KEY`,
puis `uv sync --extra <fournisseur>`.

**Vérification** : `make test`. Docker n'a pas été exécuté sur la machine de développement (pas de Docker
installé) : `make up && make test-docker` reste à lancer sur une autre machine.

### Étape 2 : schémas, base, marchés fictifs

**Objectif** : une base de marchés fictifs, lisible **uniquement selon les droits**.

| Élément | Fichier | Rôle |
|---|---|---|
| Contrat de réponse | `core/schemas.py` | `ReponseSousAgent` (réponse, étiquette, sources, calculs, actions, manques, avertissements) ; `Source` vaut `a_confirmer` par défaut |
| Tables | `core/models.py` | `users`, `markets`, `market_events` (portables PostgreSQL / SQLite) |
| Contexte | `core/context.py` | `Principal` immuable chargé depuis la base |
| Droits | `security/permissions.py` | Lecture d'un marché si : au moins un rôle, niveau de confidentialité suffisant, direction autorisée |
| Consultation | `tools/markets/service.py` | `search_markets` (filtre SQL appliqué **avant** la recherche), `get_market` |
| Données | `data/fixtures/*.yaml` | 9 utilisateurs et 5 marchés **FICTIFS** |

**Les 5 marchés fictifs** (choisis pour couvrir les scénarios de test et de démo) :

| Id | Nature / montant TTC | Phase | Sert à tester |
|---|---|---|---|
| M-FICTIF-2026-001 | Travaux, 350 000 DT | préparation | Démo : procédure simplifiée ? |
| M-FICTIF-2026-002 | Études TIC, 150 000 DT, confidentiel | évaluation | Gel des critères, confidentialité |
| M-FICTIF-2025-003 | Travaux, 480 000 DT | exécution | Délais contractuels, pénalités (formule FICTIVE) |
| M-FICTIF-2024-004 | Fournitures, 250 000 DT | règlement définitif | Article 104 (D13/D14) |
| M-FICTIF-2026-005 | Fournitures TIC, 180 000 DT, confidentiel | programmation | Refus d'accès par direction |

**Choix de conception à connaître** :

- Un marché inexistant et un marché non autorisé renvoient **le même message** (« introuvable ou non autorisé ») :
  on ne révèle pas l'existence d'un marché à quelqu'un qui n'y a pas droit.
- Le champ `procedure` d'un marché n'est jamais rempli par l'agent : choisir la procédure est une décision humaine.
- Règle 10 précisée : `confidentialite` est un niveau (`public`, `interne`, `confidentiel`). Les données marquées
  fictives peuvent aller au LLM pendant le hackathon (`LLM_ALLOW_FICTIF=true`), les autres seulement si leur niveau
  est dans `LLM_ALLOWED_CONFIDENTIALITY` (par défaut : `public`).

**Vérification** : `make test` ; tests dans `tests/test_step2_donnees.py` (accès par direction, par niveau,
utilisateur sans droit, messages indistincts, contexte immuable).

## 4. Prochaines étapes

| N° | Étape | Ce que l'équipe pourra en faire |
|---|---|---|
| 3 | Registre d'outils, garde-fou, journal | Brancher n'importe quel outil avec ses droits et son niveau |
| 4 | Seuils art. 50, commissions, quorum | Répondre à « ce marché relève-t-il de la procédure simplifiée ? » |
| 5 | Délais D01–D15 | Calcul d'échéances pas à pas |
| 6 | RAG | Réponses juridiques sourcées (après réception du corpus) |
| 7 | Fichiers | Importer un cahier des charges, exporter un PV |
| 8 | Orchestrateur + Passation | Parcours complet en CLI |
| 9 | Exécution + Direction | Pénalités, art. 104, indicateurs |
| 10 | API + démo | Scénario de démonstration |
