# Base de données de l'Agent IA AFI

État au 28/11/2026. Contrôles d'intégrité : **0 erreur** (`uv run afi verifier-base`).

## Contenu

| Bloc | Volume | Source | Où |
|---|---|---|---|
| Décret n° 2014-1039 (JORT n° 22) | 194 articles + pages | JORT, version faisant foi | `data/corpus/officiel/` |
| Décret n° 2014-1039 consolidé | 194 articles, tableaux des art. 8, 20, 164 | DOCX de 2021 (informatif) | `data/corpus/officiel/` |
| Décret n° 2018-416 | 4 articles, liés aux art. 53 et 77 | JORT n° 38 | `data/corpus/officiel/` |
| FAQ HAICOP / ONMP | 44 questions-réponses (AR) | portail | `data/corpus/officiel/` |
| Collecte HAICOP | 257 documents : 112 textes juridiques, 7 guides, 16 documents/modèles, 9 procédures, 113 actualités | `afi-scraper/data` | `data/corpus/collecte/textes/*.json` |
| Clause de pénalités AFI | 1 passage (AR) | interne AFI | `data/corpus/afi/` (**hors git**) |
| Plan prévisionnel 2026 | 31 lignes (26 AO, 5 consultations), 61 576 kDT | interne AFI | table `plan_items` (**hors git**) |
| Marchés et utilisateurs FICTIFS | 5 marchés, 9 utilisateurs | démonstration | `data/fixtures/` |

Total indexé : **265 documents, 5 368 passages** (3 945 FR, 1 438 AR environ).

## Tables principales

| Table | Rôle |
|---|---|
| `documents` | un document du référentiel, empreinte SHA-256, métadonnées du manifeste |
| `chunks` | un passage (article, question-réponse, section, tableau) : type et rang de source, œuvre, article, page, version, dates d'effet / de fin, statut, langue, confidentialité, marché, liens de modification, notes |
| `chunk_embeddings` | vecteur du passage (pgvector, index HNSW) |
| `plan_items` | lignes du plan prévisionnel : valeurs brutes, valeurs normalisées, jalons (mois), anomalies de saisie |
| `markets`, `users`, `validations`, `decisions`, `audit_logs`, … | marchés, droits, workflow et journal (voir `CLAUDE.md`) |

Règles structurées (YAML, `statut: en_attente_de_validation`) : `rules/` ; nouvelles :
`seuils_competence_controle.yaml` (art. 164), `plan_previsionnel_art8.yaml` (art. 8), `penalites_afi.yaml`.

## Garanties

- **Version selon la date des faits** : 2002-3158 et ses 10 modificatifs + 2011-623 abrogés au 01/06/2014
  (art. 192) ; 2014-1039 en vigueur au 01/06/2014 (art. 193).
- **Une œuvre, plusieurs versions** : JORT et consolidée regroupés ; le JORT est toujours la version principale.
- **Rien d'inventé** : statut de vigueur non vérifié = `non_confirme` et signalé ; texte réparé (police décodée)
  signalé « reconstitué automatiquement » ; anomalies du plan signalées, jamais corrigées.
- **Qualité filtrée** : scans (32), CCAG brouillés (3), polices illisibles écartés (`collecte/catalogue.yaml`).
- **Recherche** : 13/14 questions FR/AR/tunisien trouvent le bon article sur la base complète.

## Commandes

```bash
uv run afi init-db           # tables (+ index PostgreSQL) et données FICTIVES
uv run afi ingest            # base complète (principale + collecte) ; --no-complet : principale seule
uv run afi importer-plan     # plan 2026 (fichier interne requis dans data/corpus/afi/)
uv run afi verifier-base     # intégrité : code retour 1 s'il y a une erreur
uv run python scripts/importer_collecte.py ../afi-scraper/data   # régénérer la collecte (reproductible)
```

## À savoir pour l'équipe

- `data/corpus/afi/` (clause de pénalités, plan 2026) n'est **pas dans git** : à copier à la main. Sans ces
  fichiers, l'ingestion les ignore (déclarés `optionnel`).
- L'API charge par défaut la base principale ; lancer `uv run afi ingest` pour la base complète.
- Ouvert : statut juridique de l'AFI (choix du tableau de l'art. 164 et de la date TUNEPS du 2018-416) ;
  données internes AFI (confidentialité `interne`) : décidé le 29/11, jamais envoyées à un moteur externe (Haiku compris), seulement au modèle local (`core/llm.py`, `engine_is_local`).
- Avertissements restants : 437 passages de cahiers types arabes avec caractères d'usage privé (lisibles mais
  imparfaits) ; 7 anomalies de saisie dans le plan 2026.
